"""Parasang: checking for a new release, downloading and verifying it. Stdlib only.

The UI needs one class, `Updater`, with check() and install(). Putting a release
in place is src/parasang/system/install.py, always the one *of the new release*, so a mistake in
it can be corrected without anybody updating by hand.

What goes over the network, and nothing else:
- latest_release(): a HEAD request to github.com/<repo>/releases/latest.
  GitHub answers with a redirect to /releases/tag/<tag> (or to /releases when
  there is no release yet); the tag is read from that redirect. If the repository
  got another name, a redirect to that one comes first.
- download_and_verify(): the release's SHA256SUMS and source archive.
- src/parasang/system/install.py: PySide6 from PyPI, only when the release wants another version.
The only header added is a generic User-Agent ("Day-widget/<version>").
No ids, no data, nothing about the user.

Nothing here runs on import, and nothing the UI calls raises.
"""
import contextlib
import datetime as dt
import hashlib
import hmac
import http.client
import json
import os
import posixpath
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import urllib.error
import urllib.parse
import urllib.request
from typing import NamedTuple

try:
    import fcntl
except ImportError:                 # Windows has msvcrt instead
    fcntl = None

REPO = "Ahmed-Idani/day-widget"
GITHUB = "https://github.com"
LATEST_URL = f"{GITHUB}/{REPO}/releases/latest"
DOWNLOAD_URL = f"{GITHUB}/{REPO}/releases/download"

COMMAND = f"curl -fsSL https://raw.githubusercontent.com/{REPO}/main/install.sh | bash"

CHECK_EVERY = dt.timedelta(days=1)
TAG_RE = re.compile(r"[A-Za-z0-9._-]{1,64}")
RELEASES_RE = re.compile(rf"{re.escape(GITHUB)}/{REPO.split('/')[0]}/[\w.-]+/releases/(?:latest|tag/([^/?#]+))", re.A)
VERSION_RE = re.compile(r"v?(\d{1,6})\.(\d{1,6})\.(\d{1,6})")
VERSION_LINE_RE = re.compile(r'^__version__ = "([^"\n]*)"$', re.M)

# A file that must not be there yet. Windows has no O_NOFOLLOW, and without O_BINARY it changes line ends.
NEW_FILE = (os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_BINARY", 0))
MAX_SUMS = 64 * 1024                # SHA256SUMS is one line
MAX_ARCHIVE = 50 * 1024 * 1024      # the archive is well under 1 MB today
MAX_EXTRACTED = 200 * 1024 * 1024
MAX_MEMBERS = 5000

# Where things are in a release and in app/. All other code asks here.
HERE = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))  # the top of this release
MAIN = "day_widget.py"              # what is started, also by an older version that updates
VERSION_FILE = MAIN                 # the file with the __version__ line
OLD_MAIN = "day_widget.py"          # both of these up to 0.4.1
MANIFEST = "MANIFEST.txt"           # in each release: the files to install
REQUIREMENTS = "requirements.txt"   # an app file: the libraries this release runs on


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


def main_file(folder):
    """The file that starts the version in a release or app folder, or None."""
    for name in (MAIN, OLD_MAIN):
        path = os.path.join(folder, *name.split("/"))
        if os.path.isfile(path):
            return path
    return None


def version_in(folder):
    """The version in a release or app folder, old or new, or None."""
    return read_version(os.path.join(folder, *VERSION_FILE.split("/"))) \
        or read_version(os.path.join(folder, OLD_MAIN))


def user_agent(version=None):
    """'Day-widget/0.3.0': the app's name and version, nothing else."""
    version = version or version_in(HERE)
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


def _location(resp):
    return resp.headers.get("Location") if getattr(resp, "headers", None) else None


def latest_release(timeout=5, version=None, opener=None):
    """The latest release's tag (e.g. 'v0.3.0'), or None: no release, offline, anything odd.

    One HEAD request, or a few if the repository was renamed. No API token. Never raises.
    `opener` is for tests: anything with urllib's open(request, timeout=...).
    """
    opener, url = opener or urllib.request.build_opener(_NoRedirect), LATEST_URL
    for _ in range(4):
        try:
            resp = opener.open(_request(url, version, "HEAD"), timeout=timeout)
            status, location = getattr(resp, "status", 0), _location(resp)
            resp.close()
        except urllib.error.HTTPError as e:
            status, location = e.code, _location(e)
        except _NET_ERRORS:
            return None
        if status not in (301, 302, 303, 307, 308) or not isinstance(location, str):
            return None
        url = urllib.parse.urljoin(url, location.strip())
        there = RELEASES_RE.fullmatch(url)
        if there is None:
            return None                       # /releases: there is no release yet
        if there.group(1):
            tag = urllib.parse.unquote(there.group(1))
            return tag if TAG_RE.fullmatch(tag) else None
    return None


