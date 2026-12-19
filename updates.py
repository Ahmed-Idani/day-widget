"""Day: checking for, downloading and installing a new release. No GTK, stdlib only.

Both UIs (GTK today, Qt later) use this module. Nothing here runs on import:
the network is only touched when the UI calls latest_release() or
download_and_verify().

What goes over the network, and nothing else:
- latest_release(): one HEAD request to github.com/<repo>/releases/latest.
  GitHub answers with a redirect to /releases/tag/<tag> (or to /releases when
  there is no release yet); the tag is read from that redirect.
- download_and_verify(): the release's SHA256SUMS and source archive.
The only header Day adds is a generic User-Agent ("Day-widget/<version>").
No ids, no data, nothing about the user.

The UI decides when to call latest_release(): check_due() says whether a check
is due (at most once a day, never when the "updates" setting is off).

The functions the UI calls never raise: they return a tag or None, a bool, or
a Result with a short message in plain English that can be shown as is.
"""
import datetime as dt
import hashlib
import hmac
import http.client
import os
import posixpath
import re
import shutil
import tarfile
import tempfile
import urllib.error
import urllib.parse
import urllib.request
from typing import NamedTuple

REPO = "Ahmed-Idani/day-widget"
GITHUB = "https://github.com"
LATEST_URL = f"{GITHUB}/{REPO}/releases/latest"
TAG_PREFIX = f"{GITHUB}/{REPO}/releases/tag/"
DOWNLOAD_URL = f"{GITHUB}/{REPO}/releases/download"

CHECK_EVERY = dt.timedelta(days=1)
TAG_RE = re.compile(r"[A-Za-z0-9._-]{1,64}")
VERSION_RE = re.compile(r"v?(\d{1,6})\.(\d{1,6})\.(\d{1,6})")
VERSION_LINE_RE = re.compile(r'^__version__ = "([^"\n]*)"$', re.M)

MAX_SUMS = 64 * 1024                # SHA256SUMS is one line
MAX_ARCHIVE = 50 * 1024 * 1024      # the archive is well under 1 MB today
MAX_EXTRACTED = 200 * 1024 * 1024
MAX_MEMBERS = 5000

HERE = os.path.dirname(os.path.abspath(__file__))
MAIN = "day_widget.py"              # the file that holds __version__


class Result(NamedTuple):
    ok: bool
    value: str = ""                 # a path, when ok
    error: str = ""                 # what went wrong, in plain English, when not ok


def _fail(message):
    return Result(False, "", message)


# ── versions ───────────────────────────────────────────────────────────

def parse_version(text):
    """'v0.3.0' or '0.3.0' -> (0, 3, 0). Anything else (pre-releases too) -> None."""
    if not isinstance(text, str):
        return None
    m = VERSION_RE.fullmatch(text.strip())
    return tuple(int(n) for n in m.groups()) if m else None


def is_newer(remote, local):
    """True only if both versions parse and remote is later than local."""
    r, l_ = parse_version(remote), parse_version(local)
    return r is not None and l_ is not None and r > l_


def read_version(path):
    """The __version__ written in a day_widget.py, read as text (never imported), or None."""
    try:
        with open(path, encoding="utf-8") as f:
            m = VERSION_LINE_RE.search(f.read(1024 * 1024))
    except (OSError, UnicodeDecodeError):
        return None
    return m.group(1) if m else None


def user_agent(version=None):
    """'Day-widget/0.3.0': the app's name and version, nothing else."""
    version = version or read_version(os.path.join(HERE, MAIN))
    return f"Day-widget/{version}" if parse_version(version) else "Day-widget"


# ── when to check ──────────────────────────────────────────────────────

def _moment(value):
    """An aware datetime from a datetime or an ISO string, or None. Naive means UTC."""
    if isinstance(value, str):
        try:
            value = dt.datetime.fromisoformat(value)
        except ValueError:
            return None
    if not isinstance(value, dt.datetime):
        return None
    return value if value.tzinfo else value.replace(tzinfo=dt.timezone.utc)


def check_due(now, last_check, enabled):
    """Whether to ask GitHub for a new release now.

    Never when the setting is off. Otherwise when there was no check yet, the
    last one is unreadable, a day has passed, or the clock went back before it
    (else a clock that was far ahead once would block checks for a long time).
    """
    if enabled is not True:
        return False
    now = _moment(now)
    if now is None:
        return False
    last = _moment(last_check)
    return last is None or last > now or now - last >= CHECK_EVERY


# ── network ────────────────────────────────────────────────────────────

class _HttpsOnly(urllib.request.HTTPRedirectHandler):
    """Follow redirects only to https (GitHub sends downloads to its asset host)."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if urllib.parse.urlsplit(newurl).scheme != "https":
            return None
        return super().redirect_request(req, fp, code, msg, headers, newurl)


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    """Hand the redirect back instead of following it: its Location is the answer."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


