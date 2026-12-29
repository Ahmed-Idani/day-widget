"""Tests for updates.py: version checks, downloads, safe extraction, installing.

No real network: every test gets a fake opener, and sockets are blocked so a
mistake fails loudly instead of reaching GitHub.
"""
import datetime as dt
import email.message
import hashlib
import importlib
import io
import os
import re
import socket
import stat
import subprocess
import sys
import tarfile
import urllib.error

import pytest

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, ROOT)
import updates  # noqa: E402
from updates import (check_due, download_and_verify, install, is_newer,  # noqa: E402
                     latest_release, parse_version, rollback, can_self_update)

UTC = dt.timezone.utc
LATEST = "https://github.com/Ahmed-Idani/day-widget/releases/latest"
DL = "https://github.com/Ahmed-Idani/day-widget/releases/download"


@pytest.fixture(autouse=True)
def no_network(monkeypatch):
    def refuse(*a, **k):
        raise AssertionError("a test tried to use the network")
    monkeypatch.setattr(socket.socket, "connect", refuse)
    monkeypatch.setattr(socket, "create_connection", refuse)


def test_importing_updates_touches_no_network():
    importlib.reload(updates)          # sockets are blocked: any call on import would fail


# ───────────────────────── fake network ─────────────────────────

class Resp:
    def __init__(self, body=b"", status=200, headers=None):
        self._body = io.BytesIO(body)
        self.status = status
        self.headers = headers or {}

    def read(self, n=-1):
        return self._body.read(n)

    def close(self):
        pass


def headers(**kw):
    m = email.message.Message()
    for k, v in kw.items():
        m[k] = v
    return m


class Opener:
    """Answers urls from a dict: bytes, a Resp, or an exception to raise."""

    def __init__(self, routes):
        self.routes = routes
        self.requests = []

    def open(self, req, timeout=None):
        self.requests.append(req)
        answer = self.routes.get(req.full_url)
        if answer is None:
            raise urllib.error.HTTPError(req.full_url, 404, "Not Found", headers(), None)
        if isinstance(answer, BaseException):
            raise answer
        return answer if isinstance(answer, Resp) else Resp(answer)


def redirect(location, code=302):
    return urllib.error.HTTPError(LATEST, code, "Found", headers(Location=location), None)


# ───────────────────────── versions ─────────────────────────

@pytest.mark.parametrize("text, expected", [
    ("v0.3.0", (0, 3, 0)),
    ("0.3.0", (0, 3, 0)),
    (" v1.20.300 ", (1, 20, 300)),
    ("v0.3", None),
    ("v0.3.0.1", None),
    ("v0.4.0-rc1", None),        # pre-releases are never offered
    ("V0.3.0", None),
    ("vv0.3.0", None),
    ("", None),
    ("latest", None),
    (None, None),
    (3, None),
    ("v1.2.x", None),
    ("v1." + "9" * 50 + ".0", None),
])
def test_parse_version(text, expected):
    assert parse_version(text) == expected


@pytest.mark.parametrize("remote, local, newer", [
    ("v0.4.0", "0.3.0", True),
    ("v0.10.0", "0.9.0", True),          # numbers, not strings
    ("v1.0.0", "0.99.99", True),
    ("v0.3.1", "0.3.0", True),
    ("v0.3.0", "0.3.0", False),
    ("v0.2.0", "0.3.0", False),          # never "update" to an older version
    ("garbage", "0.3.0", False),
    ("v0.4.0", "garbage", False),
    (None, None, False),
])
def test_is_newer(remote, local, newer):
    assert is_newer(remote, local) is newer


def test_read_version(tmp_path):
    f = tmp_path / "day_widget.py"
    f.write_text('import os\n__version__ = "1.2.3"\n')
    assert updates.read_version(str(f)) == "1.2.3"
    f.write_text("no version here\n")
    assert updates.read_version(str(f)) is None
    assert updates.read_version(str(tmp_path / "missing.py")) is None


def test_this_checkout_has_a_version():
    assert parse_version(updates.read_version(os.path.join(ROOT, "day_widget.py")))


def test_user_agent_says_nothing_about_the_user():
    assert updates.user_agent("0.3.0") == "Day-widget/0.3.0"
    assert updates.user_agent("not a version; id=123") == "Day-widget"
    assert re.fullmatch(r"Day-widget/\d+\.\d+\.\d+", updates.user_agent())


# ───────────────────────── check_due ─────────────────────────

NOW = dt.datetime(2026, 12, 19, 12, 0, tzinfo=UTC)


@pytest.mark.parametrize("last, enabled, due", [
    (None, True, True),                                    # never checked
    (None, False, False),                                  # setting off: never
    ("2026-12-10T12:00:00+00:00", False, False),
    ("2026-12-19T11:00:00+00:00", True, False),            # an hour ago
    ("2026-12-18T12:00:01+00:00", True, False),            # not quite a day
    ("2026-12-18T12:00:00+00:00", True, True),             # a day
    ("2026-12-01T00:00:00+00:00", True, True),
    ("2026-12-19T13:30:00+02:00", True, False),            # 11:30 UTC, other zone
    ("2027-06-01T00:00:00+00:00", True, True),             # clock went back: check anyway
    ("garbage", True, True),
    (42, True, True),
    ("2026-12-19T11:00:00", True, False),                  # naive is read as UTC
    (None, 1, False),                                      # only True means on
    (None, "yes", False),
])
def test_check_due(last, enabled, due):
    assert check_due(NOW, last, enabled) is due


def test_check_due_with_a_naive_now_and_a_bad_now():
    assert check_due(dt.datetime(2026, 12, 19, 12), "2026-12-19T11:00:00+00:00", True) is False
    assert check_due("garbage", None, True) is False


# ───────────────────────── latest_release ─────────────────────────

def test_latest_release_reads_the_redirect():
    op = Opener({LATEST: redirect("https://github.com/Ahmed-Idani/day-widget/releases/tag/v0.4.0")})
    assert latest_release(opener=op, version="0.3.0") == "v0.4.0"
    req = op.requests[0]
    assert req.full_url == LATEST
    assert req.get_method() == "HEAD"
    sent = {k.lower(): v for k, v in req.header_items()}
    assert sent == {"user-agent": "Day-widget/0.3.0"}       # nothing else about the user


