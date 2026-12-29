"""Day's server: optional accounts, sync and groups. Day works without it.

Who sees what:
- synced tasks and entries (items): only their owner;
- a group: nicknames, minutes and finished tasks per day (totals). Never a name of a task.

Settings come from the environment (server/deploy/): DAY_ENV, DAY_DB, DAY_URL,
DAY_SECRET, GOOGLE_CLIENT_ID, GOOGLE_CLIENT_SECRET, DAY_DEV_KEY (testing only).
"""
import asyncio
import base64
import collections
import contextlib
import datetime as dt
import hashlib
import hmac
import ipaddress
import json
import os
import re
import secrets
import threading
import time
import unicodedata

from fastapi import Depends, FastAPI, Header, HTTPException, Request, Response
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse
from pydantic import BaseModel, ConfigDict, Field
from starlette.requests import ClientDisconnect

from server import db, google, pages
from server.metrics import Metrics

SESSION_DAYS = 90
LOGIN_SECS, CODE_SECS = 600, 60
MAX_BODY = 1024 * 1024                 # only for /sync, only with a session
SMALL_BODY = 16 * 1024                 # plenty for everything else
BODY_SECS = 20                         # a body that takes longer is dropped
PAGE_BYTES = 1024 * 1024               # the app reads answers of up to 4 MB
GOOGLE_AT_ONCE = 8                     # sign-ins waiting for Google, of 40 threads
MAX_DAY_MINUTES = 16 * 60              # nobody works longer: a typing mistake, or cheating
METHODS = ("GET", "HEAD", "POST", "PUT", "PATCH", "DELETE", "OPTIONS")
KINDS = ("task", "entry", "estimate")
PAGE = 500
PLANS = {
    "free": {"groups": 3, "members": 20, "bytes": 5 * 1024 * 1024},
    "plus": {"groups": 20, "members": 200, "bytes": 100 * 1024 * 1024},
}
INVITE_LETTERS = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"        # no 0/O, 1/I/L


def sha(text):
    return hashlib.sha256(text.encode()).hexdigest()


def clean_name(text, longest=24):
    """A nickname or group name: visible letters only, or 422."""
    text = " ".join(unicodedata.normalize("NFKC", text).split())
    if not 2 <= len(text) <= longest or not re.fullmatch(r"[\w .'\-!&+]+", text) \
            or re.search("[\u115f\u1160\u3164\uffa0]", text):       # "letters" that draw nothing
        raise HTTPException(422, f"Use 2 to {longest} letters, digits or spaces.")
    return text


# Letters that look like another one: Cyrillic, Greek, then the ones people mix up in Latin.
ALIKE = str.maketrans("авезкмнорстухѕј" "αβεκνορτυχ" "iіι1ı0", "abe3kmhopctyxsj" "abeknoptyx" "lllllo")


def looks(name):
    """The same text for names that look the same: "Bob", "b0b", and "Bоb" with a Russian о."""
    plain = unicodedata.normalize("NFKD", name.casefold()).translate(ALIKE)
    return "".join(ch for ch in plain if ch.isalnum()) or name


def network(host):
    """Whom a limit is for. Anybody can have 2^64 IPv6 addresses, but only a few networks."""
    try:
        addr = ipaddress.ip_address(host)
    except ValueError:
        return host[:64]
    if addr.version == 4 or addr.ipv4_mapped:
        return str(getattr(addr, "ipv4_mapped", None) or addr)
    return str(ipaddress.ip_network((addr, 64), strict=False))