def fetch(opener, url, version, timeout, limit, out, seen=lambda size: None):
    """Copy url into the file object `out`, up to `limit` bytes. Returns the sha256 hex.

    seen(size) is told how much there is so far.
    """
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
            seen(size)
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


def _archive(sums_text, tag):
    """(name, sha256) of the archive in a release's SHA256SUMS, or None.

    day-widget-v0.3.0.tar.gz until now; only the ending counts, so another name for the
    repository or the app changes nothing here.
    """
    for line in sums_text.splitlines():
        parts = line.strip().split(None, 1)
        if len(parts) == 2 and re.fullmatch(r"[0-9a-fA-F]{64}", parts[0]) \
                and re.fullmatch(r"\*?[\w.-]+-%s\.tar\.gz" % re.escape(tag), parts[1], re.A):
            return parts[1].lstrip("*"), parts[0].lower()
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
            fd = os.open(target, NEW_FILE, 0o600)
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
    base = f"{DOWNLOAD_URL}/{tag}"
    try:
        os.makedirs(dest_dir, exist_ok=True)
        work = tempfile.mkdtemp(prefix="day-update-", dir=dest_dir)
    except OSError as e:
        return _fail(f"Could not make a folder for the download ({e.strerror or e}).")
    archive = os.path.join(work, "archive")
    try:
        sums = _Buffer()
        fetch(opener, f"{base}/SHA256SUMS", version, timeout, MAX_SUMS, sums)
        found = _archive(sums.text(), tag)
        if found is None:
            return _fail("The release has no checksum for its files.")
        name, expected = found
        with open(archive, "wb") as out:
            got = fetch(opener, f"{base}/{name}", version, timeout, MAX_ARCHIVE, out)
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
        return _fail(f"The download is not a safe release ({e}). Nothing was changed.")
    folders = os.listdir(tree)
    app = os.path.join(tree, folders[0]) if len(folders) == 1 else tree
    if not os.path.isfile(os.path.join(app, *MAIN.split("/"))):
        return _fail("The download does not contain Parasang.")
    inside = version_in(app)
    if parse_version(inside) is None or parse_version(inside) != parse_version(tag):
        return _fail(f"The download says it is version {inside}, not {tag}.")
    return Result(True, app)


# ── the installed copy ─────────────────────────────────────────────────
#
# The folder (~/.local/share/day-widget), as src/parasang/system/install.py lays it out:
#   app/            the files listed in MANIFEST.txt
#   libs/NAME/      PySide6 and shiboken6; NAME comes from requirements.txt
#   app.new/        only while updating: the release that is being tried
#   app.previous/   the version before, until the new one has run for a minute
#   update/         only while updating: the download
#   last-check      when GitHub was asked, and what it said
#   backup/         a copy of the data from before each update
#   data.json …     the data, never written here

def default_app_dir():
    """Where the app is installed: $XDG_DATA_HOME/day-widget/app, %LOCALAPPDATA% on Windows."""
    if sys.platform == "win32":
        local = os.environ.get("LOCALAPPDATA") or os.path.expanduser(r"~\AppData\Local")
        return os.path.join(local, "day-widget", "app")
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


def library_folder(app_dir):
    """Where the libraries for the app in app_dir are. Another requirements.txt is another
    folder, so the version before keeps its own until it is gone."""
    name = hashlib.sha256("\n".join(requirement_lines(app_dir)).encode()).hexdigest()[:12]
    return os.path.join(os.path.dirname(os.path.abspath(app_dir)), "libs", name)


class Busy(Exception):
    """Another update is running."""


@contextlib.contextmanager
def only_one(root):
    """Hold the update lock of an installation, or raise Busy. Gone when the program ends."""
    with open(os.path.join(root, "update.lock"), "a") as f:
        try:
            if fcntl is None:
                from parasang.system import windows
                windows.lock(f.fileno())
            else:
                fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            raise Busy from None
        yield


def can_self_update(app_dir=HERE):
    """True only when this copy is the one install.sh installed, and it may be replaced.

    False for a git clone (update with `git pull`), any other folder, or one that
    can't be written to (updating renames it, so the folder above must be writable too).
    """
    try:
        app_dir = os.path.realpath(app_dir)
        if app_dir != os.path.realpath(default_app_dir()):
            return False
        if os.path.lexists(os.path.join(app_dir, ".git")) or main_file(app_dir) is None:
            return False
        return all(os.access(d, os.W_OK | os.X_OK) for d in (app_dir, os.path.dirname(app_dir)))
    except (OSError, TypeError, ValueError):
        return False


