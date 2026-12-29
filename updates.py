"""Day: checking for, downloading and installing a new release. Stdlib only.

No GTK and no Qt imports, so any UI can use this module. Nothing here runs on import:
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
MANIFEST = "MANIFEST.txt"           # in each release: the files to install
REQUIREMENTS = "requirements.txt"   # an app file; when it changes, pip must run again


class Result(NamedTuple):
    ok: bool
    value: str = ""                 # a path, when ok
    error: str = ""                 # what went wrong, in plain English, when not ok
    deps_changed: bool = False      # install/rollback: requirements.txt changed, venv/ is out of date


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
#
# Install folder (~/.local/share/day-widget), as install.sh lays it out:
#   app/            the app files listed in MANIFEST.txt   <- the only thing an update replaces
#   app.previous/   the version before the last update     <- one backup, for rollback()
#   venv/           PySide6, installed with pip            <- never touched here
#   data.json       the user's tasks                        <- never touched here

def default_app_dir():
    """Where install.sh puts the app: $XDG_DATA_HOME/day-widget/app."""
    data_home = os.environ.get("XDG_DATA_HOME") or os.path.expanduser("~/.local/share")
    return os.path.join(data_home, "day-widget", "app")


_SEGMENT_RE = re.compile(r"[A-Za-z0-9_*?-][A-Za-z0-9._*?-]*")
MAX_MANIFEST_LINES = 200


def parse_manifest(text):
    """The patterns in a MANIFEST.txt, or raise ValueError for a line that is not safe.

    One relative path or glob per line. '#' starts a comment, blank lines and
    spaces are ignored (install.sh reads it the same way). '*' and '?' stay
    within a folder, a '**' segment means any number of folders. No absolute
    paths, no '..', no hidden files or folders.
    """
    patterns = []
    for n, raw in enumerate(text.splitlines(), 1):
        line = "".join(raw.split("#", 1)[0].split())
        if not line:
            continue
        if len(patterns) >= MAX_MANIFEST_LINES:
            raise ValueError("too many lines")
        segments = line.split("/")
        if not all(s == "**" or (_SEGMENT_RE.fullmatch(s) and "**" not in s) for s in segments):
            raise ValueError(f"line {n} is not a safe relative path: {raw.strip()!r}")
        patterns.append(line)
    return patterns


def _pattern_re(pattern):
    out, segments = "", pattern.split("/")
    for i, seg in enumerate(segments):
        last = i == len(segments) - 1
        if seg == "**":
            out += r"[^/]+(?:/[^/]+)*" if last else r"(?:[^/]+/)*"
            continue
        out += "".join(r"[^/]*" if c == "*" else r"[^/]" if c == "?" else re.escape(c) for c in seg)
        if not last:
            out += "/"
    return re.compile(out)


def _tree(folder):
    """Relative paths ('a/b.py') of the regular files under folder.

    Links are left out, and nothing hidden or in __pycache__ is looked at.
    """
    out = []
    for top, dirs, files in os.walk(folder):
        dirs[:] = sorted(d for d in dirs if not d.startswith(".") and d != "__pycache__"
                         and not os.path.islink(os.path.join(top, d)))
        rel_top = os.path.relpath(top, folder)
        for f in sorted(files):
            p = os.path.join(top, f)
            if f.startswith(".") or os.path.islink(p) or not os.path.isfile(p):
                continue
            out.append(f if rel_top == "." else f"{rel_top.replace(os.sep, '/')}/{f}")
    return out


def _patterns(folder):
    """The manifest patterns of a release or app folder. No MANIFEST.txt: '*.py' (Day <= 0.3)."""
    path = os.path.join(folder, MANIFEST)
    if os.path.islink(path):
        raise ValueError(f"{MANIFEST} is a link")
    try:
        with open(path, encoding="utf-8") as f:
            text = f.read(256 * 1024)
    except FileNotFoundError:
        return ["*.py"]
    except UnicodeDecodeError:
        raise ValueError(f"{MANIFEST} is not text") from None
    return parse_manifest(text)


def _matching(paths, patterns):
    regexes = [_pattern_re(p) for p in patterns]
    return [p for p in paths if any(r.fullmatch(p) for r in regexes)]


def app_files(folder):
    """What install.sh and install() copy from a release folder: the files its
    MANIFEST.txt lists, plus MANIFEST.txt itself. Raises ValueError for a bad manifest."""
    patterns = _patterns(folder)
    files = _matching(_tree(folder), patterns)
    if os.path.isfile(os.path.join(folder, MANIFEST)):
        files = sorted(set(files) | {MANIFEST})
    return files


def _foreign(folder, extra_patterns=()):
    """Paths in an app folder that Day did not put there (data, notes, links, a venv...).

    Allowed: what the folder's own manifest lists (or '*.py' without one), what
    `extra_patterns` list (the new release's manifest), MANIFEST.txt, folders
    on the way to those, and __pycache__ folders.
    """
    patterns = list(_patterns(folder)) + list(extra_patterns)
    regexes = [_pattern_re(p) for p in patterns]
    out = []
    for top, dirs, files in os.walk(folder):
        rel_top = os.path.relpath(top, folder)
        prefix = "" if rel_top == "." else rel_top.replace(os.sep, "/") + "/"
        keep = []
        for d in sorted(dirs):
            p = os.path.join(top, d)
            if os.path.islink(p):
                out.append(prefix + d)
            elif d != "__pycache__":
                keep.append(d)
        dirs[:] = keep
        for f in sorted(files):
            rel = prefix + f
            p = os.path.join(top, f)
            if os.path.islink(p) or not os.path.isfile(p):
                out.append(rel)
            elif rel != MANIFEST and not any(r.fullmatch(rel) for r in regexes):
                out.append(rel)
    return out


def _within(path, folder):
    path, folder = os.path.realpath(path), os.path.realpath(folder)
    return os.path.commonpath([path, folder]) == folder


def requirement_lines(folder):
    """The requirements in folder/requirements.txt, ignoring comments and spacing.
    A missing file counts as empty."""
    try:
        with open(os.path.join(folder, REQUIREMENTS), "rb") as f:
            text = f.read(1024 * 1024).decode("utf-8", "replace")
    except FileNotFoundError:
        return []
    lines = (" ".join(line.split("#", 1)[0].split()) for line in text.splitlines())
    return [line for line in lines if line]


def install(extracted_dir, app_dir, data_path=None):
    """Replace the app files in app_dir with the files the new release's MANIFEST.txt lists.

    The new files are copied into a temporary folder next to app_dir, then the
    folders are swapped by renaming. The old app stays as app_dir + ".previous"
    (one backup, for rollback()). If anything fails, app_dir is left as it was.

    Only app_dir is replaced. data.json and venv/ sit next to it in
    ~/.local/share/day-widget and are never touched. The install is refused if
    data_path, or anything that neither the old nor the new manifest lists, is
    inside app_dir.

    Result.deps_changed is True when app/requirements.txt differs between the
    old and the new version (a missing file counts as empty). This never runs
    pip: `install.sh --new` refreshes venv/, and until then `day-widget --new`
    says so by itself (day/preview.py compares the two on every start).
    """
    app_dir = os.path.abspath(app_dir.rstrip(os.sep) or app_dir)
    previous = app_dir + ".previous"
    try:
        if not os.path.isfile(os.path.join(extracted_dir, MAIN)):
            return _fail("The update does not contain Day.")
        new_version = read_version(os.path.join(extracted_dir, MAIN))
        if parse_version(new_version) is None:
            return _fail("The update has no version number.")
        try:
            new_patterns = _patterns(extracted_dir)
            files = app_files(extracted_dir)
        except ValueError as e:
            return _fail(f"The update's file list is not valid ({e}). Nothing was changed.")
        if MAIN not in files:
            return _fail(f"The update's file list leaves out {MAIN}. Nothing was changed.")
        if not os.path.isdir(app_dir) or os.path.islink(app_dir):
            return _fail("Day is not installed there, so it can't update itself.")
        if data_path and _within(data_path, app_dir):
            return _fail("Your tasks file is inside the app folder. Update with install.sh instead.")
        try:
            extra = _foreign(app_dir, new_patterns)
            in_the_way = os.path.lexists(previous) and (
                os.path.islink(previous) or not os.path.isdir(previous)
                or _foreign(previous, new_patterns))
        except ValueError:
            return _fail("The app folder's file list is not valid. Update with install.sh instead.")
        if extra:
            return _fail(f"The app folder holds files Day did not put there ({', '.join(extra)}). "
                         "Update with install.sh instead.")
        if in_the_way:
            return _fail(f"{previous} is in the way. Move it and try again.")
        old_reqs = requirement_lines(app_dir)
    except OSError as e:
        return _fail(f"Could not read the app folder ({e.strerror or e}).")

    staging = None
    try:
        staging = tempfile.mkdtemp(prefix=".app-new-", dir=os.path.dirname(app_dir))
        root = os.path.realpath(extracted_dir)
        for rel in files:
            src = os.path.join(extracted_dir, *rel.split("/"))
            if not _within(src, root):
                raise OSError(f"{rel} leaves the release folder")
            dst = os.path.join(staging, *rel.split("/"))
            os.makedirs(os.path.dirname(dst), mode=0o755, exist_ok=True)
            shutil.copyfile(src, dst)
            os.chmod(dst, 0o755 if rel == MAIN else 0o644)
        if read_version(os.path.join(staging, MAIN)) != new_version:
            raise OSError("the copied files do not match")
        os.chmod(staging, 0o755)
        deps_changed = requirement_lines(staging) != old_reqs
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
    return Result(True, app_dir, deps_changed=deps_changed)


def rollback(app_dir):
    """Swap app_dir and app_dir + '.previous' back (the version before the last update).

    deps_changed works as in install().
    """
    app_dir = os.path.abspath(app_dir.rstrip(os.sep) or app_dir)
    previous = app_dir + ".previous"
    if not os.path.isfile(os.path.join(previous, MAIN)) or os.path.islink(previous):
        return _fail("There is no previous version to go back to.")
    try:
        if _foreign(previous) or (os.path.lexists(app_dir) and (
                os.path.islink(app_dir) or not os.path.isdir(app_dir) or _foreign(app_dir))):
            return _fail("The app folder holds files Day did not put there. Nothing was changed.")
    except (OSError, ValueError):
        return _fail("The app folder's file list is not valid. Nothing was changed.")
    aside = app_dir + ".rollback"
    try:
        if os.path.lexists(aside):
            return _fail(f"{aside} is in the way. Move it and try again.")
        deps_changed = requirement_lines(previous) != (
            requirement_lines(app_dir) if os.path.isdir(app_dir) else [])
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
    return Result(True, app_dir, deps_changed=deps_changed)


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