class Limiter:
    """At most `n` calls a minute per key, in memory (the server is one process)."""

    def __init__(self):
        self.lock, self.hits, self.swept = threading.Lock(), {}, 0.0

    def full(self, key, n):
        now = time.monotonic()
        with self.lock:
            # not on every call: going through them all is what an attacker would like
            if len(self.hits) > 50_000 and now - self.swept > 20:
                self.hits, self.swept = {k: v for k, v in self.hits.items() if now - v[0] < 60}, now
            start, count = self.hits.get(key, (now, 0))
            if now - start >= 60:
                start, count = now, 0
            self.hits[key] = (start, count + 1)
        return count >= n

    def check(self, key, n):
        if self.full(key, n):
            raise HTTPException(429, "Too many requests. Wait a minute.", {"Retry-After": "60"})


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class TokenIn(Strict):
    code: str = Field(max_length=100)
    verifier: str = Field(min_length=43, max_length=128)


class MeIn(Strict):
    nickname: str = Field(max_length=100)


class TeamIn(Strict):
    name: str = Field(max_length=100)
    goal: int = Field(0, ge=0, le=100_000)


class JoinIn(Strict):
    invite: str = Field(max_length=40)


class Total(Strict):
    day: str = Field(pattern=r"^\d{4}-\d\d-\d\d$")
    minutes: int = Field(ge=0, le=1440)
    tasks: int = Field(ge=0, le=500)


class TotalsIn(Strict):
    totals: list[Total] = Field(max_length=10)


class Change(Strict):
    kind: str = Field(pattern=f"^({'|'.join(KINDS)})$")
    id: str = Field(pattern=r"^[A-Za-z0-9_-]{1,64}$")
    changed: int = Field(ge=0)                              # milliseconds
    body: str | None = Field(None, max_length=4000)          # None: deleted


class SyncIn(Strict):
    since: int = Field(ge=0, lt=2 ** 63)                     # what SQLite can hold
    changes: list[Change] = Field(max_length=PAGE)
    copy_: int | None = Field(None, ge=0, alias="copy")      # which copy they are meant for


