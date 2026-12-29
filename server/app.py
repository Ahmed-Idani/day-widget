"""Day's server: optional accounts, sync and groups. Day works without it.

Who sees what:
- synced tasks and entries (items): only their owner;
- a group: nicknames, minutes and finished tasks per day (totals). Never a name of a task.

Settings come from the environment (server/deploy/): DAY_ENV, DAY_DB, DAY_URL,
DAY_SECRET, GOOGLE_CLIENT_ID, GOOGLE_CLIENT_SECRET, DAY_DEV_KEY (testing only).
"""
import base64
import datetime as dt
import hashlib
import hmac
import os
import re
import secrets
import threading
import time
import unicodedata

from fastapi import Depends, FastAPI, Header, HTTPException, Request, Response
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse
from pydantic import BaseModel, ConfigDict, Field

from server import db, google
from server.metrics import Metrics

SESSION_DAYS = 90
LOGIN_SECS, CODE_SECS = 600, 60
MAX_BODY = 1024 * 1024
MAX_DAY_MINUTES = 16 * 60              # nobody works longer: a typing mistake, or cheating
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
    if not 2 <= len(text) <= longest or not re.fullmatch(r"[\w .'\-!&+]+", text):
        raise HTTPException(422, f"Use 2 to {longest} letters, digits or spaces.")
    return text