def test_latest_release_relative_redirect():
    op = Opener({LATEST: redirect("/Ahmed-Idani/day-widget/releases/tag/v1.0.0", 301)})
    assert latest_release(opener=op) == "v1.0.0"


def test_latest_release_redirect_as_a_response():
    loc = "https://github.com/Ahmed-Idani/day-widget/releases/tag/v0.5.0"
    op = Opener({LATEST: Resp(status=302, headers=headers(Location=loc))})
    assert latest_release(opener=op) == "v0.5.0"


@pytest.mark.parametrize("answer", [
    redirect("https://github.com/Ahmed-Idani/day-widget/releases"),        # no release yet
    redirect("https://evil.example/Ahmed-Idani/day-widget/releases/tag/v9.0.0"),
    redirect("http://github.com/Ahmed-Idani/day-widget/releases/tag/v9.0.0"),
    redirect("https://github.com/someone/else/releases/tag/v9.0.0"),
    redirect("https://github.com/Ahmed-Idani/day-widget/releases/tag/v1;rm -rf"),
    redirect("https://github.com/Ahmed-Idani/day-widget/releases/tag/v1/../../x"),
    redirect("https://github.com/Ahmed-Idani/day-widget/releases/tag/%2e%2e%2fx"),
    redirect("https://github.com/Ahmed-Idani/day-widget/releases/tag/"),
    redirect("https://github.com/Ahmed-Idani/day-widget/releases/tag/" + "v" * 100),
    urllib.error.HTTPError(LATEST, 302, "Found", headers(), None),          # no Location
    urllib.error.HTTPError(LATEST, 500, "Oops", headers(), None),
    urllib.error.HTTPError(LATEST, 404, "Not Found", headers(), None),
    urllib.error.URLError("no network"),
    socket.timeout("timed out"),
    TimeoutError(),
    ConnectionResetError(),
    ValueError("bad url"),
    Resp(b"<html>a page</html>"),                                           # 200, no redirect
])
def test_latest_release_gives_none_and_never_raises(answer):
    assert latest_release(opener=Opener({LATEST: answer})) is None


def test_latest_release_passes_the_timeout():
    seen = []

    class Op(Opener):
        def open(self, req, timeout=None):
            seen.append(timeout)
            return super().open(req, timeout)
    latest_release(timeout=3, opener=Op({LATEST: socket.timeout()}))
    assert seen == [3]


def test_no_redirect_handler_hands_back_the_redirect():
    # the real opener must not follow /releases/latest (it would fetch a whole page)
    h = updates._NoRedirect()
    assert h.redirect_request(None, None, 302, "Found", {}, "https://github.com/x") is None
    https = updates._HttpsOnly()
    req = urllib.request.Request("https://github.com/a")
    assert https.redirect_request(req, None, 302, "Found", {}, "http://example.com/a") is None
    assert https.redirect_request(req, None, 302, "Found", {}, "https://example.com/a") is not None


# ───────────────────────── releases to download ─────────────────────────

def tar_bytes(entries):
    """entries: list of (TarInfo, bytes or None)."""
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w:gz", format=tarfile.PAX_FORMAT) as tar:
        for info, data in entries:
            if data is not None:
                info.size = len(data)
                tar.addfile(info, io.BytesIO(data))
            else:
                tar.addfile(info)
    return buf.getvalue()


def file_entry(name, data, mode=0o644):
    info = tarfile.TarInfo(name)
    info.mode = mode
    return info, data


def dir_entry(name):
    info = tarfile.TarInfo(name)
    info.type = tarfile.DIRTYPE
    info.mode = 0o755
    return info, None


def release_entries(tag, version=None):
    version = version or tag.lstrip("v")
    top = f"day-widget-{tag}"
    return [
        dir_entry(top),
        file_entry(f"{top}/day_widget.py", f'#!/usr/bin/env python3\n__version__ = "{version}"\n'
                   .encode(), 0o755),
        file_entry(f"{top}/day_core.py", b"# core\n"),
        file_entry(f"{top}/pixel.py", b"# pixel\n"),
        file_entry(f"{top}/themes.py", b"# themes\n"),
        file_entry(f"{top}/nightshift.py", b"# night\n"),
        file_entry(f"{top}/updates.py", b"# updates\n"),
        dir_entry(f"{top}/tests"),
        file_entry(f"{top}/tests/test_core.py", b"# test\n"),
        file_entry(f"{top}/README.md", b"# Day\n"),
    ]


def routes_for(tag, archive, sums=None):
    name = f"day-widget-{tag}.tar.gz"
    if sums is None:
        sums = f"{hashlib.sha256(archive).hexdigest()}  {name}\n".encode()
    return {f"{DL}/{tag}/SHA256SUMS": sums, f"{DL}/{tag}/{name}": archive}


def test_download_and_verify_ok(tmp_path):
    archive = tar_bytes(release_entries("v0.4.0"))
    op = Opener(routes_for("v0.4.0", archive))
    r = download_and_verify("v0.4.0", str(tmp_path / "dl"), opener=op, version="0.3.0")
    assert r.ok, r.error
    assert updates.read_version(os.path.join(r.value, "day_widget.py")) == "0.4.0"
    assert os.path.isfile(os.path.join(r.value, "tests", "test_core.py"))
    assert all(req.get_header("User-agent") == "Day-widget/0.3.0" for req in op.requests)
    assert all(req.full_url.startswith(DL + "/v0.4.0/") for req in op.requests)


def test_download_accepts_binary_mode_sums(tmp_path):
    archive = tar_bytes(release_entries("v0.4.0"))
    sums = f"{'0' * 64}  other.tar.gz\n{hashlib.sha256(archive).hexdigest()} *day-widget-v0.4.0.tar.gz\n"
    op = Opener(routes_for("v0.4.0", archive, sums.encode()))
    assert download_and_verify("v0.4.0", str(tmp_path), opener=op).ok