def create_app(env=None, clock=time.time, exchange=google.exchange):
    env = os.environ if env is None else env
    stage = env["DAY_ENV"]
    if stage not in ("testing", "staging", "production"):
        raise RuntimeError(f"unknown DAY_ENV {stage!r}")
    secret, path, url = env["DAY_SECRET"], env["DAY_DB"], env["DAY_URL"].rstrip("/")
    if len(secret) < 32:
        raise RuntimeError("DAY_SECRET is too short")
    client, client_secret = env.get("GOOGLE_CLIENT_ID", ""), env.get("GOOGLE_CLIENT_SECRET", "")
    dev_key = env.get("DAY_DEV_KEY", "") if stage == "testing" else ""
    callback = f"{url}/auth/callback"
    db.prepare(path)
    app = FastAPI(title="Day", docs_url=None, redoc_url=None, openapi_url=None)
    limiter = app.state.limiter = Limiter()
    metrics = app.state.metrics = Metrics(path, clock)
    big = collections.Counter()                         # user -> large bodies on their way in
    asking, exporting = threading.BoundedSemaphore(GOOGLE_AT_ONCE), threading.BoundedSemaphore(2)
    if env.get("DAY_METRICS_PORT"):
        metrics.serve(int(env["DAY_METRICS_PORT"]))

    def now():
        return int(clock())

    # ── around every request ──
    @app.middleware("http")
    async def guard(request: Request, call_next):
        began, status = time.perf_counter(), 500
        try:
            response = await answer(request, call_next)
            status = response.status_code
            return response
        finally:
            route = getattr(request.scope.get("route"), "path", "other")
            # the sender can make up methods, and each one would stay in memory for ever
            method = request.method if request.method in METHODS else "other"
            metrics.seen(route, method if route != "other" else "any", status,
                         time.perf_counter() - began)

    async def answer(request, call_next):
        if limiter.full(f"all {ip(request)}", 1200):
            return JSONResponse({"detail": "Too many requests. Wait a minute."}, 429, {"Retry-After": "60"})
        length = request.headers.get("content-length", "0")
        if "transfer-encoding" in request.headers or not length.isdigit() \
                or int(length) > (MAX_BODY if request.url.path == "/sync" else SMALL_BODY):
            return JSONResponse({"detail": "Too large."}, 413)
        # Bodies wait in memory until they are complete. Strangers get little of it, and
        # one person can't take it all.
        who = None
        if int(length) > SMALL_BODY:
            who = await run_in_threadpool(who_is, request)
            if who is None:
                return JSONResponse({"detail": "Sign in first."}, 401)
            if big[who] >= 2 or sum(big.values()) >= 40:
                return JSONResponse({"detail": "The server is busy. Try again."}, 503, {"Retry-After": "5"})
            big[who] += 1
        try:
            async with asyncio.timeout(BODY_SECS):
                await request.body()
        except TimeoutError:
            return JSONResponse({"detail": "That took too long."}, 408, {"Connection": "close"})
        except ClientDisconnect:
            return Response(status_code=400)
        finally:
            if who is not None:
                big[who] -= 1
                if not big[who]:
                    del big[who]
        response = await call_next(request)
        response.headers.update({
            "Cache-Control": "no-store", "X-Content-Type-Options": "nosniff",
            "Referrer-Policy": "no-referrer",
            "Content-Security-Policy": pages.POLICY if request.url.path in ("/", "/privacy")
            else "default-src 'none'; frame-ancestors 'none'"})
        return response

    @app.exception_handler(db.Busy)
    def busy(_request, _exc):
        return JSONResponse({"detail": "The server is busy. Try again."}, 503, {"Retry-After": "5"})

    def con():
        c = db.connect(path)
        try:
            yield c
        finally:
            c.close()

    def ip(request: Request):
        return network(request.client.host) if request.client else "?"

    def bearer(authorization):
        kind, _, token = authorization.partition(" ")
        return sha(token) if kind.lower() == "bearer" and token else None

    def who_is(request):
        """The id of who sends this, or None. Before the body is read."""
        with contextlib.closing(db.connect(path)) as c:
            row = c.execute("SELECT user FROM sessions WHERE token = ? AND used >= ?", (
                bearer(request.headers.get("authorization", "")), now() - SESSION_DAYS * 86400)).fetchone()
        return row and row["user"]

    def me(request: Request, authorization: str = Header(""), c=Depends(con)):
        token = bearer(authorization)
        if token is None:
            raise HTTPException(401, "Sign in first.")
        row = c.execute("SELECT u.*, s.used, s.token FROM sessions s JOIN users u ON u.id = s.user "
                        "WHERE s.token = ?", (token,)).fetchone()
        if row is None or row["used"] < now() - SESSION_DAYS * 86400:
            limiter.check(f"bad {ip(request)}", 30)
            raise HTTPException(401, "Sign in again.")
        limiter.check(f"user {row['id']}", 120)
        if row["used"] < now() - 3600:
            with db.writing(c):
                c.execute("UPDATE sessions SET used = ? WHERE token = ?", (now(), row["token"]))
        return row

    @contextlib.contextmanager
    def acting(c, user):
        """Write something as `user`, unless the session ended since the request came in:
        the account may be deleted, or signed out everywhere, at this very moment."""
        with db.writing(c):
            if c.execute("SELECT 1 FROM sessions WHERE token = ?", (user["token"],)).fetchone() is None:
                raise HTTPException(401, "Sign in again.")
            yield

    def open_session(c, user):
        token = secrets.token_urlsafe(32)
        c.execute("INSERT INTO sessions VALUES (?, ?, ?)", (sha(token), user, now()))
        # ten computers are plenty: the one unused for longest is signed out
        c.execute("DELETE FROM sessions WHERE user = ? AND token NOT IN (SELECT token FROM sessions "
                  "WHERE user = ? ORDER BY used DESC, rowid DESC LIMIT 10)", (user, user))
        return token

    def user_for(c, subject):
        key = hmac.new(secret.encode(), subject.encode(), hashlib.sha256).hexdigest()
        row = c.execute("SELECT id FROM users WHERE google = ?", (key,)).fetchone()
        if row:
            return row["id"]
        uid = secrets.token_hex(12)
        c.execute("INSERT INTO users (id, google, nickname, created) VALUES (?, ?, ?, ?)",
                  (uid, key, f"Nomad {secrets.randbelow(9000) + 1000}", now()))
        return uid

    # ── signing in ──
    # The app makes a random verifier, opens the browser on /auth/start with its
    # SHA-256 (the challenge) and listens on 127.0.0.1. It gets a one-time code
    # there and trades code + verifier for a session. Someone who sees the code
    # can do nothing without the verifier (PKCE, RFC 7636 and RFC 8252).

    @app.get("/health")
    def health(c=Depends(con)):
        c.execute("SELECT 1 FROM users LIMIT 1").fetchall()
        return {"ok": True, "env": stage, "version": env.get("DAY_VERSION", "dev"),
                "google": bool(client and client_secret)}

    @app.get("/auth/start")
    def auth_start(request: Request, challenge: str, state: str, port: int, c=Depends(con)):
        limiter.check(f"auth {ip(request)}", 20)
        if not (client and client_secret):
            raise HTTPException(503, "Signing in is not set up on this server yet.")
        if not re.fullmatch(r"[A-Za-z0-9_-]{43}", challenge) or not 1024 <= port <= 65535 \
                or not re.fullmatch(r"[A-Za-z0-9_-]{16,128}", state):
            raise HTTPException(422, "Start signing in from Day.")
        ours, nonce = secrets.token_urlsafe(32), secrets.token_urlsafe(24)
        with db.writing(c):
            c.execute("DELETE FROM logins WHERE created < ?", (now() - LOGIN_SECS,))
            c.execute("INSERT INTO logins VALUES (?, ?, ?, ?, ?, ?)",
                      (sha(ours), challenge, state, port, nonce, now()))
        response = RedirectResponse(google.authorize_url(client, callback, ours, nonce), 302)
        # Ties the sign-in to this browser: nobody can finish one started elsewhere.
        response.set_cookie("__Host-day", ours, max_age=LOGIN_SECS, secure=True, httponly=True,
                            samesite="lax", path="/")
        return response

    @app.get("/auth/callback")
    def auth_callback(request: Request, state: str = "", code: str = "", c=Depends(con)):
        limiter.check(f"auth {ip(request)}", 20)
        cookie = request.cookies.get("__Host-day", "")
        with db.writing(c):
            login = c.execute("DELETE FROM logins WHERE state = ? RETURNING *",
                              (sha(state),)).fetchone()
        if login is None or login["created"] < now() - LOGIN_SECS \
                or not hmac.compare_digest(cookie.encode(), state.encode()):
            return HTMLResponse("<p>This sign-in has expired. Start again from Day.</p>", 400)
        if not asking.acquire(blocking=False):          # Google is slow: keep threads for the others
            return HTMLResponse("<p>Too many people are signing in. Try again from Day.</p>", 503)
        try:
            if not code:
                raise google.SignInError("cancelled")
            subject = google.subject(exchange(client, client_secret, callback, code), client,
                                     login["nonce"], clock())
        except google.SignInError:
            return HTMLResponse("<p>Signing in did not work. Start again from Day.</p>", 400)
        finally:
            asking.release()
        once = secrets.token_urlsafe(32)
        with db.writing(c):
            c.execute("DELETE FROM codes WHERE created < ?", (now() - CODE_SECS,))
            c.execute("INSERT INTO codes VALUES (?, ?, ?, ?)",
                      (sha(once), user_for(c, subject), login["challenge"], now()))
        response = RedirectResponse(
            f"http://127.0.0.1:{login['port']}/?code={once}&state={login['app_state']}", 302)
        response.delete_cookie("__Host-day", path="/", secure=True, httponly=True)
        return response

    @app.post("/auth/token")
    def auth_token(request: Request, body: TokenIn, c=Depends(con)):
        limiter.check(f"auth {ip(request)}", 20)
        digest = hashlib.sha256(body.verifier.encode()).digest()
        challenge = base64.urlsafe_b64encode(digest).rstrip(b"=").decode()
        token = None
        with db.writing(c):                             # used once, right or wrong
            row = c.execute("DELETE FROM codes WHERE code = ? RETURNING *",
                            (sha(body.code),)).fetchone()
            if row and row["created"] >= now() - CODE_SECS \
                    and hmac.compare_digest(challenge, row["challenge"]):
                token = open_session(c, row["user"])
        if token is None:
            raise HTTPException(400, "This code is not valid (any more).")
        return {"token": token}

    if dev_key:                                         # only ever in the testing environment
        @app.post("/dev/login/{name}")
        def dev_login(request: Request, name: str, x_dev_key: str = Header(""), c=Depends(con)):
            limiter.check(f"auth {ip(request)}", 60)
            if not hmac.compare_digest(x_dev_key.encode(), dev_key.encode()):
                raise HTTPException(404)
            with db.writing(c):
                return {"token": open_session(c, user_for(c, f"dev:{name[:40]}"))}

    @app.post("/auth/logout")
    def logout(everywhere: bool = False, user=Depends(me), c=Depends(con)):
        with db.writing(c):
            if everywhere:
                c.execute("DELETE FROM sessions WHERE user = ?", (user["id"],))
            else:
                c.execute("DELETE FROM sessions WHERE token = ?", (user["token"],))
        return {"ok": True}

    # ── the account ──
    @app.get("/me")
    def get_me(user=Depends(me)):
        return {"id": user["id"], "nickname": user["nickname"], "plan": user["plan"],
                "limits": PLANS[user["plan"]]}

    @app.patch("/me")
    def rename(body: MeIn, user=Depends(me), c=Depends(con)):
        name = clean_name(body.nickname)
        with acting(c, user):
            no_twin(name, c.execute(
                "SELECT DISTINCT u.id, u.nickname FROM members mine JOIN members m ON m.team = mine.team "
                "JOIN users u ON u.id = m.user WHERE mine.user = ?", (user["id"],)), user)
            c.execute("UPDATE users SET nickname = ? WHERE id = ?", (name, user["id"]))
        return {"nickname": name}

    @app.get("/me/export")
    def export(user=Depends(me), c=Depends(con)):
        """Everything the server knows about you."""
        limiter.check(f"export {user['id']}", 5)
        if not exporting.acquire(blocking=False):       # each can take many times 5 MB of memory
            raise HTTPException(503, "The server is busy. Try again.", {"Retry-After": "5"})
        try:
            return Response(json.dumps(everything(user, c), ensure_ascii=False), media_type="application/json")
        finally:
            exporting.release()

    def everything(user, c):
        def all_of(sql):
            return [dict(r) for r in c.execute(sql, (user["id"],))]
        return {"nickname": user["nickname"], "plan": user["plan"], "created": user["created"],
                "groups": all_of("SELECT t.name, m.joined FROM members m JOIN teams t "
                                 "ON t.id = m.team WHERE m.user = ?"),
                "totals": all_of("SELECT day, minutes, tasks FROM totals WHERE user = ?"),
                "items": all_of("SELECT kind, id, changed, body FROM items WHERE user = ?")}

    @app.delete("/me")
    def delete_me(user=Depends(me), c=Depends(con)):
        """The account and all it has. A group you own goes to its oldest other member."""
        with acting(c, user):
            for t in c.execute("SELECT id FROM teams WHERE owner = ?", (user["id"],)).fetchall():
                leave(c, t["id"], user["id"])
            c.execute("DELETE FROM users WHERE id = ?", (user["id"],))
        db.forget_old_pages(c)
        return {"ok": True}

    # ── groups ──
    def no_twin(name, people, user):
        """In a group, nobody can pass for somebody else."""
        if any(looks(p["nickname"]) == looks(name) for p in people if p["id"] != user["id"]):
            raise HTTPException(409, "Somebody in the group has a nickname like this. Pick another one.")

    def new_invite():
        return "".join(secrets.choice(INVITE_LETTERS) for _ in range(10))

    def team_of(c, tid, user):
        """A group the user is in. To everybody else it does not exist."""
        row = c.execute("SELECT t.* FROM teams t JOIN members m ON m.team = t.id "
                        "WHERE t.id = ? AND m.user = ?", (tid, user["id"])).fetchone()
        if row is None:
            raise HTTPException(404, "There is no such group.")
        return row

    def owned(c, tid, user):
        team = team_of(c, tid, user)
        if team["owner"] != user["id"]:
            raise HTTPException(403, "Only the owner of the group can do that.")
        return team

    def leave(c, tid, uid):
        c.execute("DELETE FROM members WHERE team = ? AND user = ?", (tid, uid))
        heir = c.execute("SELECT user FROM members WHERE team = ? ORDER BY joined, rowid LIMIT 1",
                         (tid,)).fetchone()
        if heir is None:
            c.execute("DELETE FROM teams WHERE id = ?", (tid,))
        else:
            c.execute("UPDATE teams SET owner = ? WHERE id = ? AND owner = ?",
                      (heir["user"], tid, uid))

    def room_for_group(c, user):
        n = c.execute("SELECT count(*) FROM members WHERE user = ?", (user["id"],)).fetchone()[0]
        if n >= PLANS[user["plan"]]["groups"]:
            raise HTTPException(402, f"You are in {n} groups, the most your plan allows.")

    def show(team, user):
        return {"id": team["id"], "name": team["name"], "goal": team["goal"],
                "invite": team["invite"], "owner": team["owner"] == user["id"]}

    @app.get("/groups")
    def groups(week: str = "", user=Depends(me), c=Depends(con)):
        """All groups of the user; with a week also how each is doing, and the user's place."""
        out = [show(t, user) for t in c.execute(
            "SELECT t.* FROM teams t JOIN members m ON m.team = t.id WHERE m.user = ? "
            "ORDER BY m.joined, m.rowid", (user["id"],)).fetchall()]
        for g in out if week else ():
            rows = ranking(c, g["id"], week)[1]
            mine = next((r["minutes"] for r in rows if r["id"] == user["id"]), 0)
            g.update(people=len(rows), minutes=sum(r["minutes"] for r in rows),
                     place=1 + sum(r["minutes"] > mine for r in rows) if mine else 0)
        return out

    def ranking(c, tid, week):
        """(first day, rows): the members and what they did in the seven days from `week` on."""
        try:
            first = dt.date.fromisoformat(week)
            last = first + dt.timedelta(days=6)
        except (ValueError, OverflowError):
            raise HTTPException(422, "Which week?") from None
        return first, c.execute(
            "SELECT u.id, u.nickname, coalesce(sum(t.minutes), 0) minutes, "
            "coalesce(sum(t.tasks), 0) tasks FROM members m JOIN users u ON u.id = m.user "
            "LEFT JOIN totals t ON t.user = u.id AND t.day BETWEEN ? AND ? AND t.day >= "
            "date(m.joined, 'unixepoch', '-1 day') WHERE m.team = ? "
            "GROUP BY u.id ORDER BY minutes DESC, tasks DESC, u.nickname",
            (first.isoformat(), last.isoformat(), tid)).fetchall()

    @app.post("/groups")
    def create_group(body: TeamIn, user=Depends(me), c=Depends(con)):
        name, tid = clean_name(body.name, 40), secrets.token_hex(8)
        with acting(c, user):
            room_for_group(c, user)
            c.execute("INSERT INTO teams VALUES (?, ?, ?, ?, ?, ?)",
                      (tid, name, new_invite(), user["id"], body.goal, now()))
            c.execute("INSERT INTO members VALUES (?, ?, ?)", (tid, user["id"], now()))
        return show(team_of(c, tid, user), user)

    @app.post("/groups/join")
    def join(request: Request, body: JoinIn, user=Depends(me), c=Depends(con)):
        limiter.check(f"join {user['id']}", 10)         # guessing codes is hopeless, and slow
        limiter.check(f"join {ip(request)}", 30)
        invite = re.sub(r"[\s-]", "", body.invite).upper()
        with acting(c, user):
            team = c.execute("SELECT * FROM teams WHERE invite = ?", (invite,)).fetchone()
            if team is None:
                raise HTTPException(404, "No group has this code.")
            here = c.execute("SELECT u.id, u.nickname FROM members m JOIN users u ON u.id = m.user "
                             "WHERE m.team = ?", (team["id"],)).fetchall()
            if user["id"] not in [p["id"] for p in here]:
                room_for_group(c, user)
                plan = c.execute("SELECT plan FROM users WHERE id = ?", (team["owner"],)).fetchone()
                if len(here) >= PLANS[plan["plan"]]["members"]:
                    raise HTTPException(402, "This group is full.")
                no_twin(user["nickname"], here, user)
                c.execute("INSERT INTO members VALUES (?, ?, ?)", (team["id"], user["id"], now()))
        return show(team, user)

    @app.patch("/groups/{tid}")
    def change_group(tid: str, body: TeamIn, user=Depends(me), c=Depends(con)):
        name = clean_name(body.name, 40)
        with acting(c, user):
            owned(c, tid, user)
            c.execute("UPDATE teams SET name = ?, goal = ? WHERE id = ?", (name, body.goal, tid))
        return show(team_of(c, tid, user), user)

    @app.post("/groups/{tid}/invite")
    def renew_invite(tid: str, user=Depends(me), c=Depends(con)):
        """A new code; the old one stops working."""
        with acting(c, user):
            owned(c, tid, user)
            c.execute("UPDATE teams SET invite = ? WHERE id = ?", (new_invite(), tid))
        return show(team_of(c, tid, user), user)

    @app.delete("/groups/{tid}/members/{uid}")
    def remove_member(tid: str, uid: str, user=Depends(me), c=Depends(con)):
        """Leave (uid "me"), or, as the owner, remove somebody. Who is removed knows the
        invite code, so the group gets a new one."""
        uid = user["id"] if uid == "me" else uid
        with acting(c, user):
            (team_of if uid == user["id"] else owned)(c, tid, user)
            leave(c, tid, uid)
            if uid != user["id"]:
                c.execute("UPDATE teams SET invite = ? WHERE id = ?", (new_invite(), tid))
        return {"ok": True}

    @app.get("/groups/{tid}/board")
    def board(tid: str, week: str, user=Depends(me), c=Depends(con)):
        """The seven days from `week` on: who did how much, most time first."""
        team = team_of(c, tid, user)
        first, rows = ranking(c, tid, week)
        return {**show(team, user), "week": first.isoformat(),
                "minutes": sum(r["minutes"] for r in rows),
                "members": [{"id": r["id"], "nickname": r["nickname"], "minutes": r["minutes"],
                             "tasks": r["tasks"], "you": r["id"] == user["id"]} for r in rows]}

    @app.put("/totals")
    def put_totals(body: TotalsIn, user=Depends(me), c=Depends(con)):
        """Minutes and finished tasks per day. Only the last days can still change."""
        today = dt.datetime.fromtimestamp(now(), dt.timezone.utc).date()
        for t in body.totals:
            try:
                ago = (today - dt.date.fromisoformat(t.day)).days
            except ValueError:
                raise HTTPException(422, "Not a day.") from None
            if not -1 <= ago <= 8:
                raise HTTPException(422, "Only the last week can change.")
        with acting(c, user):
            c.executemany("INSERT INTO totals VALUES (?, ?, ?, ?) ON CONFLICT (user, day) "
                          "DO UPDATE SET minutes = excluded.minutes, tasks = excluded.tasks",
                          [(user["id"], t.day, min(t.minutes, MAX_DAY_MINUTES), t.tasks)
                           for t in body.totals])
        return {"ok": True}

    # ── sync ──
    def copy_of(c, uid):
        """The number of the user's synced copy: one more each time it is erased."""
        row = c.execute("SELECT times FROM erased WHERE user = ?", (uid,)).fetchone()
        return row["times"] if row else 0

    def same_copy(c, uid, meant):
        copy = copy_of(c, uid)
        if meant not in (None, copy):
            raise HTTPException(409, "The synced copy was erased.")
        return copy

    @app.delete("/sync")
    def erase(user=Depends(me), c=Depends(con)):
        """Forget the synced copy. Not the same as deleting the items: the user's computers
        keep theirs, see the new number and stop syncing until the user turns it on again."""
        with acting(c, user):
            c.execute("DELETE FROM items WHERE user = ?", (user["id"],))
            c.execute("INSERT INTO erased VALUES (?, 1) ON CONFLICT (user) "
                      "DO UPDATE SET times = times + 1", (user["id"],))
        db.forget_old_pages(c)
        return {"ok": True}

    @app.post("/sync")
    def sync(body: SyncIn, user=Depends(me), c=Depends(con)):
        """Send what changed here, get what changed elsewhere. The latest change of an item wins.

        Go on with the returned cursor while `more` is true. `now` is this server's clock.
        """
        uid = user["id"]
        copy = same_copy(c, uid, body.copy_)
        if body.changes:                                # only asking needs no turn to write
            with acting(c, user):
                copy = same_copy(c, uid, body.copy_)    # it may have been erased just now
                store(c, user, body.changes)
        rows, size, more = [], 0, False
        for r in c.execute("SELECT seq, kind, id, changed, body FROM items WHERE user = ? "
                           "AND seq > ? ORDER BY seq LIMIT ?", (uid, body.since, PAGE + 1)):
            size += len((r["body"] or "").encode()) + 100
            if len(rows) == PAGE or (rows and size > PAGE_BYTES):
                more = True
                break
            rows.append(r)
        return {"cursor": rows[-1]["seq"] if rows else body.since, "more": more,
                "now": now() * 1000, "copy": copy,
                "changes": [{k: r[k] for k in ("kind", "id", "changed", "body")} for r in rows]}

    def store(c, user, changes):
        uid, soon = user["id"], (now() + 300) * 1000
        seq = c.execute("SELECT seq FROM users WHERE id = ?", (uid,)).fetchone()["seq"]
        for ch in changes:
            changed = min(ch.changed, soon)             # a clock far ahead must not win for ever
            old = c.execute("SELECT changed FROM items WHERE user = ? AND kind = ? AND id = ?",
                            (uid, ch.kind, ch.id)).fetchone()
            if old and old["changed"] >= changed:
                continue
            seq += 1
            c.execute("INSERT INTO items VALUES (?, ?, ?, ?, ?, ?) ON CONFLICT "
                      "(user, kind, id) DO UPDATE SET seq = excluded.seq, "
                      "changed = excluded.changed, body = excluded.body",
                      (uid, ch.kind, ch.id, seq, changed, ch.body))
        c.execute("UPDATE users SET seq = ? WHERE id = ?", (seq, uid))
        used = c.execute("SELECT coalesce(sum(length(CAST(coalesce(body, '') AS BLOB)) "
                         "+ 100), 0) FROM items WHERE user = ?", (uid,)).fetchone()[0]
        if used > PLANS[user["plan"]]["bytes"]:
            raise HTTPException(402, "Your sync space is full.")            # nothing is kept

    @app.exception_handler(404)
    def missing(_request, exc):
        return JSONResponse({"detail": getattr(exc, "detail", "Not Found")}, 404)

    @app.get("/")
    def home():
        return HTMLResponse(pages.HOME)

    @app.get("/privacy")
    def privacy():
        return HTMLResponse(pages.PRIVACY)

    return app