class Limiter:
    """At most `n` calls a minute per key, in memory (the server is one process)."""

    def __init__(self):
        self.lock, self.hits = threading.Lock(), {}

    def check(self, key, n):
        now = time.monotonic()
        with self.lock:
            if len(self.hits) > 50_000:
                self.hits = {k: v for k, v in self.hits.items() if now - v[0] < 60}
            start, count = self.hits.get(key, (now, 0))
            if now - start >= 60:
                start, count = now, 0
            self.hits[key] = (start, count + 1)
        if count >= n:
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
    since: int = Field(ge=0)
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
            metrics.seen(route, request.method if route != "other" else "any", status,
                         time.perf_counter() - began)

    async def answer(request, call_next):
        length = request.headers.get("content-length", "0")
        if "transfer-encoding" in request.headers or not length.isdigit() \
                or int(length) > MAX_BODY:
            return JSONResponse({"detail": "Too large."}, 413)
        response = await call_next(request)
        response.headers.update({
            "Cache-Control": "no-store", "X-Content-Type-Options": "nosniff",
            "Referrer-Policy": "no-referrer",
            "Content-Security-Policy": "default-src 'none'; frame-ancestors 'none'"})
        return response

    def con():
        c = db.connect(path)
        try:
            yield c
        finally:
            c.close()

    def ip(request: Request):
        return request.client.host if request.client else "?"

    def me(request: Request, authorization: str = Header(""), c=Depends(con)):
        kind, _, token = authorization.partition(" ")
        if kind.lower() != "bearer" or not token:
            raise HTTPException(401, "Sign in first.")
        row = c.execute("SELECT u.*, s.used, s.token FROM sessions s JOIN users u ON u.id = s.user "
                        "WHERE s.token = ?", (sha(token),)).fetchone()
        if row is None or row["used"] < now() - SESSION_DAYS * 86400:
            limiter.check(f"bad {ip(request)}", 30)
            raise HTTPException(401, "Sign in again.")
        limiter.check(f"user {row['id']}", 120)
        if row["used"] < now() - 3600:
            c.execute("UPDATE sessions SET used = ? WHERE token = ?", (now(), row["token"]))
        return row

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
        try:
            if not code:
                raise google.SignInError("cancelled")
            subject = google.subject(exchange(client, client_secret, callback, code), client,
                                     login["nonce"], clock())
        except google.SignInError:
            return HTMLResponse("<p>Signing in did not work. Start again from Day.</p>", 400)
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
        with db.writing(c):                             # used once, right or wrong
            row = c.execute("DELETE FROM codes WHERE code = ? RETURNING *",
                            (sha(body.code),)).fetchone()
        digest = hashlib.sha256(body.verifier.encode()).digest()
        challenge = base64.urlsafe_b64encode(digest).rstrip(b"=").decode()
        if row is None or row["created"] < now() - CODE_SECS \
                or not hmac.compare_digest(challenge, row["challenge"]):
            raise HTTPException(400, "This code is not valid (any more).")
        with db.writing(c):
            return {"token": open_session(c, row["user"])}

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
        c.execute("UPDATE users SET nickname = ? WHERE id = ?", (name, user["id"]))
        return {"nickname": name}

    @app.get("/me/export")
    def export(user=Depends(me), c=Depends(con)):
        """Everything the server knows about you."""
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
        with db.writing(c):
            for t in c.execute("SELECT id FROM teams WHERE owner = ?", (user["id"],)).fetchall():
                leave(c, t["id"], user["id"])
            c.execute("DELETE FROM users WHERE id = ?", (user["id"],))
        return {"ok": True}

    # ── groups ──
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
    def groups(user=Depends(me), c=Depends(con)):
        return [show(t, user) for t in c.execute(
            "SELECT t.* FROM teams t JOIN members m ON m.team = t.id WHERE m.user = ? "
            "ORDER BY m.joined, m.rowid", (user["id"],))]

    @app.post("/groups")
    def create_group(body: TeamIn, user=Depends(me), c=Depends(con)):
        name, tid = clean_name(body.name, 40), secrets.token_hex(8)
        with db.writing(c):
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
        with db.writing(c):
            team = c.execute("SELECT * FROM teams WHERE invite = ?", (invite,)).fetchone()
            if team is None:
                raise HTTPException(404, "No group has this code.")
            here = [r["user"] for r in c.execute("SELECT user FROM members WHERE team = ?",
                                                 (team["id"],))]
            if user["id"] not in here:
                room_for_group(c, user)
                plan = c.execute("SELECT plan FROM users WHERE id = ?", (team["owner"],)).fetchone()
                if len(here) >= PLANS[plan["plan"]]["members"]:
                    raise HTTPException(402, "This group is full.")
                c.execute("INSERT INTO members VALUES (?, ?, ?)", (team["id"], user["id"], now()))
        return show(team, user)

    @app.patch("/groups/{tid}")
    def change_group(tid: str, body: TeamIn, user=Depends(me), c=Depends(con)):
        owned(c, tid, user)
        c.execute("UPDATE teams SET name = ?, goal = ? WHERE id = ?",
                  (clean_name(body.name, 40), body.goal, tid))
        return show(team_of(c, tid, user), user)

    @app.post("/groups/{tid}/invite")
    def renew_invite(tid: str, user=Depends(me), c=Depends(con)):
        """A new code; the old one stops working."""
        owned(c, tid, user)
        c.execute("UPDATE teams SET invite = ? WHERE id = ?", (new_invite(), tid))
        return show(team_of(c, tid, user), user)

    @app.delete("/groups/{tid}/members/{uid}")
    def remove_member(tid: str, uid: str, user=Depends(me), c=Depends(con)):
        """Leave (uid "me"), or, as the owner, remove somebody."""
        uid = user["id"] if uid == "me" else uid
        (team_of if uid == user["id"] else owned)(c, tid, user)
        with db.writing(c):
            leave(c, tid, uid)
        return {"ok": True}

    @app.get("/groups/{tid}/board")
    def board(tid: str, week: str, user=Depends(me), c=Depends(con)):
        """The seven days from `week` on: who did how much, most time first."""
        team = team_of(c, tid, user)
        try:
            first = dt.date.fromisoformat(week)
            last = first + dt.timedelta(days=6)
        except (ValueError, OverflowError):
            raise HTTPException(422, "Which week?") from None
        rows = c.execute(
            "SELECT u.id, u.nickname, coalesce(sum(t.minutes), 0) minutes, "
            "coalesce(sum(t.tasks), 0) tasks FROM members m JOIN users u ON u.id = m.user "
            "LEFT JOIN totals t ON t.user = u.id AND t.day BETWEEN ? AND ? AND t.day >= "
            "date(m.joined, 'unixepoch', '-1 day') WHERE m.team = ? "
            "GROUP BY u.id ORDER BY minutes DESC, tasks DESC, u.nickname",
            (first.isoformat(), last.isoformat(), tid)).fetchall()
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
        with db.writing(c):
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

    @app.delete("/sync")
    def erase(user=Depends(me), c=Depends(con)):
        """Forget the synced copy. Not the same as deleting the items: the user's computers
        keep theirs, see the new number and stop syncing until the user turns it on again."""
        with db.writing(c):
            c.execute("DELETE FROM items WHERE user = ?", (user["id"],))
            c.execute("INSERT INTO erased VALUES (?, 1) ON CONFLICT (user) "
                      "DO UPDATE SET times = times + 1", (user["id"],))
        return {"ok": True}

    @app.post("/sync")
    def sync(body: SyncIn, user=Depends(me), c=Depends(con)):
        """Send what changed here, get what changed elsewhere. The latest change of an item wins.

        Go on with the returned cursor while `more` is true. `now` is this server's clock.
        """
        uid, soon = user["id"], (now() + 300) * 1000
        with db.writing(c):
            copy = copy_of(c, uid)
            if body.copy_ not in (None, copy):
                raise HTTPException(409, "The synced copy was erased.")
            seq = c.execute("SELECT seq FROM users WHERE id = ?", (uid,)).fetchone()["seq"]
            for ch in body.changes:
                changed = min(ch.changed, soon)         # a clock far ahead must not win for ever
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
            if body.changes:
                used = c.execute("SELECT coalesce(sum(length(CAST(coalesce(body, '') AS BLOB)) "
                                 "+ 100), 0) FROM items WHERE user = ?", (uid,)).fetchone()[0]
                if used > PLANS[user["plan"]]["bytes"]:
                    raise HTTPException(402, "Your sync space is full.")    # nothing is kept
            rows = c.execute("SELECT seq, kind, id, changed, body FROM items WHERE user = ? "
                             "AND seq > ? ORDER BY seq LIMIT ?", (uid, body.since, PAGE + 1)).fetchall()
        more, rows = len(rows) > PAGE, rows[:PAGE]
        return {"cursor": rows[-1]["seq"] if rows else max(body.since, 0), "more": more,
                "now": now() * 1000, "copy": copy,
                "changes": [{k: r[k] for k in ("kind", "id", "changed", "body")} for r in rows]}

    @app.exception_handler(404)
    def missing(_request, exc):
        return JSONResponse({"detail": getattr(exc, "detail", "Not Found")}, 404)

    @app.get("/")
    def root():
        return Response("Day server\n", media_type="text/plain")

    return app
