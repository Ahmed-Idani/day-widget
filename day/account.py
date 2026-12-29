"""The optional account: signing in with Google and talking to Day's server.

Standard library only. Every call here waits for the network, so the UI runs
them on a thread. Nothing is sent before the user signs in.

The session lives in account.json next to the tasks, readable only by the user.
"""
import base64
import hashlib
import hmac
import http.server
import json
import os
import secrets
import time
import urllib.error
import urllib.parse
import urllib.request

SERVER = "https://day-api.ahmedbuilds.dev"
TIMEOUT = 10
SIGN_IN_SECS = 300
MAX_ANSWER = 4 * 1024 * 1024
OFFLINE = "Can't reach the server. Your time is safe here."
PAGE = ("<!DOCTYPE html><meta charset=utf-8><title>Day</title><body style='background:#1b1210;"
        "color:#f0c89a;font:18px monospace;text-align:center;padding-top:20vh'>{}")


class AccountError(Exception):
    """str() is made for the user. status: the HTTP status, or 0 without an answer."""

    def __init__(self, text, status=0):
        super().__init__(text)
        self.status = status


class _NoRedirects(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *_a, **_k):      # it would take the session to another server
        return None


def server_url(env=None):
    """DAY_WIDGET_SERVER, for testing, or the real one. Never plain http, except to this computer."""
    url = (os.environ if env is None else env).get("DAY_WIDGET_SERVER") or SERVER
    parts = urllib.parse.urlsplit(url)
    if parts.scheme == "https" or (parts.scheme, parts.hostname) == ("http", "127.0.0.1"):
        return url.rstrip("/")
    raise AccountError("The server's address must start with https.")


def _same_user(client, server):
    """Whether a connection to this computer comes from a program of this user.

    Another user of the computer can read our address in the list of running programs,
    sign in with their own account and send us the answer: your time would go to them.
    Only Linux says who it is; elsewhere the `state` has to do.
    """
    known = False
    for table in ("/proc/net/tcp", "/proc/net/tcp6"):       # some browsers use 6 for both
        try:
            with open(table, encoding="ascii") as f:
                rows = [line.split() for line in f][1:]
            known = True
            for row in rows:
                ports = [int(address.split(":")[1], 16) for address in row[1:3]]
                if ports == [client[1], server[1]]:
                    return int(row[7]) == os.getuid()
        except (OSError, ValueError, IndexError):
            continue
    return not known


class _Listener(http.server.HTTPServer):
    allow_reuse_address = False                 # on Windows it would let others share the port


class Account:
    def __init__(self, path, server=None):
        self.path, self.server, self.token = path, server or server_url(), None
        self._open = urllib.request.build_opener(_NoRedirects).open
        try:
            with open(path, encoding="utf-8") as f:
                raw = json.load(f)
            # a session is only ever sent to the server that gave it
            if raw["server"] == self.server and isinstance(raw["token"], str):
                self.token = raw["token"]
        except (OSError, ValueError, KeyError, TypeError):
            pass

    @property
    def signed_in(self):
        return bool(self.token)

    def _keep(self, token):
        self.token = token
        os.makedirs(os.path.dirname(os.path.abspath(self.path)), mode=0o700, exist_ok=True)
        tmp = self.path + ".tmp"
        try:
            os.remove(tmp)                      # left by a crash, or put there by somebody
        except OSError:
            pass
        with os.fdopen(os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w",
                       encoding="utf-8") as f:
            json.dump({"server": self.server, "token": token}, f)
        os.replace(tmp, self.path)

    def forget(self):
        self.token = None
        try:
            os.remove(self.path)
        except OSError:
            pass

    def call(self, method, path, body=None):
        """One request. Returns the answer or raises AccountError."""
        token, headers = self.token, {"User-Agent": "Day-widget"}
        if token:
            headers["Authorization"] = f"Bearer {token}"
        data = None
        if method != "GET":
            data = b"" if body is None else json.dumps(body).encode()
            headers["Content-Type"] = "application/json"
        request = urllib.request.Request(self.server + path, data, headers, method=method)
        try:
            with self._open(request, timeout=TIMEOUT) as r:
                return json.loads(r.read(MAX_ANSWER))
        except urllib.error.HTTPError as e:
            if e.code == 401 and token and token == self.token:
                self.forget()
            raise AccountError(_detail(e), e.code) from e
        except (OSError, ValueError) as e:
            raise AccountError(OFFLINE) from e

    # ── signing in: the system's browser, a one-time code and PKCE (RFC 8252) ──
    def sign_in(self, open_browser, cancelled=lambda: False):
        """Wait until the user has signed in in the browser. open_browser(url) opens it."""
        verifier, state = secrets.token_urlsafe(48), secrets.token_urlsafe(24)
        digest = hashlib.sha256(verifier.encode()).digest()
        got = {}

        class Handler(http.server.BaseHTTPRequestHandler):
            timeout = 5

            def do_GET(self):
                url = urllib.parse.urlsplit(self.path)
                q = urllib.parse.parse_qs(url.query)
                fine = url.path == "/" and "code" in q and hmac.compare_digest(
                    q.get("state", [""])[0].encode(), state.encode()) \
                    and _same_user(self.client_address, self.server.server_address)
                if fine:
                    got["code"] = q["code"][0]
                body = PAGE.format("You are signed in. Close this tab and go back to Day."
                                   if fine else "Nothing here.").encode()
                self.send_response(200 if fine else 404)
                self.send_header("Content-Type", "text/html")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, *_a):
                pass

        with _Listener(("127.0.0.1", 0), Handler) as listener:
            listener.timeout = 0.5
            open_browser(f"{self.server}/auth/start?" + urllib.parse.urlencode({
                "challenge": base64.urlsafe_b64encode(digest).rstrip(b"=").decode(),
                "state": state, "port": listener.server_address[1]}))
            end = time.monotonic() + SIGN_IN_SECS
            while "code" not in got:
                if cancelled() or time.monotonic() > end:
                    raise AccountError("Signing in was cancelled.")
                listener.handle_request()
        self._keep(self.call("POST", "/auth/token",
                             {"code": got["code"], "verifier": verifier})["token"])

    def sign_out(self):
        try:
            self.call("POST", "/auth/logout")
        except AccountError:
            pass                                # signed out here in any case
        self.forget()

    def delete(self):
        self.call("DELETE", "/me")
        self.forget()

    # ── groups ──
    def exchange(self, totals, week, group=None):
        """Send the days, get the groups: {"me", "groups", "board" of `group` or the first}."""
        self.call("PUT", "/totals", {"totals": totals})
        me, groups = self.call("GET", "/me"), self.call("GET", f"/groups?week={week}")
        ids = [g["id"] for g in groups]
        shown = group if group in ids else ids[0] if ids else None
        board = self.call("GET", f"/groups/{shown}/board?week={week}") if shown else None
        return {"me": me, "groups": groups, "board": board}


def _detail(error):
    """What the server says is wrong, if it is a plain sentence."""
    if error.code >= 500 and error.code != 503:
        return "The server has a problem. Try again later."
    try:
        text = json.loads(error.read(10_000))["detail"]
    except (OSError, ValueError, KeyError, TypeError):
        text = None
    return text[:200] if isinstance(text, str) else "The server did not accept that."
