"""Tests for updates.py: version checks, downloads, safe extraction, installing.

No real network: every test gets a fake opener, and sockets are blocked so a
mistake fails loudly instead of reaching GitHub.
"""
import datetime as dt
import email.message
import hashlib
import importlib
import io
import json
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
sys.path.insert(0, os.path.join(ROOT, "src"))
from parasang.system import updates  # noqa: E402
from parasang.system.updates import (check_due, download_and_verify, is_newer,  # noqa: E402
                     latest_release, parse_version, can_self_update)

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


NEW_HOME = "https://github.com/Ahmed-Idani/parasang/releases"


def test_latest_release_after_the_repository_was_renamed():
    """GitHub sends the old name to the new one first."""
    net = Opener({LATEST: redirect(f"{NEW_HOME}/latest", 301),
                  f"{NEW_HOME}/latest": redirect(f"{NEW_HOME}/tag/v1.2.0")})
    assert latest_release(opener=net) == "v1.2.0"
    assert [r.get_method() for r in net.requests] == ["HEAD", "HEAD"]
    assert latest_release(opener=Opener({LATEST: redirect(f"{NEW_HOME}/tag/v1.2.0")})) == "v1.2.0"


@pytest.mark.parametrize("there", [
    "http://github.com/Ahmed-Idani/parasang/releases/latest", "https://github.com.evil.example/Ahmed-Idani/b/releases/latest",
    "https://evil.example/Ahmed-Idani/parasang/releases/tag/v9.0.0", "https://github.com/else/day-widget/releases/latest", "https://github.com/Ahmed-Idani/b/c/releases/latest",
    "https://github.com.evil.example/Ahmed-Idani/b/releases/latest", "https://github.com/login", LATEST])
def test_latest_release_goes_nowhere_else(there):
    net = Opener({LATEST: redirect(there, 301)})
    assert latest_release(opener=net) is None
    assert {r.full_url for r in net.requests} == {LATEST} and len(net.requests) <= 4     # no endless circle


def test_the_archive_may_have_another_name(tmp_path):
    """After the app or the repository was renamed: only SHA256SUMS says what the file is called."""
    data = tar_bytes([dir_entry("parasang"), file_entry("parasang/day_widget.py", b'__version__ = "1.2.0"\n')])
    sums = f"{hashlib.sha256(data).hexdigest()}  parasang-v1.2.0.tar.gz\n".encode()
    r = download_and_verify("v1.2.0", str(tmp_path), opener=Opener({
        f"{DL}/v1.2.0/SHA256SUMS": sums, f"{DL}/v1.2.0/parasang-v1.2.0.tar.gz": data}))
    assert r.ok and updates.version_in(r.value) == "1.2.0"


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
    assert set(updates.app_files(r.value)) >= {"day_widget.py", "src/parasang/timer/store.py", "src/parasang/qt/app.py"}


def make_tree(folder, version, extra=()):
    os.makedirs(folder, exist_ok=True)
    with open(os.path.join(folder, "day_widget.py"), "w") as f:
        f.write(f'__version__ = "{version}"\n')
    for name in ("day_core.py", "pixel.py", "themes.py", "nightshift.py", "updates.py") + tuple(extra):
        with open(os.path.join(folder, name), "w") as f:
            f.write(f"# {name} {version}\n")
    return folder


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
    assert {"day_widget.py", "src/parasang/qt/app.py", "src/parasang/system/updates.py", "MANIFEST.txt"} <= set(files)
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


def test_app_files_are_what_the_manifest_lists(tmp_path):
    src = make_release(str(tmp_path / "a"), "0.4.0")
    os.symlink("/etc/passwd", os.path.join(src, "linked.py"))
    assert updates.app_files(src) == QT_APP                     # no links, nothing hidden
    old = make_release(str(tmp_path / "b"), "0.3.0", manifest=None)
    assert updates.app_files(old) == [f for f in QT_APP if "/" not in f and f.endswith(".py")]


@pytest.mark.parametrize("manifest", ["*.py\n../../outside.py\n", "/etc/passwd\n", "*.py\n" * 300])
def test_app_files_refuses_a_bad_manifest(tmp_path, manifest):
    with pytest.raises(ValueError):
        updates.app_files(make_release(str(tmp_path / "a"), "0.4.0", manifest=manifest))