# ── what the UI calls ──────────────────────────────────────────────────

RESTARTING = "restarting"           # the last line src/parasang/system/install.py prints when all is ready
BUSY = "Another update is running."


class Updater:
    """A new version for the UI: is there one, and install it.

    Both methods block and never raise, so call them on a thread. They touch
    neither Store nor TimeLog. One object for as long as the program runs.
    """

    def __init__(self, app_dir=HERE, opener=None):
        self.app_dir = app_dir
        self.opener = opener                      # for tests
        self.version = version_in(app_dir) or ""

    @property
    def root(self):
        return os.path.dirname(default_app_dir())

    def _remembered(self):
        try:
            with open(os.path.join(self.root, "last-check"), encoding="utf-8") as f:
                saved = json.loads(f.read(4096))
            return saved["at"], saved["latest"]
        except (OSError, ValueError, KeyError, TypeError):
            return None, None

    def check(self, on=True):
        """The version that can be installed ("1.1.0"), or None.

        Call it at the start and then once an hour, with the user's "updates"
        setting. It asks GitHub at most once a day and remembers the answer;
        without a connection it asks again the next time. Always None when the
        setting is off or this is not an installed copy, and for a version that
        was tried here and did not start.
        """
        if on is not True or not can_self_update(self.app_dir):
            return None
        at, latest = self._remembered()
        now = dt.datetime.now(dt.timezone.utc)
        if check_due(now, at, True):
            answer = latest_release(version=self.version, opener=self.opener)
            if answer:
                latest = answer
                with contextlib.suppress(OSError):
                    with open(os.path.join(self.root, "last-check"), "w", encoding="utf-8") as f:
                        json.dump({"at": now.isoformat(), "latest": latest}, f)
        if not is_newer(latest, self.version):
            return None
        failed = version_in(os.path.join(self.root, "app.failed"))
        if parse_version(failed) == parse_version(latest):
            return None
        return latest.strip().lstrip("v")

    def install(self, progress=lambda text: None):
        """Install the version check() found. Takes from seconds to minutes.

        Returns "" when all is ready: within seconds this program is asked to
        close (SIGTERM, as at a logout) and the new version opens by itself, so
        there is nothing left to do. Otherwise a sentence to show: nothing was
        changed and this version goes on.

        progress(text) gets short texts to show, e.g. "Downloading 42%", on the
        calling thread.
        """
        version = self.check()
        if version is None:
            return "There is no newer version."
        work = os.path.join(self.root, "update")
        try:
            progress("Downloading")
            with only_one(self.root):
                shutil.rmtree(work, ignore_errors=True)
                release = download_and_verify("v" + version, work, version=self.version,
                                              opener=self.opener)
            if not release.ok:
                shutil.rmtree(work, ignore_errors=True)
                return release.error
            command = [*own_scope(), console_python(), main_file(release.value),
                       "--install", "--from-app"]
            helper = subprocess.Popen(command, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                      stderr=subprocess.STDOUT, encoding="utf-8", errors="replace",
                                      start_new_session=True, cwd=os.path.expanduser("~"),
                                      creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            last = ""
            for line in helper.stdout:
                last = line.strip() or last
                if last == RESTARTING:
                    return ""                     # it goes on without us
                progress(last)
            helper.wait()
            shutil.rmtree(work, ignore_errors=True)
            return last or "The update did not work. Nothing was changed."
        except Busy:
            return BUSY
        except OSError as e:
            return f"The update did not work ({e.strerror or e}). Nothing was changed."


def console_python():
    """This Python, in the form that can print: on Windows the app runs with pythonw.exe."""
    if sys.platform != "win32":
        return sys.executable
    from parasang.system import windows
    return windows.console_python()


def own_scope():
    """The command that starts a program in a systemd scope of its own, or [] without systemd.

    A desktop may run a program as a systemd service and end everything it started
    along with it. The update has to outlive the version it replaces.
    """
    if not sys.platform.startswith("linux"):
        return []
    command = ["systemd-run", "--user", "--scope", "--quiet", "--collect", "--"]
    try:
        tried = subprocess.run([*command, "true"], stdin=subprocess.DEVNULL, timeout=3,
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except (OSError, subprocess.TimeoutExpired):
        return []
    return command if tried.returncode == 0 else []