def test_checksum_mismatch_is_rejected(tmp_path):
    archive = tar_bytes(release_entries("v0.4.0"))
    routes = routes_for("v0.4.0", archive)
    routes[f"{DL}/v0.4.0/day-widget-v0.4.0.tar.gz"] = archive[:-1] + bytes([archive[-1] ^ 1])   # tampered
    r = download_and_verify("v0.4.0", str(tmp_path), opener=Opener(routes))
    assert not r.ok and "checksum" in r.error
    leftovers = [f for _d, _s, fs in os.walk(tmp_path) for f in fs]
    assert leftovers == []                    # the bad archive was not kept, nothing extracted


@pytest.mark.parametrize("sums", [b"", b"not a checksum file\n",
                                  b"abc  day-widget-v0.4.0.tar.gz\n",
                                  ("0" * 64 + "  day-widget-v0.4.0.tar.gz.evil\n").encode()])
def test_missing_checksum_is_rejected(tmp_path, sums):
    archive = tar_bytes(release_entries("v0.4.0"))
    r = download_and_verify("v0.4.0", str(tmp_path), opener=Opener(routes_for("v0.4.0", archive, sums)))
    assert not r.ok and "checksum" in r.error


@pytest.mark.parametrize("error", [urllib.error.URLError("down"), socket.timeout(),
                                   urllib.error.HTTPError(DL, 404, "Not Found", headers(), None)])
def test_download_network_errors_become_a_result(tmp_path, error):
    archive = tar_bytes(release_entries("v0.4.0"))
    routes = routes_for("v0.4.0", archive)
    routes[f"{DL}/v0.4.0/day-widget-v0.4.0.tar.gz"] = error
    r = download_and_verify("v0.4.0", str(tmp_path), opener=Opener(routes))
    assert not r.ok and "download" in r.error


def test_download_too_big_is_refused(tmp_path, monkeypatch):
    monkeypatch.setattr(updates, "MAX_ARCHIVE", 100)
    archive = tar_bytes(release_entries("v0.4.0"))
    r = download_and_verify("v0.4.0", str(tmp_path), opener=Opener(routes_for("v0.4.0", archive)))
    assert not r.ok


@pytest.mark.parametrize("tag", ["", "latest", "v0.4", "../v0.4.0", "v0.4.0/../../x", None, 4,
                                 "v0.4.0-rc1"])
def test_bad_tag_downloads_nothing(tmp_path, tag):
    op = Opener({})
    r = download_and_verify(tag, str(tmp_path), opener=op)
    assert not r.ok and op.requests == []


def test_version_mismatch_is_rejected(tmp_path):
    archive = tar_bytes(release_entries("v0.4.0", version="0.3.0"))
    r = download_and_verify("v0.4.0", str(tmp_path), opener=Opener(routes_for("v0.4.0", archive)))
    assert not r.ok and "0.3.0" in r.error


def test_archive_without_day_is_rejected(tmp_path):
    archive = tar_bytes([dir_entry("day-widget-v0.4.0"),
                         file_entry("day-widget-v0.4.0/README.md", b"hi")])
    r = download_and_verify("v0.4.0", str(tmp_path), opener=Opener(routes_for("v0.4.0", archive)))
    assert not r.ok


def test_not_a_tarball_is_rejected(tmp_path):
    archive = b"this is not gzip"
    r = download_and_verify("v0.4.0", str(tmp_path), opener=Opener(routes_for("v0.4.0", archive)))
    assert not r.ok and "safe" in r.error


# ───────────────────────── malicious archives ─────────────────────────

def link_entry(name, target, kind=tarfile.SYMTYPE):
    info = tarfile.TarInfo(name)
    info.type = kind
    info.linkname = target
    return info, None


def special_entry(name, kind):
    info = tarfile.TarInfo(name)
    info.type = kind
    info.devmajor, info.devminor = 1, 3
    return info, None


TOP = "day-widget-v0.4.0"
EVIL = [
    ("absolute path", [file_entry("/tmp/day-evil-absolute", b"x")]),
    ("dot dot", [file_entry(f"{TOP}/../../evil.py", b"x")]),
    ("dot dot at the start", [file_entry("../evil.py", b"x")]),
    ("backslash dot dot", [file_entry(f"{TOP}\\..\\..\\evil.py", b"x")]),
    ("symlink out", [link_entry(f"{TOP}/out", "/etc")]),
    ("symlink up", [link_entry(f"{TOP}/out", "../../..")]),
    ("symlink then a file through it", [link_entry(f"{TOP}/out", "../../outside"),
                                        file_entry(f"{TOP}/out/evil.py", b"x")]),
    ("hardlink out", [link_entry(f"{TOP}/hard", "/etc/passwd", tarfile.LNKTYPE)]),
    ("hardlink up", [link_entry(f"{TOP}/hard", "../outside/secret", tarfile.LNKTYPE)]),
    ("char device", [special_entry(f"{TOP}/null", tarfile.CHRTYPE)]),
    ("block device", [special_entry(f"{TOP}/disk", tarfile.BLKTYPE)]),
    ("fifo", [special_entry(f"{TOP}/pipe", tarfile.FIFOTYPE)]),
]


@pytest.mark.parametrize("label, bad", EVIL, ids=[e[0] for e in EVIL])
def test_unsafe_archives_are_rejected(tmp_path, label, bad):
    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "secret").write_text("keep me")
    archive = tar_bytes(release_entries("v0.4.0") + bad)
    dest = tmp_path / "dl" / "deeper"
    r = download_and_verify("v0.4.0", str(dest), opener=Opener(routes_for("v0.4.0", archive)))
    assert not r.ok and "safe" in r.error, label
    assert sorted(os.listdir(outside)) == ["secret"]
    assert (outside / "secret").read_text() == "keep me"
    assert not os.path.exists("/tmp/day-evil-absolute")
    assert not (tmp_path / "evil.py").exists() and not (tmp_path / "dl" / "evil.py").exists()


@pytest.mark.parametrize("label, bad", EVIL, ids=[e[0] for e in EVIL])
def test_unsafe_archives_are_rejected_without_the_tarfile_filter(tmp_path, monkeypatch, label, bad):
    """Ubuntu 22.04's Python 3.10 may lack tarfile.data_filter: our own checks must be enough."""
    monkeypatch.delattr(tarfile, "data_filter", raising=False)
    test_unsafe_archives_are_rejected(tmp_path, label, bad)


