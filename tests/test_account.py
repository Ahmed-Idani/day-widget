"""The account client against a tiny stand-in server on this computer. No internet."""
import http.server
import json
import os
import sys
import threading
import urllib.parse
import urllib.request

import pytest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "src")))
from parasang.online.account import OFFLINE, Account, AccountError, server_url  # noqa: E402


class Stub:
    """answers: {"GET /me": (status, body, headers)}; seen: [(method, path, authorization, body)]"""

    def __init__(self):
        self.answers, self.seen, stub = {}, [], self

        class Handler(http.server.BaseHTTPRequestHandler):
            def answer(self):
                body = self.rfile.read(int(self.headers.get("Content-Length") or 0))
                stub.seen.append((self.command, self.path, self.headers.get("Authorization"), body))
                key = f"{self.command} {self.path.split('?')[0]}"
                status, data, headers = stub.answers.get(key, (404, {"detail": "no"}, {}))
                raw = data if isinstance(data, bytes) else json.dumps(data).encode()
                self.send_response(status)
                for k, v in {"Content-Length": len(raw), **headers}.items():
                    self.send_header(k, str(v))
                self.end_headers()
                self.wfile.write(raw)
            do_GET = do_POST = do_PUT = do_PATCH = do_DELETE = answer

            def log_message(self, *_a):
                pass
        self.http = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.url = f"http://127.0.0.1:{self.http.server_address[1]}"
        threading.Thread(target=self.http.serve_forever, daemon=True).start()

    def on(self, key, body, status=200, **headers):
        self.answers[key] = (status, body, headers)


@pytest.fixture
def stub():
    s = Stub()
    yield s
    s.http.shutdown()
    s.http.server_close()


@pytest.fixture
def account(stub, tmp_path):
    return Account(str(tmp_path / "account.json"), stub.url)


def browser(url, **change):
    """What the real server and browser do: come back to the app with a code."""
    q = {k: v[0] for k, v in urllib.parse.parse_qs(urllib.parse.urlsplit(url).query).items()}
    back = {"code": "once", "state": q["state"], **change}
    address = f"http://127.0.0.1:{q['port']}/?{urllib.parse.urlencode(back)}"

    def visit():
        try:
            urllib.request.urlopen(address, timeout=5).read()
        except OSError:
            pass
    threading.Thread(target=visit, daemon=True).start()


def test_signing_in_keeps_a_private_session(stub, account, tmp_path):
    stub.on("POST /auth/token", {"token": "secret"})
    account.sign_in(browser)
    sent = json.loads(stub.seen[-1][3])
    assert sent["code"] == "once" and len(sent["verifier"]) >= 43
    assert account.signed_in and Account(account.path, stub.url).token == "secret"
    if os.name == "posix":
        assert os.stat(account.path).st_mode & 0o777 == 0o600
    assert os.listdir(tmp_path) == ["account.json"]


def test_an_answer_with_the_wrong_state_is_ignored(stub, account):
    stub.on("POST /auth/token", {"token": "secret"})
    tries = []

    def attacker(url):
        browser(url, state="guessed")
        tries.append(1)
    ends = iter([False, False, False, True])
    with pytest.raises(AccountError, match="cancelled"):
        account.sign_in(attacker, lambda: next(ends, True))
    assert tries and not account.signed_in and stub.seen == []


def test_the_session_goes_only_to_the_server_that_gave_it(stub, account):
    account._keep("secret")
    assert Account(account.path, "https://evil.test").token is None
    other = Stub()
    stub.on("GET /me", {}, 302, Location=other.url + "/me")
    with pytest.raises(AccountError):
        account.call("GET", "/me")
    assert other.seen == []
    other.http.shutdown()


def test_an_ended_session_signs_out_here(stub, account):
    account._keep("old")
    stub.on("GET /me", {"detail": "Sign in again."}, 401)
    with pytest.raises(AccountError, match="Sign in again."):
        account.call("GET", "/me")
    assert not account.signed_in and not os.path.exists(account.path)


@pytest.mark.parametrize("status, body, says", [
    (404, {"detail": "No group has this code."}, "No group has this code."),
    (422, {"detail": [{"loc": "x"}]}, "did not accept"), (502, b"<html>", "server has a problem"),
    (400, b"\xff", "did not accept"), (200, b"not json", "Can't reach")])
def test_problems_are_said_in_words(stub, account, status, body, says):
    account._keep("t")
    stub.on("GET /me", body, status)
    with pytest.raises(AccountError, match=says):
        account.call("GET", "/me")
    assert account.signed_in


def test_without_a_network_nothing_breaks(stub, account):
    account._keep("t")
    stub.http.shutdown()
    stub.http.server_close()
    with pytest.raises(AccountError) as e:
        account.call("GET", "/me")
    assert str(e.value) == OFFLINE and account.signed_in
    account.sign_out()
    assert not account.signed_in


@pytest.mark.parametrize("raw", ["", "[]", "{}", '{"server": 1, "token": 2}', "\x00"])
def test_a_damaged_file_means_signed_out(stub, tmp_path, raw):
    (tmp_path / "account.json").write_text(raw)
    assert not Account(str(tmp_path / "account.json"), stub.url).signed_in


def test_only_https():
    assert server_url({}).startswith("https://")
    assert server_url({"DAY_WIDGET_SERVER": "http://127.0.0.1:8000/"}) == "http://127.0.0.1:8000"
    for bad in ("http://day.test", "ftp://x", "http://127.0.0.1.evil.test"):
        with pytest.raises(AccountError):
            server_url({"DAY_WIDGET_SERVER": bad})


@pytest.mark.skipif(not os.path.exists("/proc/net/tcp"), reason="only Linux says whose program it is")
def test_an_answer_from_another_user_of_the_computer_is_ignored(stub, account, monkeypatch):
    stub.on("POST /auth/token", {"token": "secret"})
    me = os.getuid()
    monkeypatch.setattr(os, "getuid", lambda: me + 1)
    ends = iter([False, False, False, True])
    with pytest.raises(AccountError, match="cancelled"):
        account.sign_in(browser, lambda: next(ends, True))
    assert not account.signed_in and stub.seen == []


@pytest.mark.skipif(os.name != "posix", reason="links work differently")
def test_a_link_in_the_way_is_not_followed(stub, account, tmp_path):
    other = tmp_path / "other"
    other.write_text("mine")
    os.symlink(other, account.path + ".tmp")
    stub.on("POST /auth/token", {"token": "secret"})
    account.sign_in(browser)
    assert account.signed_in and other.read_text() == "mine"