_NET_ERRORS = (OSError, ValueError, http.client.HTTPException)   # URLError, timeouts are OSError


def _request(url, version, method="GET"):
    return urllib.request.Request(url, method=method, headers={"User-Agent": user_agent(version)})


def _tag_from_location(location):
    if not isinstance(location, str):
        return None
    url = urllib.parse.urljoin(LATEST_URL, location.strip())
    if not url.startswith(TAG_PREFIX):
        return None                           # /releases: there is no release yet
    tag = urllib.parse.unquote(url[len(TAG_PREFIX):])
    return tag if TAG_RE.fullmatch(tag) else None


def latest_release(timeout=5, version=None, opener=None):
    """The latest release's tag (e.g. 'v0.3.0'), or None: no release, offline, anything odd.

    One HEAD request, no API token. Never raises.
    `opener` is for tests: anything with urllib's open(request, timeout=...).
    """
    opener = opener or urllib.request.build_opener(_NoRedirect)
    try:
        resp = opener.open(_request(LATEST_URL, version, "HEAD"), timeout=timeout)
    except urllib.error.HTTPError as e:
        if e.code in (301, 302, 303, 307, 308):
            return _tag_from_location(e.headers.get("Location") if e.headers else None)
        return None
    except _NET_ERRORS:
        return None
    try:
        if 300 <= getattr(resp, "status", 0) < 400:
            return _tag_from_location(resp.headers.get("Location"))
        return None
    finally:
        try:
            resp.close()
        except Exception:
            pass


def _download(opener, url, version, timeout, limit, out):
    """Copy url into the file object `out`, up to `limit` bytes. Returns the sha256 hex."""
    digest, size = hashlib.sha256(), 0
    resp = opener.open(_request(url, version), timeout=timeout)
    try:
        while True:
            chunk = resp.read(64 * 1024)
            if not chunk:
                break
            size += len(chunk)
            if size > limit:
                raise ValueError(f"{url} is larger than expected")
            digest.update(chunk)
            out.write(chunk)
    finally:
        resp.close()
    return digest.hexdigest()


class _Buffer:
    def __init__(self):
        self.parts = []

    def write(self, b):
        self.parts.append(b)

    def text(self):
        return b"".join(self.parts).decode("utf-8", "replace")


def asset_name(tag):
    """The archive the release workflow attaches: day-widget-v0.3.0.tar.gz."""
    return f"day-widget-{tag}.tar.gz"


def _expected_sum(sums_text, name):
    """The sha256 for `name` in a sha256sum listing, or None."""
    for line in sums_text.splitlines():
        parts = line.strip().split(None, 1)
        if len(parts) == 2 and parts[1].lstrip("*") == name \
                and re.fullmatch(r"[0-9a-fA-F]{64}", parts[0]):
            return parts[0].lower()
    return None


# ── safe extraction ────────────────────────────────────────────────────

class UnsafeArchive(Exception):
    pass


def _inside(root, name):
    """The path `name` would land at under root, or raise UnsafeArchive."""
    if not name or "\x00" in name or name.startswith(("/", "\\")) or re.match(r"[A-Za-z]:", name):
        raise UnsafeArchive(f"absolute path in the archive: {name!r}")
    parts = name.replace("\\", "/").split("/")
    if ".." in parts:
        raise UnsafeArchive(f"'..' in the archive: {name!r}")
    target = os.path.realpath(os.path.join(root, *[p for p in parts if p not in ("", ".")]))
    if os.path.commonpath([root, target]) != root:
        raise UnsafeArchive(f"path leaves the folder: {name!r}")
    return target