def test_safe_extract_rejects_on_its_own(tmp_path):
    """Without download_and_verify around it, so the checks can't be skipped by accident."""
    p = tmp_path / "a.tar.gz"
    p.write_bytes(tar_bytes([file_entry("../x", b"x")]))
    (tmp_path / "out").mkdir()
    with pytest.raises(updates.UnsafeArchive):
        updates.safe_extract(str(p), str(tmp_path / "out"))


def test_links_that_stay_inside_are_skipped_not_followed(tmp_path):
    archive = tar_bytes(release_entries("v0.4.0") + [link_entry(f"{TOP}/alias.py", "day_core.py"),
                                                      link_entry(f"{TOP}/h.py", f"{TOP}/pixel.py",
                                                                 tarfile.LNKTYPE)])
    r = download_and_verify("v0.4.0", str(tmp_path), opener=Opener(routes_for("v0.4.0", archive)))
    assert r.ok, r.error
    assert not os.path.lexists(os.path.join(r.value, "alias.py"))
    assert not os.path.lexists(os.path.join(r.value, "h.py"))


def test_setuid_bits_are_dropped(tmp_path):
    entries = release_entries("v0.4.0") + [file_entry(f"{TOP}/tool.py", b"x", 0o4777)]
    archive = tar_bytes(entries)
    r = download_and_verify("v0.4.0", str(tmp_path), opener=Opener(routes_for("v0.4.0", archive)))
    assert r.ok, r.error
    assert stat.S_IMODE(os.stat(os.path.join(r.value, "tool.py")).st_mode) == 0o755
    assert stat.S_IMODE(os.stat(os.path.join(r.value, "day_core.py")).st_mode) == 0o644


def test_too_many_members_is_rejected(tmp_path, monkeypatch):
    monkeypatch.setattr(updates, "MAX_MEMBERS", 5)
    archive = tar_bytes(release_entries("v0.4.0"))
    r = download_and_verify("v0.4.0", str(tmp_path), opener=Opener(routes_for("v0.4.0", archive)))
    assert not r.ok


def test_real_release_archive_format(tmp_path):
    """The archive the release workflow makes (git archive --prefix) passes every check."""
    if not os.path.isdir(os.path.join(ROOT, ".git")) and not os.path.isfile(os.path.join(ROOT, ".git")):
        pytest.skip("not a git checkout")
    version = updates.read_version(os.path.join(ROOT, "day_widget.py"))
    tag = f"v{version}"
    out = tmp_path / "a.tar.gz"
    try:
        subprocess.run(["git", "-C", ROOT, "archive", "--format=tar.gz",
                        f"--prefix=day-widget-{tag}/", "-o", str(out), "HEAD"],
                       check=True, capture_output=True)
    except (OSError, subprocess.CalledProcessError):
        pytest.skip("git archive is not available here")
    archive = out.read_bytes()
    r = download_and_verify(tag, str(tmp_path / "dl"), opener=Opener(routes_for(tag, archive)))
    assert r.ok, r.error
    assert set(updates.app_files(r.value)) >= {"day_widget.py", "day_core.py"}


# ───────────────────────── install ─────────────────────────

def make_tree(folder, version, extra=()):
    os.makedirs(folder, exist_ok=True)
    with open(os.path.join(folder, "day_widget.py"), "w") as f:
        f.write(f'__version__ = "{version}"\n')
    for name in ("day_core.py", "pixel.py", "themes.py", "nightshift.py", "updates.py") + tuple(extra):
        with open(os.path.join(folder, name), "w") as f:
            f.write(f"# {name} {version}\n")
    return folder


@pytest.fixture
def home(tmp_path, monkeypatch):
    """An installed Day, laid out the way install.sh does it, with the user's files around it."""
    share = tmp_path / "share"
    monkeypatch.setenv("XDG_DATA_HOME", str(share))
    base = share / "day-widget"
    app = base / "app"
    make_tree(str(app), "0.3.0")
    (base / "data.json").write_text('{"days": {"2026-12-19": [{"title": "keep me"}]}}')
    (base / "data.json.broken-20261201-101010").write_text("an old backup")
    (base / "my-notes.txt").write_text("not Day's")
    return base


def user_files(base):
    return {p: open(os.path.join(base, p), "rb").read()
            for p in os.listdir(base) if os.path.isfile(os.path.join(base, p))}


def test_install_replaces_the_app_and_keeps_the_users_data(home, tmp_path):
    before = user_files(home)
    new = make_tree(str(tmp_path / "new"), "0.4.0", extra=("day_qt.py",))
    (tmp_path / "new" / "README.md").write_text("docs are not installed")
    os.makedirs(tmp_path / "new" / "tests")
    r = install(new, str(home / "app"), data_path=str(home / "data.json"))
    assert r.ok, r.error
    assert user_files(home) == before                        # data.json and friends untouched
    assert updates.read_version(str(home / "app" / "day_widget.py")) == "0.4.0"
    assert sorted(os.listdir(home / "app")) == ["day_core.py", "day_qt.py", "day_widget.py",
                                                 "nightshift.py", "pixel.py", "themes.py",
                                                 "updates.py"]
    assert stat.S_IMODE(os.stat(home / "app" / "day_widget.py").st_mode) == 0o755
    assert stat.S_IMODE(os.stat(home / "app" / "day_core.py").st_mode) == 0o644
    assert updates.read_version(str(home / "app.previous" / "day_widget.py")) == "0.3.0"
    assert sorted(os.listdir(home)) == ["app", "app.previous", "data.json",
                                        "data.json.broken-20261201-101010", "my-notes.txt"]


def test_second_install_keeps_one_backup(home, tmp_path):
    assert install(make_tree(str(tmp_path / "a"), "0.4.0"), str(home / "app")).ok
    assert install(make_tree(str(tmp_path / "b"), "0.5.0"), str(home / "app")).ok
    assert updates.read_version(str(home / "app" / "day_widget.py")) == "0.5.0"
    assert updates.read_version(str(home / "app.previous" / "day_widget.py")) == "0.4.0"
    assert sorted(os.listdir(home)) == ["app", "app.previous", "data.json",
                                        "data.json.broken-20261201-101010", "my-notes.txt"]