def test_other_requirements_are_another_library_folder(tmp_path):
    a, b, c = (make_release(str(tmp_path / n), "1.0.0", reqs=r) for n, r in (
        ("a", "PySide6==1\n"), ("b", "PySide6==2\n"), ("c", "# why\nPySide6==1   # this\n")))
    folder = updates.library_folder
    assert os.path.dirname(folder(a)) == str(tmp_path / "libs")
    assert folder(a) != folder(b) and folder(a) == folder(c)    # comments are not requirements


def test_updates_imports_only_the_standard_library():
    """No GTK, no Qt, nothing from pip: any UI can use it."""
    import ast
    with open(os.path.join(ROOT, "src", "parasang", "system", "updates.py"), encoding="utf-8") as f:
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
    names.discard("parasang")       # system/windows.py: tests/test_windows.py watches that one
    assert names and names <= set(stdlib), names - set(stdlib)


# ───────────────────────── can_self_update ─────────────────────────

@pytest.fixture
def home(tmp_path, monkeypatch):
    """The folder of an installed version 1.0.0."""
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "share"))
    base = tmp_path / "share" / "day-widget"
    make_release(str(base / "app"), "1.0.0")
    return base


def test_can_self_update_from_the_installed_copy(home):
    assert can_self_update(str(home / "app")) is True


def test_cannot_self_update_from_a_clone():
    assert can_self_update(ROOT) is False


def test_cannot_self_update_from_another_folder(tmp_path, home):
    make_tree(str(tmp_path / "elsewhere"), "0.3.0")
    assert can_self_update(str(tmp_path / "elsewhere")) is False


def test_cannot_self_update_with_git_in_the_app_folder(home):
    os.makedirs(home / "app" / ".git")
    assert can_self_update(str(home / "app")) is False


@pytest.mark.skipif(hasattr(os, "geteuid") and os.geteuid() == 0, reason="root can write anywhere")
@pytest.mark.parametrize("which", ["app", "parent"])
def test_cannot_self_update_a_read_only_install(home, which):
    folder = home / "app" if which == "app" else home
    os.chmod(folder, 0o555)
    try:
        assert can_self_update(str(home / "app")) is False
    finally:
        os.chmod(folder, 0o755)


@pytest.mark.parametrize("bad", [None, "", 5, "/nonexistent/day-widget/app"])
def test_can_self_update_never_raises(bad):
    assert can_self_update(bad) is False


def test_can_self_update_through_a_link(home, tmp_path):
    link = tmp_path / "app"
    os.symlink(home / "app", link)
    assert can_self_update(str(link)) is True


# ───────────────────────── what the UI calls ─────────────────────────

class Updater(updates.Updater):
    """The installed 1.0.0, with a pretend GitHub on which `tag` is the latest release."""

    def __init__(self, home, tag="v1.1.0", routes=None):
        self.net = Opener({LATEST: redirect(f"/Ahmed-Idani/day-widget/releases/tag/{tag}"),
                           **(routes or {})})
        super().__init__(str(home / "app"), self.net)


def test_check_tells_the_newer_version_and_asks_once_a_day(home):
    u = Updater(home)
    assert [u.check(), u.check(True), Updater(home).check()] == ["1.1.0"] * 3
    assert len(u.net.requests) == 1
    assert "1.0.0" in u.net.requests[0].headers["User-agent"]
    last = home / "last-check"
    saved = json.loads(last.read_text())
    saved["at"] = "2020-01-01T00:00:00+00:00"
    last.write_text(json.dumps(saved))
    later = Updater(home, "v1.2.0")
    assert later.check() == "1.2.0" and len(later.net.requests) == 1


@pytest.mark.parametrize("tag", ["v1.0.0", "v0.4.1", "v2.0.0-beta", "nonsense"])
def test_check_offers_nothing_that_is_not_newer(home, tag):
    assert Updater(home, tag).check() is None


def test_check_asks_nobody_when_it_is_off_or_a_clone(home, tmp_path):
    off = Updater(home)
    assert off.check(False) is None and off.check(None) is None and not off.net.requests
    clone = updates.Updater(ROOT, opener := Opener({}))
    assert clone.check() is None and not opener.requests