def safe_extract(archive_path, dest):
    """Extract a .tar.gz into the empty folder dest, refusing anything that could escape it.

    Only folders and regular files are written (mode 644/755 at most, never setuid).
    Absolute paths, '..', links pointing outside, device files and FIFOs make the
    whole archive fail. Links that stay inside are skipped: the app needs none.
    On Python 3.12+ tarfile's own "data" filter checks every entry as well.
    Raises UnsafeArchive or tarfile.TarError; download_and_verify() turns them into a Result.
    """
    root = os.path.realpath(dest)
    check = getattr(tarfile, "data_filter", None)        # Python 3.12+, and 3.10.12+ backports
    total = 0
    with tarfile.open(archive_path, "r:gz") as tar:
        members = []
        for i, m in enumerate(tar):
            if i >= MAX_MEMBERS:
                raise UnsafeArchive("too many files in the archive")
            members.append(m)
        for m in members:
            target = _inside(root, m.name)
            if m.issym() or m.islnk():
                link = m.linkname
                if m.issym():
                    link = posixpath.join(posixpath.dirname(m.name), link)
                if link.startswith("/"):
                    raise UnsafeArchive(f"link leaves the folder: {m.name!r}")
                _inside(root, posixpath.normpath(link))
                continue
            if not (m.isdir() or m.isreg()):
                raise UnsafeArchive(f"special file in the archive: {m.name!r}")
            if check is not None:
                try:
                    check(m, root)
                except tarfile.TarError as e:
                    raise UnsafeArchive(str(e)) from None
            if m.isdir():
                os.makedirs(target, exist_ok=True)
                continue
            total += m.size
            if total > MAX_EXTRACTED:
                raise UnsafeArchive("the archive is larger than expected")
            os.makedirs(os.path.dirname(target), exist_ok=True)
            src = tar.extractfile(m)
            fd = os.open(target, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
            with os.fdopen(fd, "wb") as out:
                shutil.copyfileobj(src, out)
            os.chmod(target, 0o755 if m.mode & 0o100 else 0o644)


def download_and_verify(tag, dest_dir, timeout=30, version=None, opener=None):
    """Download a release into dest_dir, check it, extract it.

    Result.value is the extracted app folder (it holds day_widget.py with
    __version__ equal to the tag). Fails without raising when the tag is not a
    version, the download fails, the sha256 does not match SHA256SUMS, the
    archive is unsafe, or the version inside is not the tag.
    """
    if not isinstance(tag, str) or not TAG_RE.fullmatch(tag) or parse_version(tag) is None:
        return _fail("That is not a release version.")
    opener = opener or urllib.request.build_opener(_HttpsOnly)
    name = asset_name(tag)
    base = f"{DOWNLOAD_URL}/{tag}"
    try:
        os.makedirs(dest_dir, exist_ok=True)
        work = tempfile.mkdtemp(prefix="day-update-", dir=dest_dir)
    except OSError as e:
        return _fail(f"Could not make a folder for the download ({e.strerror or e}).")
    archive = os.path.join(work, name)
    try:
        sums = _Buffer()
        _download(opener, f"{base}/SHA256SUMS", version, timeout, MAX_SUMS, sums)
        expected = _expected_sum(sums.text(), name)
        if expected is None:
            return _fail(f"The release has no checksum for {name}.")
        with open(archive, "wb") as out:
            got = _download(opener, f"{base}/{name}", version, timeout, MAX_ARCHIVE, out)
    except _NET_ERRORS:
        return _fail("Could not download the update. Check your connection and try again.")
    if not hmac.compare_digest(got, expected):
        os.remove(archive)
        return _fail("The download is damaged (its checksum does not match). Nothing was changed.")
    tree = os.path.join(work, "files")
    try:
        os.mkdir(tree)
        safe_extract(archive, tree)
    except (UnsafeArchive, tarfile.TarError, EOFError, OSError, ValueError) as e:
        return _fail(f"The download is not a safe Day release ({e}). Nothing was changed.")
    app = os.path.join(tree, f"day-widget-{tag}")
    if not os.path.isfile(os.path.join(app, MAIN)) or os.path.islink(os.path.join(app, MAIN)):
        return _fail("The download does not contain Day.")
    inside = read_version(os.path.join(app, MAIN))
    if parse_version(inside) is None or parse_version(inside) != parse_version(tag):
        return _fail(f"The download says it is version {inside}, not {tag}.")
    return Result(True, app)


# ── installing ─────────────────────────────────────────────────────────

def default_app_dir():
    """Where install.sh puts the app: $XDG_DATA_HOME/day-widget/app."""
    data_home = os.environ.get("XDG_DATA_HOME") or os.path.expanduser("~/.local/share")
    return os.path.join(data_home, "day-widget", "app")


def app_files(folder):
    """The files install.sh installs: the top-level .py files (a test keeps the two in step)."""
    return sorted(f for f in os.listdir(folder)
                  if f.endswith(".py") and os.path.isfile(os.path.join(folder, f))
                  and not os.path.islink(os.path.join(folder, f)))


def _foreign(folder):
    """Entries in an app folder that Day did not put there (data, notes, links...)."""
    out = []
    for name in sorted(os.listdir(folder)):
        p = os.path.join(folder, name)
        if os.path.islink(p):
            out.append(name)
        elif name == "__pycache__" and os.path.isdir(p):
            continue
        elif not (name.endswith(".py") and os.path.isfile(p)):
            out.append(name)
    return out


def _within(path, folder):
    path, folder = os.path.realpath(path), os.path.realpath(folder)
    return os.path.commonpath([path, folder]) == folder


def install(extracted_dir, app_dir, data_path=None):
    """Replace the app files in app_dir with those in extracted_dir.

    The new files are copied into a temporary folder next to app_dir, then the
    folders are swapped by renaming. The old app stays as app_dir + ".previous"
    (one backup, for rollback()). If anything fails, app_dir is left as it was.

    Only app_dir is touched, and only when it holds nothing but app files:
    data.json lives one level up (~/.local/share/day-widget/data.json), and the
    install is refused if data_path, or any other file, is inside app_dir.
    """
    app_dir = os.path.abspath(app_dir.rstrip(os.sep) or app_dir)
    previous = app_dir + ".previous"
    try:
        if not os.path.isfile(os.path.join(extracted_dir, MAIN)):
            return _fail("The update does not contain Day.")
        new_version = read_version(os.path.join(extracted_dir, MAIN))
        if parse_version(new_version) is None:
            return _fail("The update has no version number.")
        if not os.path.isdir(app_dir) or os.path.islink(app_dir):
            return _fail("Day is not installed there, so it can't update itself.")
        if data_path and _within(data_path, app_dir):
            return _fail("Your tasks file is inside the app folder. Update with install.sh instead.")
        extra = _foreign(app_dir)
        if extra:
            return _fail(f"The app folder holds files Day did not put there ({', '.join(extra)}). "
                         "Update with install.sh instead.")
        if os.path.lexists(previous) and (os.path.islink(previous) or not os.path.isdir(previous)
                                          or _foreign(previous)):
            return _fail(f"{previous} is in the way. Move it and try again.")
    except OSError as e:
        return _fail(f"Could not read the app folder ({e.strerror or e}).")

    staging = None
    try:
        staging = tempfile.mkdtemp(prefix=".app-new-", dir=os.path.dirname(app_dir))
        for name in app_files(extracted_dir):
            dst = os.path.join(staging, name)
            shutil.copyfile(os.path.join(extracted_dir, name), dst)
            os.chmod(dst, 0o755 if name == MAIN else 0o644)
        if read_version(os.path.join(staging, MAIN)) != new_version:
            raise OSError("the copied files do not match")
        os.chmod(staging, 0o755)
        if os.path.lexists(previous):
            shutil.rmtree(previous)
    except OSError as e:
        if staging:
            shutil.rmtree(staging, ignore_errors=True)
        return _fail(f"Could not copy the update ({e.strerror or e}). Nothing was changed.")

    try:
        os.rename(app_dir, previous)
    except OSError as e:
        shutil.rmtree(staging, ignore_errors=True)
        return _fail(f"Could not replace the app ({e.strerror or e}). Nothing was changed.")
    try:
        os.rename(staging, app_dir)
    except OSError as e:
        try:
            os.rename(previous, app_dir)              # put the old version back
        except OSError:
            return _fail(f"Could not replace the app ({e.strerror or e}). The old version is "
                         f"in {previous}: rename it back to {app_dir}, or rerun install.sh.")
        shutil.rmtree(staging, ignore_errors=True)
        return _fail(f"Could not replace the app ({e.strerror or e}). Nothing was changed.")
    return Result(True, app_dir)


def rollback(app_dir):
    """Swap app_dir and app_dir + '.previous' back (the version before the last update)."""
    app_dir = os.path.abspath(app_dir.rstrip(os.sep) or app_dir)
    previous = app_dir + ".previous"
    if not os.path.isfile(os.path.join(previous, MAIN)) or os.path.islink(previous):
        return _fail("There is no previous version to go back to.")
    if os.path.lexists(app_dir) and (os.path.islink(app_dir) or not os.path.isdir(app_dir)
                                     or _foreign(app_dir)):
        return _fail("The app folder holds files Day did not put there. Nothing was changed.")
    aside = app_dir + ".rollback"
    try:
        if os.path.lexists(aside):
            return _fail(f"{aside} is in the way. Move it and try again.")
        if os.path.lexists(app_dir):
            os.rename(app_dir, aside)
        try:
            os.rename(previous, app_dir)
        except OSError:
            if os.path.lexists(aside):
                os.rename(aside, app_dir)
            raise
        if os.path.lexists(aside):
            os.rename(aside, previous)
    except OSError as e:
        return _fail(f"Could not go back ({e.strerror or e}).")
    return Result(True, app_dir)


def can_self_update(app_file):
    """True only when this copy is the one install.sh installed, and Day may replace it.

    False for a git clone (update with `git pull`), any other folder, a folder
    holding other files, or one Day can't write to (it renames the app folder,
    so the folder above must be writable too).
    """
    try:
        app_dir = os.path.dirname(os.path.realpath(app_file))
        if app_dir != os.path.realpath(default_app_dir()):
            return False
        if os.path.basename(os.path.realpath(app_file)) != MAIN:
            return False
        if os.path.lexists(os.path.join(app_dir, ".git")) or _foreign(app_dir):
            return False
        parent = os.path.dirname(app_dir)
        return all(os.access(d, os.W_OK | os.X_OK) for d in (app_dir, parent))
    except (OSError, TypeError, ValueError):
        return False