def test_rollback(home, tmp_path):
    assert install(make_tree(str(tmp_path / "a"), "0.4.0"), str(home / "app")).ok
    before = user_files(home)
    assert rollback(str(home / "app")).ok
    assert updates.read_version(str(home / "app" / "day_widget.py")) == "0.3.0"
    assert updates.read_version(str(home / "app.previous" / "day_widget.py")) == "0.4.0"
    assert user_files(home) == before


def test_rollback_without_a_backup(home):
    r = rollback(str(home / "app"))
    assert not r.ok and r.error
    assert updates.read_version(str(home / "app" / "day_widget.py")) == "0.3.0"


def test_failed_swap_leaves_the_old_version_working(home, tmp_path, monkeypatch):
    before = user_files(home)
    real = os.rename

    def flaky(src, dst):
        if os.path.basename(str(src)).startswith(".app-new-"):
            raise PermissionError(13, "Permission denied")
        return real(src, dst)
    monkeypatch.setattr(os, "rename", flaky)
    r = install(make_tree(str(tmp_path / "new"), "0.4.0"), str(home / "app"))
    assert not r.ok and "Nothing was changed" in r.error
    assert updates.read_version(str(home / "app" / "day_widget.py")) == "0.3.0"
    assert sorted(os.listdir(home / "app")) == ["day_core.py", "day_widget.py", "nightshift.py",
                                                "pixel.py", "themes.py", "updates.py"]
    assert not any(n.startswith(".app-new-") for n in os.listdir(home))   # no leftovers
    assert user_files(home) == before


def test_failed_copy_leaves_the_old_version_working(home, tmp_path, monkeypatch):
    def broken(*a, **k):
        raise OSError(28, "No space left on device")
    monkeypatch.setattr(updates.shutil, "copyfile", broken)
    r = install(make_tree(str(tmp_path / "new"), "0.4.0"), str(home / "app"))
    assert not r.ok and "No space left" in r.error
    assert updates.read_version(str(home / "app" / "day_widget.py")) == "0.3.0"
    assert not os.path.exists(home / "app.previous")
    assert not any(n.startswith(".app-new-") for n in os.listdir(home))


def test_install_refuses_when_data_is_inside_the_app_folder(home, tmp_path):
    (home / "app" / "data.json").write_text("{}")
    for data_path in (str(home / "app" / "data.json"), None):    # by path, or as a stray file
        r = install(make_tree(str(tmp_path / "new"), "0.4.0"), str(home / "app"), data_path)
        assert not r.ok
        assert (home / "app" / "data.json").read_text() == "{}"
        assert updates.read_version(str(home / "app" / "day_widget.py")) == "0.3.0"


def test_install_refuses_a_data_path_inside_even_if_missing(home, tmp_path):
    r = install(make_tree(str(tmp_path / "new"), "0.4.0"), str(home / "app"),
                data_path=str(home / "app" / "sub" / "data.json"))
    assert not r.ok


def test_install_refuses_other_files_in_the_app_folder(home, tmp_path):
    (home / "app" / "notes.txt").write_text("mine")
    r = install(make_tree(str(tmp_path / "new"), "0.4.0"), str(home / "app"))
    assert not r.ok and "notes.txt" in r.error
    assert (home / "app" / "notes.txt").read_text() == "mine"


def test_install_ignores_pycache(home, tmp_path):
    os.makedirs(home / "app" / "__pycache__")
    assert install(make_tree(str(tmp_path / "new"), "0.4.0"), str(home / "app")).ok


def test_install_refuses_a_strange_backup_folder(home, tmp_path):
    os.makedirs(home / "app.previous")
    (home / "app.previous" / "precious.txt").write_text("mine")
    r = install(make_tree(str(tmp_path / "new"), "0.4.0"), str(home / "app"))
    assert not r.ok
    assert (home / "app.previous" / "precious.txt").read_text() == "mine"
    assert updates.read_version(str(home / "app" / "day_widget.py")) == "0.3.0"


@pytest.mark.parametrize("what", ["no day_widget.py", "no version", "no app"])
def test_install_refuses_bad_input(home, tmp_path, what):
    new = make_tree(str(tmp_path / "new"), "0.4.0")
    app = str(home / "app")
    if what == "no day_widget.py":
        os.remove(os.path.join(new, "day_widget.py"))
    elif what == "no version":
        with open(os.path.join(new, "day_widget.py"), "w") as f:
            f.write("print('hi')\n")
    else:
        app = str(tmp_path / "nowhere" / "app")
    r = install(new, app)
    assert not r.ok and r.error
    assert updates.read_version(str(home / "app" / "day_widget.py")) == "0.3.0"


# ───────────────────────── the manifest ─────────────────────────

def test_parse_manifest():
    text = "# a comment\n\n*.py   # trailing comment\n  day/**/*.py \nrequirements.txt\nd a y.py\n"
    assert updates.parse_manifest(text) == ["*.py", "day/**/*.py", "requirements.txt", "day.py"]


@pytest.mark.parametrize("line", ["/etc/passwd", "../x.py", "day/../../x.py", "a/./b.py", ".hidden.py",
                                  "day/.git/config", "a//b.py", "day/", "day/a**.py", "C:\\x.py",
                                  "day\\x.py", "x;rm.py", "$HOME.py", "~/x.py", "[ab].py"])
def test_parse_manifest_refuses_unsafe_lines(line):
    with pytest.raises(ValueError):
        updates.parse_manifest(f"*.py\n{line}\n")


def test_repo_manifest_is_valid_and_lists_the_app():
    files = updates.app_files(ROOT)
    assert {"day_widget.py", "day_core.py", "updates.py", "MANIFEST.txt"} <= set(files)
    assert not any(f.startswith("tests/") or f.endswith(".md") for f in files)