def test_check_without_a_connection_asks_again_the_next_time(home):
    offline = Updater(home, routes={LATEST: urllib.error.URLError("no wifi yet")})
    assert offline.check() is None and offline.check() is None
    assert len(offline.net.requests) == 2 and not (home / "last-check").exists()
    assert Updater(home).check() == "1.1.0"


def test_check_does_not_offer_what_did_not_start_here(home):
    make_release(str(home / "app.failed"), "1.1.0")
    assert Updater(home).check() is None
    os.remove(home / "last-check")
    assert Updater(home, "v1.1.1").check() == "1.1.1"


@pytest.mark.parametrize("text", ["", "{", "[]", '{"at": 5, "latest": 7}', '{"latest": "v9.0.0"}'])
def test_check_survives_a_damaged_memory(home, text):
    (home / "last-check").write_text(text)
    assert Updater(home).check() == "1.1.0"


HELPER = """__version__ = "1.1.0"
import sys, time
assert sys.argv[1:] == ["--install", "--from-app"]
print("Downloading 50%", flush=True)
"""


def release_with(helper):
    name = "day-widget-v1.1.0"
    data = tar_bytes([dir_entry(name), file_entry(f"{name}/day_widget.py", helper.encode())])
    return routes_for("v1.1.0", data)


def test_install_hands_over_to_the_new_release(home, monkeypatch):
    monkeypatch.setattr(updates, "own_scope", lambda: [])
    said = []
    u = Updater(home, routes=release_with(HELPER + "print('restarting', flush=True)\ntime.sleep(5)\n"))
    assert u.install(said.append) == ""
    assert said == ["Downloading", "Downloading 50%"]


@pytest.mark.parametrize("ending, answer", [
    ("print('The disk is full. Nothing was changed.'); sys.exit(1)",
     "The disk is full. Nothing was changed."),
    ("raise RuntimeError('oops')", "RuntimeError: oops")])
def test_install_tells_why_it_did_not_work(home, monkeypatch, ending, answer):
    monkeypatch.setattr(updates, "own_scope", lambda: [])
    before = tree(home / "app")
    assert Updater(home, routes=release_with(HELPER + ending)).install() == answer
    assert tree(home / "app") == before and not (home / "update").exists()


def test_install_without_a_connection_or_with_another_update_running(home):
    u = Updater(home, routes={f"{DL}/v1.1.0/SHA256SUMS": urllib.error.URLError("gone")})
    assert "connection" in u.install()
    with updates.only_one(str(home)):
        assert u.install() == updates.BUSY
    os.remove(home / "last-check")
    assert Updater(home, "v1.0.0").install() == "There is no newer version."


def _systemd_run(tmp_path, monkeypatch, script):
    tool = tmp_path / "systemd-run"
    tool.write_text("#!/bin/sh\n" + script)
    tool.chmod(0o755)
    monkeypatch.setenv("PATH", str(tmp_path) + ":/usr/bin:/bin")


def test_own_scope(tmp_path, monkeypatch):
    _systemd_run(tmp_path, monkeypatch, "exit 0\n")
    assert updates.own_scope()[:3] == ["systemd-run", "--user", "--scope"]
    for script in ("exit 1\n", "exec sleep 30\n"):
        _systemd_run(tmp_path, monkeypatch, script)
        assert updates.own_scope() == []
    monkeypatch.setenv("PATH", "/nonexistent")
    assert updates.own_scope() == []


def test_files_are_unpacked_byte_for_byte_on_windows_too():
    """Windows has no O_NOFOLLOW, and changes line ends in every file not opened as binary."""
    code = ("import os, sys; sys.path.insert(0, sys.argv[1]); del os.O_NOFOLLOW; os.O_BINARY = 0x8000\n"
            "from parasang.system import updates\n"
            "assert updates.NEW_FILE == os.O_WRONLY | os.O_CREAT | os.O_EXCL | 0x8000")
    src = os.path.join(os.path.dirname(__file__), "..", "src")
    if hasattr(os, "O_NOFOLLOW"):
        subprocess.run([sys.executable, "-c", code, src], check=True)
    else:
        assert updates.NEW_FILE & os.O_BINARY