@pytest.mark.parametrize("pattern, path, hit", [
    ("*.py", "day_widget.py", True),
    ("*.py", "day/a.py", False),                   # '*' stays in one folder
    ("day/**/*.py", "day/a.py", True),             # '**' can be no folder at all
    ("day/**/*.py", "day/qt/window.py", True),
    ("day/**/*.py", "day/scenes/deep/x.py", True),
    ("day/**/*.py", "day/a.txt", False),
    ("day/**/*.py", "dayx/a.py", False),
    ("day/**", "day/a/b.txt", True),
    ("requirements.txt", "requirements.txt", True),
    ("requirements.txt", "requirementsXtxt", False),   # '.' is literal
    ("?.py", "a.py", True),
    ("?.py", "ab.py", False),
])
def test_manifest_patterns(pattern, path, hit):
    assert bool(updates._pattern_re(pattern).fullmatch(path)) is hit


def make_release(folder, version, manifest="*.py\nday/**/*.py\nrequirements.txt\n",
                 reqs="PySide6==6.8.1\n", modules=("day/__init__.py", "day/scenes/desert.py",
                                                    "day/qt/window.py")):
    """A release laid out the Qt way: a day/ package, requirements.txt and a manifest."""
    make_tree(folder, version)
    for rel in modules:
        os.makedirs(os.path.join(folder, os.path.dirname(rel)), exist_ok=True)
        with open(os.path.join(folder, rel), "w") as f:
            f.write(f"# {rel} {version}\n")
    if reqs is not None:
        with open(os.path.join(folder, "requirements.txt"), "w") as f:
            f.write(reqs)
    if manifest is not None:
        with open(os.path.join(folder, "MANIFEST.txt"), "w") as f:
            f.write(manifest)
    for junk in ("README.md", "tests/test_core.py", "day/notes.txt", ".hidden.py", "assets/x.svg"):
        os.makedirs(os.path.join(folder, os.path.dirname(junk)), exist_ok=True)
        with open(os.path.join(folder, junk), "w") as f:
            f.write("not an app file\n")
    return folder


def tree(folder):
    return sorted(updates._tree(folder))


QT_APP = ["MANIFEST.txt", "day/__init__.py", "day/qt/window.py", "day/scenes/desert.py",
          "day_core.py", "day_widget.py", "nightshift.py", "pixel.py", "requirements.txt",
          "themes.py", "updates.py"]


def test_install_follows_the_new_releases_manifest(home, tmp_path):
    before = user_files(home)
    r = install(make_release(str(tmp_path / "new"), "0.4.0"), str(home / "app"))
    assert r.ok, r.error
    assert tree(home / "app") == QT_APP
    assert stat.S_IMODE(os.stat(home / "app" / "day_widget.py").st_mode) == 0o755
    assert stat.S_IMODE(os.stat(home / "app" / "day" / "qt" / "window.py").st_mode) == 0o644
    assert stat.S_IMODE(os.stat(home / "app" / "day" / "qt").st_mode) == 0o755
    assert user_files(home) == before


def test_install_from_one_manifest_layout_to_another(home, tmp_path):
    assert install(make_release(str(tmp_path / "a"), "0.4.0"), str(home / "app")).ok
    os.makedirs(home / "app" / "day" / "__pycache__")
    (home / "app" / "day" / "__pycache__" / "x.cpython-312.pyc").write_bytes(b"\0")
    newer = make_release(str(tmp_path / "b"), "0.5.0", manifest="*.py\nday/**/*.py\nrequirements.txt\n",
                         modules=("day/__init__.py", "day/ui.py"))
    r = install(newer, str(home / "app"))
    assert r.ok, r.error
    assert "day/qt/window.py" not in tree(home / "app")         # files the old layout had are gone
    assert "day/ui.py" in tree(home / "app")
    assert "day/qt/window.py" in tree(home / "app.previous")    # but kept in the backup


def test_install_without_a_manifest_takes_the_top_level_py_files(home, tmp_path):
    old_style = make_release(str(tmp_path / "new"), "0.4.0", manifest=None)
    r = install(old_style, str(home / "app"))
    assert r.ok, r.error
    assert tree(home / "app") == ["day_core.py", "day_widget.py", "nightshift.py", "pixel.py",
                                  "themes.py", "updates.py"]


@pytest.mark.parametrize("manifest", ["*.py\n../../outside.py\n", "/etc/passwd\n",
                                      "day/.secret/*.py\n", "day_core.py\n"])
def test_install_refuses_a_bad_manifest(home, tmp_path, manifest):
    r = install(make_release(str(tmp_path / "new"), "0.4.0", manifest=manifest), str(home / "app"))
    assert not r.ok and "Nothing was changed" in r.error
    assert updates.read_version(str(home / "app" / "day_widget.py")) == "0.3.0"
    assert not os.path.exists(home / "app.previous")


def test_install_never_copies_a_linked_file(home, tmp_path):
    new = make_release(str(tmp_path / "new"), "0.4.0")
    (tmp_path / "secret.py").write_text("secret")
    os.symlink(tmp_path / "secret.py", os.path.join(new, "leak.py"))
    os.symlink(tmp_path, os.path.join(new, "day", "linked"))
    assert install(new, str(home / "app")).ok
    assert "leak.py" not in tree(home / "app")
    assert not os.path.lexists(home / "app" / "day" / "linked")


def test_unlisted_files_in_a_manifest_install_are_still_refused(home, tmp_path):
    assert install(make_release(str(tmp_path / "a"), "0.4.0"), str(home / "app")).ok
    (home / "app" / "day" / "notes.txt").write_text("mine")
    r = install(make_release(str(tmp_path / "b"), "0.5.0"), str(home / "app"))
    assert not r.ok and "day/notes.txt" in r.error
    assert (home / "app" / "day" / "notes.txt").read_text() == "mine"


# ───────────────────────── venv and requirements ─────────────────────────

def make_venv(base):
    venv = base / "venv"
    os.makedirs(venv / "bin")
    os.makedirs(venv / "lib" / "python3.12" / "site-packages" / "PySide6")
    (venv / "pyvenv.cfg").write_text("home = /usr/bin\n")
    (venv / "bin" / "pip").write_text(f"#!{venv}/bin/python\n")
    (venv / "lib" / "python3.12" / "site-packages" / "PySide6" / "__init__.py").write_text("qt")
    return venv


def snapshot_tree(folder):
    return {p: open(os.path.join(folder, p), "rb").read() for p in updates._tree(folder)}


def test_venv_next_to_the_app_is_never_touched(home, tmp_path):
    venv = make_venv(home)
    before = snapshot_tree(venv)
    assert install(make_release(str(tmp_path / "a"), "0.4.0"), str(home / "app")).ok
    assert install(make_release(str(tmp_path / "b"), "0.5.0"), str(home / "app")).ok
    assert rollback(str(home / "app")).ok
    assert snapshot_tree(venv) == before
    assert sorted(os.listdir(home)) == ["app", "app.previous", "data.json",
                                        "data.json.broken-20261201-101010", "my-notes.txt", "venv"]


def test_a_venv_inside_the_app_folder_is_refused_not_deleted(home, tmp_path):
    make_venv(home / "app")
    r = install(make_release(str(tmp_path / "new"), "0.4.0"), str(home / "app"))
    assert not r.ok and "venv" in r.error
    assert (home / "app" / "venv" / "pyvenv.cfg").exists()


@pytest.mark.parametrize("old, new, changed", [
    (None, None, False),                                         # no requirements on either side
    (None, "PySide6==6.8.1\n", True),                            # the switch to Qt
    ("PySide6==6.8.1\n", "PySide6==6.8.1\n", False),
    ("PySide6==6.8.1\n", "# pinned\n\nPySide6==6.8.1   \r\n", False),   # comments and spacing
    ("PySide6==6.8.1\n", "PySide6==6.9.0\n", True),
    ("PySide6==6.8.1\n", None, True),
    ("", None, False),                                           # empty is the same as missing
])
def test_deps_changed(home, tmp_path, old, new, changed):
    if old is not None:
        # the current install already has a manifest that lists requirements.txt
        assert install(make_release(str(tmp_path / "old"), "0.3.5", reqs=old), str(home / "app")).ok
    r = install(make_release(str(tmp_path / "new"), "0.4.0", reqs=new), str(home / "app"))
    assert r.ok, r.error
    assert r.deps_changed is changed
    back = rollback(str(home / "app"))
    assert back.ok and back.deps_changed is changed


def test_requirements_next_to_the_app_do_not_count(home, tmp_path):
    """Only app/requirements.txt is compared; one in the install folder is not the app's."""
    (home / "requirements.txt").write_text("PySide6==6.8.1\n")
    r = install(make_release(str(tmp_path / "new"), "0.4.0"), str(home / "app"))
    assert r.ok and r.deps_changed is True


def test_a_failed_install_reports_no_deps_change(home, tmp_path, monkeypatch):
    monkeypatch.setattr(os, "rename", lambda *a: (_ for _ in ()).throw(PermissionError(13, "no")))
    r = install(make_release(str(tmp_path / "new"), "0.4.0"), str(home / "app"))
    assert not r.ok and r.deps_changed is False


# ───────────────────────── install.sh agrees ─────────────────────────

FAKE_CURL = """#!/bin/sh
# Serves the files in $SERVED instead of the network: curl -fsSL -o TARGET URL
[ "$2" = -o ] && cp "$SERVED/$(basename "$4")" "$3"
"""


def _run_installer(src, tmp_path, served=None, script=None):
    """Run src/install.sh for real, into a throwaway home. Never reaches sudo or the network.

    With `served`, a folder, it is piped into bash and "downloads" v0.4.0 from there;
    returns how that ended.
    """
    if hasattr(os, "geteuid") and os.geteuid() == 0:
        pytest.skip("install.sh refuses to run as root")
    probe = subprocess.run(["/usr/bin/python3", "-c", "import gi; gi.require_version('Gtk', '3.0');"
                            "from gi.repository import Gtk; import cairo"], capture_output=True)
    if probe.returncode != 0:
        pytest.skip("system GTK bindings missing: install.sh would try to install them")
    fake_bin = tmp_path / "fakebin"
    fake_bin.mkdir()
    for tool in ("sudo", "curl", "apt-get", "dnf", "pacman", "pkill"):
        (fake_bin / tool).write_text("#!/bin/sh\nexit 1\n")
        os.chmod(fake_bin / tool, 0o755)
    home = tmp_path / "home"
    env = {"HOME": str(home), "XDG_DATA_HOME": str(home / "share"),
           "XDG_CONFIG_HOME": str(home / "config"),
           "PATH": f"{fake_bin}:/usr/bin:/bin", "LANG": "C.UTF-8"}
    if served:
        (fake_bin / "curl").write_text(FAKE_CURL)
        if script is None:
            with open(os.path.join(src, "install.sh"), encoding="utf-8") as f:
                script = f.read()
        env.update(SERVED=str(served), DAY_WIDGET_VERSION="v0.4.0")
        return subprocess.run(["bash", "-s", "--", "--no-start"], input=script, env=env, cwd=tmp_path,
                              capture_output=True, text=True, timeout=60)
    env["DAY_WIDGET_LOCAL"] = "1"
    out = subprocess.run(["bash", os.path.join(src, "install.sh"), "--no-start"], env=env,
                         capture_output=True, text=True, timeout=60)
    assert out.returncode == 0, out.stdout + out.stderr
    return home / "share" / "day-widget"


def test_installer_and_updater_install_the_same_files_from_this_repo(tmp_path):
    base = _run_installer(ROOT, tmp_path)
    assert tree(base / "app") == updates.app_files(ROOT)
    assert stat.S_IMODE(os.stat(base / "app" / "day_widget.py").st_mode) == 0o755
    assert updates.default_app_dir() != str(base / "app")      # the test did not touch the real one


@pytest.mark.parametrize("manifest", ["*.py\nday/**/*.py\nrequirements.txt\n", None])
def test_installer_and_updater_agree_on_other_layouts(tmp_path, manifest):
    src = make_release(str(tmp_path / "src"), "0.4.0", manifest=manifest)
    for name in ("install.sh",):
        with open(os.path.join(ROOT, name), "rb") as f, open(os.path.join(src, name), "wb") as g:
            g.write(f.read())
    os.makedirs(os.path.join(src, "assets"), exist_ok=True)
    with open(os.path.join(src, "assets", "day-widget.svg"), "w") as f:
        f.write("<svg/>")
    base = _run_installer(src, tmp_path)
    assert tree(base / "app") == updates.app_files(src)
    if manifest:
        assert tree(base / "app") == QT_APP


@pytest.fixture
def served(tmp_path):
    """A release as GitHub has it: the archive and its checksum."""
    src = make_release(str(tmp_path / "day-widget-v0.4.0"), "0.4.0")
    os.makedirs(os.path.join(src, "assets"), exist_ok=True)
    with open(os.path.join(src, "assets", "day-widget.svg"), "w") as f:
        f.write("<svg/>")
    folder = tmp_path / "served"
    folder.mkdir()
    name = "day-widget-v0.4.0.tar.gz"
    with tarfile.open(folder / name, "w:gz") as tar:
        tar.add(src, "day-widget-v0.4.0")
    digest = hashlib.sha256((folder / name).read_bytes()).hexdigest()
    (folder / "SHA256SUMS").write_text(f"{digest}  {name}\n")
    return folder


def test_installer_checks_what_it_downloads(tmp_path, served):
    out = _run_installer(ROOT, tmp_path, served)
    assert out.returncode == 0, out.stdout + out.stderr
    assert (tmp_path / "home" / "share" / "day-widget" / "app" / "day_widget.py").exists()


def test_installer_refuses_a_changed_download(tmp_path, served):
    with open(served / "day-widget-v0.4.0.tar.gz", "ab") as f:
        f.write(b"x")
    app = tmp_path / "home" / "share" / "day-widget" / "app"
    os.makedirs(app)
    (app / "day_widget.py").write_text("the one before")
    out = _run_installer(ROOT, tmp_path, served)
    assert out.returncode == 1 and "checksum" in out.stderr
    assert (app / "day_widget.py").read_text() == "the one before"


def test_half_an_installer_does_nothing(tmp_path, served):
    with open(os.path.join(ROOT, "install.sh"), encoding="utf-8") as f:
        script = f.read()
    out = _run_installer(ROOT, tmp_path, served, script[:script.index("# ── 5. launch")])
    assert out.returncode != 0 and "Installing" not in out.stdout
    assert not (tmp_path / "home").exists()


def test_installer_keeps_data_and_venv(tmp_path):
    base = tmp_path / "home" / "share" / "day-widget"
    os.makedirs(base / "app")
    (base / "app" / "stale_module.py").write_text("from an older version")
    (base / "data.json").write_text('{"days": {}}')
    venv = make_venv(base)
    before = snapshot_tree(venv)
    _run_installer(ROOT, tmp_path)
    assert (base / "data.json").read_text() == '{"days": {}}'
    assert snapshot_tree(venv) == before
    assert not (base / "app" / "stale_module.py").exists()      # app/ is rebuilt from the manifest


def test_a_new_interface_that_cannot_be_refreshed_does_not_break_an_update(tmp_path):
    """Set up with --new earlier; now its venv does not work (no network, broken Python)."""
    base = tmp_path / "home" / "share" / "day-widget"
    os.makedirs(base)
    before = snapshot_tree(make_venv(base))
    apps = tmp_path / "home" / "share" / "applications"
    os.makedirs(apps)
    entry = apps / "io.github.ahmed_idani.DayWidget.New.desktop"
    entry.write_text("[Desktop Entry]")
    _run_installer(ROOT, tmp_path)              # checks that the installer succeeds
    assert snapshot_tree(base / "venv") == before
    assert entry.exists() and (base / "app" / "day_widget.py").exists()


def test_updates_imports_only_the_standard_library():
    """No GTK, no Qt, nothing from pip: any UI can use it."""
    import ast
    with open(os.path.join(ROOT, "updates.py"), encoding="utf-8") as f:
        mod = ast.parse(f.read())
    names = set()
    for node in ast.walk(mod):
        if isinstance(node, ast.Import):
            names |= {a.name.split(".")[0] for a in node.names}
        elif isinstance(node, ast.ImportFrom):
            names.add((node.module or "").split(".")[0])
    stdlib = getattr(sys, "stdlib_module_names", None)
    if stdlib is None:
        pytest.skip("Python < 3.10")
    assert names and names <= set(stdlib), names - set(stdlib)


def test_installer_layout_is_what_the_updater_expects():
    with open(os.path.join(ROOT, "install.sh"), encoding="utf-8") as f:
        sh = f.read()
    assert 'APP_DIR="$DATA_HOME/day-widget/app"' in sh        # what default_app_dir() assumes
    assert "MANIFEST.txt" in sh


# ───────────────────────── can_self_update ─────────────────────────

def test_can_self_update_from_the_installed_copy(home):
    assert can_self_update(str(home / "app" / "day_widget.py")) is True


def test_cannot_self_update_from_a_clone():
    assert can_self_update(os.path.join(ROOT, "day_widget.py")) is False


def test_cannot_self_update_from_another_folder(tmp_path, home):
    make_tree(str(tmp_path / "elsewhere"), "0.3.0")
    assert can_self_update(str(tmp_path / "elsewhere" / "day_widget.py")) is False


def test_cannot_self_update_with_git_in_the_app_folder(home):
    os.makedirs(home / "app" / ".git")
    assert can_self_update(str(home / "app" / "day_widget.py")) is False


def test_cannot_self_update_with_other_files_in_the_app_folder(home):
    (home / "app" / "data.json").write_text("{}")
    assert can_self_update(str(home / "app" / "day_widget.py")) is False


@pytest.mark.skipif(hasattr(os, "geteuid") and os.geteuid() == 0, reason="root can write anywhere")
@pytest.mark.parametrize("which", ["app", "parent"])
def test_cannot_self_update_a_read_only_install(home, which):
    folder = home / "app" if which == "app" else home
    os.chmod(folder, 0o555)
    try:
        assert can_self_update(str(home / "app" / "day_widget.py")) is False
    finally:
        os.chmod(folder, 0o755)


@pytest.mark.parametrize("bad", [None, "", 5, "/nonexistent/day-widget/app/day_widget.py"])
def test_can_self_update_never_raises(bad):
    assert can_self_update(bad) is False


def test_can_self_update_through_a_symlinked_launcher(home, tmp_path):
    link = tmp_path / "day_widget.py"
    os.symlink(home / "app" / "day_widget.py", link)
    assert can_self_update(str(link)) is True
