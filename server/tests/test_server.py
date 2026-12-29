"""Day's server, without a network: accounts, groups, sync, and what must never work."""
import base64
import datetime as dt
import hashlib
import json
import os
import re
import socket
import sqlite3
import sys
import threading
import time
import urllib.parse

import pytest

pytest.importorskip("fastapi")
from fastapi.testclient import TestClient  # noqa: E402

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))
from server import db  # noqa: E402
from server.app import create_app  # noqa: E402

NOW = dt.datetime(2026, 12, 30, 12, tzinfo=dt.timezone.utc).timestamp()      # a Wednesday
MONDAY = "2026-12-28"
VERIFIER = "v" * 50
CHALLENGE = base64.urlsafe_b64encode(hashlib.sha256(VERIFIER.encode()).digest()).rstrip(b"=").decode()


def id_token(**claims):
    body = base64.urlsafe_b64encode(json.dumps(claims).encode()).rstrip(b"=").decode()
    return f"x.{body}.x"


class World:
    def __init__(self, tmp_path, stage="testing", **env):
        self.time, self.claims, self.nonce = NOW, {}, None
        self.path = tmp_path / f"{stage}.db"
        self.app = create_app({
            "DAY_ENV": stage, "DAY_DB": str(self.path), "DAY_URL": "https://day.test",
            "DAY_SECRET": "s" * 40, "DAY_DEV_KEY": "dev", "GOOGLE_CLIENT_ID": "client",
            "GOOGLE_CLIENT_SECRET": "hush", **env}, clock=lambda: self.time, exchange=self.exchange)
        self.http = self.browser()

    def browser(self):
        return TestClient(self.app, base_url="https://day.test", follow_redirects=False)

    def exchange(self, client, secret, redirect, code):
        assert (client, secret, redirect) == ("client", "hush", "https://day.test/auth/callback")
        return id_token(**{"iss": "https://accounts.google.com", "aud": "client", "sub": code,
                           "exp": self.time + 60, "nonce": self.nonce, **self.claims})

    def user(self, name):
        r = self.http.post(f"/dev/login/{name}", headers={"X-Dev-Key": "dev"})
        assert r.status_code == 200, r.text
        client = self.browser()
        client.headers["Authorization"] = f"Bearer {r.json()['token']}"
        client.patch("/me", json={"nickname": name})
        self.app.state.limiter.hits.clear()
        return client

    def start(self, browser, **kw):
        r = browser.get("/auth/start", params={"challenge": CHALLENGE, "state": "a" * 20,
                                               "port": 4321, **kw})
        if r.status_code == 302:
            q = urllib.parse.parse_qs(urllib.parse.urlsplit(r.headers["location"]).query)
            self.nonce = q["nonce"][0]
            return q
        return r


@pytest.fixture
def world(tmp_path):
    return World(tmp_path)


def finish(world, browser, q, sub="google-id-1"):
    return browser.get("/auth/callback", params={"state": q["state"][0], "code": sub})


def together(*jobs):
    """Everything at the same moment. The status codes."""
    out, gate = [None] * len(jobs), threading.Barrier(len(jobs))

    def go(i):
        gate.wait()
        out[i] = jobs[i]().status_code
    threads = [threading.Thread(target=go, args=(i,)) for i in range(len(jobs))]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    return out


# ── signing in with Google ──

def sign_in(world, sub="google-id-1"):
    browser = world.browser()
    r = finish(world, browser, world.start(browser), sub)
    assert r.status_code == 302, r.text
    back = urllib.parse.urlsplit(r.headers["location"])
    q = urllib.parse.parse_qs(back.query)
    assert (back.scheme, back.netloc, q["state"]) == ("http", "127.0.0.1:4321", ["a" * 20])
    return q["code"][0]


def test_sign_in_from_start_to_session(world):
    code = sign_in(world)
    r = world.http.post("/auth/token", json={"code": code, "verifier": VERIFIER})
    me = world.http.get("/me", headers={"Authorization": f"Bearer {r.json()['token']}"}).json()
    assert re.fullmatch(r"Nomad \d{4}", me["nickname"]) and me["plan"] == "free"
    again = world.http.post("/auth/token", json={"code": sign_in(world), "verifier": VERIFIER})
    assert world.http.get("/me", headers={"Authorization": f"Bearer {again.json()['token']}"}
                          ).json()["id"] == me["id"]


def test_only_the_openid_scope_is_asked_for(world):
    q = world.start(world.browser())
    assert q["scope"] == ["openid"] and "hush" not in str(q)


def test_nothing_on_disk_identifies_the_person_or_lets_anyone_in(world):
    code = sign_in(world, "google-id-secret")
    token = world.http.post("/auth/token", json={"code": code, "verifier": VERIFIER}).json()["token"]
    raw = b"".join(p.read_bytes() for p in world.path.parent.iterdir())
    for secret in ("google-id-secret", code, token):
        assert secret.encode() not in raw
    old = os.umask(0)                   # whatever the default is, also for what SQLite adds
    try:
        con = db.connect(world.path)
        with db.writing(con):
            con.execute("UPDATE users SET seq = seq")
        files = [f for f in world.path.parent.iterdir() if f.name.startswith(world.path.name)]
        assert len(files) == 3 and all(f.stat().st_mode & 0o077 == 0 for f in files)
        con.close()
    finally:
        os.umask(old)


def test_a_code_works_once_only_with_its_verifier_and_not_for_long(world):
    code = sign_in(world)
    assert world.http.post("/auth/token", json={"code": code, "verifier": "w" * 50}).status_code == 400
    assert world.http.post("/auth/token", json={"code": code, "verifier": VERIFIER}).status_code == 400
    code = sign_in(world)
    world.time += 61
    assert world.http.post("/auth/token", json={"code": code, "verifier": VERIFIER}).status_code == 400


def test_a_code_works_for_one_of_many_at_once(world):
    code = sign_in(world)
    codes = together(*[lambda: world.browser().post("/auth/token", json={"code": code, "verifier": VERIFIER})
                       for _ in range(8)])
    assert sorted(codes) == [200] + [400] * 7


def test_a_sign_in_can_only_be_finished_in_the_browser_that_started_it(world):
    q = world.start(world.browser())
    assert finish(world, world.browser(), q).status_code == 400


def test_a_sign_in_expires_and_cannot_be_replayed(world):
    browser = world.browser()
    q = world.start(browser)
    assert finish(world, browser, q).status_code == 302
    assert finish(world, browser, q).status_code == 400
    q = world.start(browser)
    world.time += 601
    assert finish(world, browser, q).status_code == 400


@pytest.mark.parametrize("claims", [{"aud": "other"}, {"iss": "https://evil.test"}, {"exp": 1},
                                    {"nonce": "old"}, {"sub": ""}, {"sub": 5}])
def test_id_tokens_meant_for_others_are_refused(world, claims):
    world.claims = claims
    browser = world.browser()
    assert finish(world, browser, world.start(browser)).status_code == 400


@pytest.mark.parametrize("kw", [{"port": 80}, {"port": 99999}, {"challenge": "x"},
                                {"state": "x&next=//evil.test/12345"}, {"port": "1@evil.test"}])
def test_the_app_cannot_be_sent_anywhere_else(world, kw):
    assert world.start(world.browser(), **kw).status_code == 422


def test_without_google_keys_signing_in_says_so(tmp_path):
    w = World(tmp_path, GOOGLE_CLIENT_ID="")
    assert w.start(w.browser()).status_code == 503
    assert w.http.get("/health").json()["google"] is False


@pytest.mark.parametrize("stage", ["staging", "production"])
def test_the_dev_login_exists_only_in_testing(tmp_path, stage):
    w = World(tmp_path, stage)
    assert w.http.post("/dev/login/x", headers={"X-Dev-Key": "dev"}).status_code == 404


def test_the_dev_login_needs_its_key(world):
    assert world.http.post("/dev/login/x").status_code == 404
    assert world.http.post("/dev/login/x", headers={"X-Dev-Key": "nope"}).status_code == 404


def test_a_weak_secret_stops_the_server(tmp_path):
    with pytest.raises(RuntimeError):
        World(tmp_path, DAY_SECRET="short")


# ── sessions and accounts ──

PRIVATE = [("GET", "/me"), ("PATCH", "/me"), ("DELETE", "/me"), ("GET", "/me/export"),
           ("GET", "/groups"), ("POST", "/groups"), ("POST", "/groups/join"),
           ("PATCH", "/groups/x"), ("POST", "/groups/x/invite"), ("DELETE", "/groups/x/members/me"),
           ("GET", "/groups/x/board"), ("PUT", "/totals"), ("POST", "/sync"), ("DELETE", "/sync"),
           ("POST", "/auth/logout")]


@pytest.mark.parametrize("header", [None, "Bearer nope", "Bearer ", "Basic abc"])
@pytest.mark.parametrize("method, path", PRIVATE)
def test_everything_private_needs_a_session(world, method, path, header):
    r = world.http.request(method, path, headers={"Authorization": header} if header else {})
    assert r.status_code == 401


def test_every_route_is_public_on_purpose_or_in_the_list_above(world):
    public = {"/health", "/", "/privacy", "/auth/start", "/auth/callback", "/auth/token", "/dev/login/{name}"}
    private = {re.sub(r"/x\b", "/{tid}", p).replace("members/me", "members/{uid}") for _m, p in PRIVATE}
    assert {r.path for r in world.app.routes} == public | private


def test_sessions_end(world):
    a = world.user("ann")
    world.time += 89 * 86400
    assert a.get("/me").status_code == 200                # used: it goes on
    world.time += 91 * 86400
    assert a.get("/me").status_code == 401
    a, b = world.user("ann"), world.user("ann")
    a.post("/auth/logout")
    assert a.get("/me").status_code == 401 and b.get("/me").status_code == 200
    a = world.user("ann")
    a.post("/auth/logout?everywhere=true")
    assert b.get("/me").status_code == 401


def test_too_many_requests_are_slowed_down(world):
    a = world.user("ann")
    codes = {a.post("/groups/join", json={"invite": "AAAAAAAAAA"}).status_code for _ in range(12)}
    assert codes == {404, 429}


@pytest.mark.parametrize("name", ["x", " ", "a" * 25, "\u3164\u3164", "ann\uffa0", "<script>", "a\u202eb", "a\nb\x00"])
def test_nicknames_are_plain(world, name):
    assert world.user("ann").patch("/me", json={"nickname": name}).status_code == 422


def test_export_and_delete_leave_nothing(world):
    a, b = world.user("ann"), world.user("bob")
    g = a.post("/groups", json={"name": "Study"}).json()
    b.post("/groups/join", json={"invite": g["invite"]})
    a.put("/totals", json={"totals": [{"day": MONDAY, "minutes": 60, "tasks": 2}]})
    a.post("/sync", json={"since": 0, "changes": [item("t1", 1, "my secret plan")]})
    out = a.get("/me/export").json()
    assert out["totals"][0]["minutes"] == 60 and out["items"][0]["body"] == "my secret plan"
    assert a.delete("/me").json() == {"ok": True} and a.get("/me").status_code == 401
    board = b.get(f"/groups/{g['id']}/board", params={"week": MONDAY}).json()
    assert [m["nickname"] for m in board["members"]] == ["bob"] and board["owner"] is True


# ── groups ──

def test_a_week_in_a_group(world):
    a, b = world.user("ann"), world.user("bob")
    g = a.post("/groups", json={"name": "Study", "goal": 600}).json()
    code = f"{g['invite'][:5]}-{g['invite'][5:]}".lower()            # as people type it
    assert b.post("/groups/join", json={"invite": code}).json()["id"] == g["id"]
    b.post("/groups/join", json={"invite": code})                    # twice is fine
    a.put("/totals", json={"totals": [{"day": "2026-12-29", "minutes": 50, "tasks": 1}]})
    b.put("/totals", json={"totals": [{"day": "2026-12-29", "minutes": 90, "tasks": 3},
                                      {"day": "2026-12-30", "minutes": 9, "tasks": 0}]})
    b.put("/totals", json={"totals": [{"day": "2026-12-30", "minutes": 10, "tasks": 0}]})
    board = a.get(f"/groups/{g['id']}/board", params={"week": MONDAY}).json()
    assert [(m["nickname"], m["minutes"], m["tasks"], m["you"]) for m in board["members"]] == \
        [("bob", 100, 3, False), ("ann", 50, 1, True)]
    assert board["minutes"] == 150 and board["goal"] == 600


def test_a_group_does_not_exist_for_others(world):
    a, eve = world.user("ann"), world.user("eve")
    tid = a.post("/groups", json={"name": "Study"}).json()["id"]
    me = a.get("/me").json()["id"]
    for r in (eve.get(f"/groups/{tid}/board", params={"week": MONDAY}),
              eve.patch(f"/groups/{tid}", json={"name": "Mine"}),
              eve.post(f"/groups/{tid}/invite"), eve.delete(f"/groups/{tid}/members/me"),
              eve.delete(f"/groups/{tid}/members/{me}")):
        assert r.status_code == 404
    assert eve.get("/groups").json() == []


def test_only_the_owner_manages_a_group(world):
    a, b, c = world.user("ann"), world.user("bob"), world.user("cat")
    g = a.post("/groups", json={"name": "Study"}).json()
    for u in (b, c):
        u.post("/groups/join", json={"invite": g["invite"]})
    cat = c.get("/me").json()["id"]
    assert b.patch(f"/groups/{g['id']}", json={"name": "Mine"}).status_code == 403
    assert b.post(f"/groups/{g['id']}/invite").status_code == 403
    assert b.delete(f"/groups/{g['id']}/members/{cat}").status_code == 403
    assert a.delete(f"/groups/{g['id']}/members/{cat}").status_code == 200
    assert c.get("/groups").json() == []
    new = a.post(f"/groups/{g['id']}/invite").json()["invite"]
    assert c.post("/groups/join", json={"invite": g["invite"]}).status_code == 404
    assert c.post("/groups/join", json={"invite": new}).status_code == 200


def test_when_the_owner_leaves_the_oldest_member_takes_over(world):
    a, b = world.user("ann"), world.user("bob")
    g = a.post("/groups", json={"name": "Study"}).json()
    b.post("/groups/join", json={"invite": g["invite"]})
    a.delete(f"/groups/{g['id']}/members/me")
    assert b.get("/groups").json()[0]["owner"] is True
    b.delete(f"/groups/{g['id']}/members/me")
    assert world.user("cat").post("/groups/join", json={"invite": g["invite"]}).status_code == 404


def test_the_free_plan_has_limits(world):
    a = world.user("ann")
    got = [a.post("/groups", json={"name": f"Group {i}"}).status_code for i in range(4)]
    assert got == [200, 200, 200, 402]
    full = world.user("bob").post("/groups", json={"name": "Full"}).json()
    users = [world.user(f"user {i}") for i in range(20)]
    codes = [u.post("/groups/join", json={"invite": full["invite"]}).status_code for u in users]
    assert codes == [200] * 19 + [402]


def test_time_from_before_joining_stays_private(world):
    a, b = world.user("ann"), world.user("bob")
    b.put("/totals", json={"totals": [{"day": MONDAY, "minutes": 300, "tasks": 1}]})
    g = a.post("/groups", json={"name": "Study"}).json()
    b.post("/groups/join", json={"invite": g["invite"]})
    board = a.get(f"/groups/{g['id']}/board", params={"week": MONDAY}).json()
    assert board["minutes"] == 0


@pytest.mark.parametrize("total", [
    {"day": "2026-12-01", "minutes": 5, "tasks": 1}, {"day": "2027-01-05", "minutes": 5, "tasks": 1},
    {"day": MONDAY, "minutes": 1441, "tasks": 1}, {"day": MONDAY, "minutes": -1, "tasks": 1},
    {"day": MONDAY, "minutes": "5", "tasks": 1}, {"day": "2026-13-40", "minutes": 5, "tasks": 1},
    {"day": MONDAY, "minutes": 5, "tasks": 1, "user": "bob"}])
def test_impossible_totals_are_refused(world, total):
    assert world.user("ann").put("/totals", json={"totals": [total]}).status_code == 422


def test_a_day_counts_at_most_sixteen_hours(world):
    a = world.user("ann")
    tid = a.post("/groups", json={"name": "Study"}).json()["id"]
    a.put("/totals", json={"totals": [{"day": "2026-12-30", "minutes": 1440, "tasks": 0}]})
    assert a.get(f"/groups/{tid}/board", params={"week": MONDAY}).json()["minutes"] == 960


def test_who_is_removed_cannot_come_back_with_the_old_code(world):
    a, b = world.user("ann"), world.user("bob")
    g = a.post("/groups", json={"name": "Study"}).json()
    b.post("/groups/join", json={"invite": g["invite"]})
    a.delete(f"/groups/{g['id']}/members/{b.get('/me').json()['id']}")
    assert b.post("/groups/join", json={"invite": g["invite"]}).status_code == 404
    new = a.get("/groups").json()[0]["invite"]
    b.post("/groups/join", json={"invite": new})
    b.delete(f"/groups/{g['id']}/members/me")                         # leaving changes nothing
    assert a.get("/groups").json()[0]["invite"] == new


def test_nobody_in_a_group_can_pass_for_somebody_else(world):
    a, b = world.user("Bob"), world.user("eve")
    g = a.post("/groups", json={"name": "Study"}).json()
    assert b.patch("/me", json={"nickname": "bob"}).status_code == 200    # not in a group together
    assert b.post("/groups/join", json={"invite": g["invite"]}).status_code == 409
    b.patch("/me", json={"nickname": "eve"})
    assert b.post("/groups/join", json={"invite": g["invite"]}).status_code == 200
    for twin in ("Bob", "b0b", "B\u043eb", "\u0412ob", "B.o.b", "B\u00f6b"):
        assert b.patch("/me", json={"nickname": twin}).status_code == 409, twin
    assert a.patch("/me", json={"nickname": "BOB"}).status_code == 200    # one's own name is fine
    assert b.patch("/me", json={"nickname": "Bobby"}).status_code == 200


@pytest.mark.parametrize("a, b", [("Nomad 1234", "Nomad 1243"), ("Ali", "Alia"), ("\u6797", "\u68ee"),
                                  ("--", "++"), ("Omar", "Amar")])
def test_different_names_stay_different(a, b):
    from server.app import looks
    assert looks(a) != looks(b)


def test_a_lot_at_once_breaks_no_limit(world):
    a = world.user("ann")
    g = a.post("/groups", json={"name": "Study"}).json()
    users = [world.user(f"user {i}") for i in range(24)]
    codes = together(*[lambda u=u: u.post("/groups/join", json={"invite": g["invite"]}) for u in users])
    assert sorted(codes) == [200] * 19 + [402] * 5
    assert sorted(together(*[lambda i=i: a.post("/groups", json={"name": f"Group {i}"})
                             for i in range(6)])) == [200] * 2 + [402] * 4


def test_what_a_deleted_account_was_still_sending_is_refused(world):
    for i in range(12):
        world.app.state.limiter.hits.clear()
        u = world.user(f"user {i}")
        codes = together(lambda: u.delete("/me"),
                         lambda: u.post("/sync", json={"since": 0, "changes": [item("t", 1, "x")]}),
                         lambda: u.put("/totals", json={"totals": [{"day": MONDAY, "minutes": 1, "tasks": 1}]}),
                         lambda: u.post("/groups", json={"name": "Study"}))
        assert set(codes) <= {200, 401}, codes
    con = sqlite3.connect(world.path)
    for table in ("users", "items", "totals", "teams", "members", "sessions"):
        assert con.execute(f"SELECT count(*) FROM {table}").fetchone()[0] == 0, table


# ── sync ──

def test_an_impossible_cursor_is_refused(world):
    assert world.user("ann").post("/sync", json={"since": 10 ** 30, "changes": []}).status_code == 422


def test_a_page_stays_small_enough_for_the_app_to_read(world):
    a = world.user("ann")
    for start in range(0, 400, 80):
        push(a, *[item(f"t{i}", 1000, "\u00e9" * 4000) for i in range(start, start + 80)], since=10 ** 9)
    seen, cursor, more = [], 0, True
    while more:
        r = a.post("/sync", json={"since": cursor, "changes": []})
        assert len(r.content) < 1_300_000
        seen += [c["id"] for c in r.json()["changes"]]
        cursor, more = r.json()["cursor"], r.json()["more"]
    assert len(seen) == len(set(seen)) == 400


def test_asking_for_news_does_not_wait_for_writers(world):
    a = world.user("ann")
    con = sqlite3.connect(world.path, isolation_level=None)
    con.execute("BEGIN IMMEDIATE")
    began = time.monotonic()
    assert push(a)["changes"] == [] and time.monotonic() - began < 2
    con.execute("ROLLBACK")


def item(iid, changed, body, kind="task"):
    return {"kind": kind, "id": iid, "changed": changed, "body": body}


def push(user, *changes, since=0):
    r = user.post("/sync", json={"since": since, "changes": list(changes)})
    assert r.status_code == 200, r.text
    return r.json()


def test_two_computers_meet(world):
    home, uni = world.user("ann"), world.user("ann")
    first = push(home, item("t1", 1000, "a"), item("t2", 1000, "b"))
    got = push(uni, item("t1", 2000, "a2"), item("t3", 1500, None))
    assert {c["id"]: c["body"] for c in got["changes"]} == {"t1": "a2", "t2": "b", "t3": None}
    news = push(home, since=first["cursor"])
    assert [c["id"] for c in news["changes"]] == ["t1", "t3"]
    assert push(home, since=news["cursor"])["changes"] == []


def test_the_latest_change_wins_whoever_sends_first(world):
    a = world.user("ann")
    push(a, item("t1", 2000, "new"))
    assert push(a, item("t1", 1000, "old"))["changes"][0]["body"] == "new"


def test_a_clock_far_ahead_does_not_win_for_ever(world):
    a = world.user("ann")
    push(a, item("t1", 9 * 10 ** 15, "from the future"))
    world.time += 3600
    assert push(a, item("t1", int(world.time * 1000), "now"))["changes"][0]["body"] == "now"


def test_nobody_sees_anybody_elses_items(world):
    a, eve = world.user("ann"), world.user("eve")
    push(a, item("t1", 1000, "secret"))
    assert push(eve)["changes"] == []
    push(eve, item("t1", 5000, "mine"))
    assert push(a)["changes"][0]["body"] == "secret"


def test_long_histories_come_in_pages(world):
    a = world.user("ann")
    for start in range(0, 1200, 400):
        push(a, *[item(f"t{i}", 1000, "x") for i in range(start, start + 400)], since=10 ** 9)
    seen, cursor, more = [], 0, True
    while more:
        r = push(a, since=cursor)
        seen += [c["id"] for c in r["changes"]]
        cursor, more = r["cursor"], r["more"]
    assert len(seen) == len(set(seen)) == 1200


def test_a_full_plan_keeps_what_was_there(world, monkeypatch):
    from server import app
    monkeypatch.setitem(app.PLANS, "free", {**app.PLANS["free"], "bytes": 3000})
    a = world.user("ann")
    push(a, item("t1", 1000, "x" * 1000))
    r = a.post("/sync", json={"since": 0, "changes": [item("t2", 1000, "y" * 3000)]})
    assert r.status_code == 402 and [c["id"] for c in push(a)["changes"]] == ["t1"]


def test_erasing_the_copy_is_not_deleting_the_items(world):
    home, uni, eve = world.user("ann"), world.user("ann"), world.user("eve")
    push(home, item("t1", 1000, "a"))
    push(eve, item("t1", 1000, "hers"))
    cursor = push(uni)["cursor"]
    assert home.delete("/sync").status_code == 200
    r = push(uni, since=cursor)
    assert r["changes"] == [] and r["copy"] == 1            # no "deleted" for the other computer
    assert home.get("/me/export").json()["items"] == []
    late = {"since": cursor, "changes": [item("t2", 1000, "late")]}
    assert uni.post("/sync", json={**late, "copy": 0}).status_code == 409
    assert push(home)["changes"] == []                       # nothing of the late change is kept
    assert uni.post("/sync", json={**late, "copy": 1}).json()["changes"][0]["id"] == "t2"
    assert push(eve)["changes"][0]["body"] == "hers" and push(eve)["copy"] == 0


def test_an_answer_tells_the_servers_time(world):
    assert push(world.user("ann"))["now"] == int(NOW * 1000)


@pytest.mark.parametrize("bad", [item("../x", 1, "a"), item("t", 1, "a", "user"), item("t", -1, "a"),
                                 item("t", 1, "a" * 4001), item("t", 1, 5), {"id": "t"}])
def test_odd_changes_are_refused(world, bad):
    r = world.user("ann").post("/sync", json={"since": 0, "changes": [bad]})
    assert r.status_code == 422


def test_huge_and_unmeasured_bodies_are_refused(world):
    a = world.user("ann")
    assert a.post("/sync", content=b"x" * (1024 * 1024 + 1)).status_code == 413
    assert a.post("/sync", content=iter([b"x"])).status_code == 413


def test_strangers_cannot_send_much(world):
    big = b"x" * (17 * 1024)
    for path in ("/auth/token", "/nothing"):
        assert world.http.post(path, content=big).status_code == 413
    assert world.http.post("/sync", content=big).status_code == 401
    assert world.user("ann").put("/totals", content=big).status_code == 413


def test_a_body_that_never_ends_is_dropped(world, monkeypatch):
    import uvicorn
    from server import app
    monkeypatch.setattr(app, "BODY_SECS", 0.3)
    run = uvicorn.Server(uvicorn.Config(world.app, host="127.0.0.1", port=0, log_level="error"))
    thread = threading.Thread(target=run.run, daemon=True)
    thread.start()
    while not run.started:
        time.sleep(0.01)
    with socket.create_connection(run.servers[0].sockets[0].getsockname(), 5) as s:
        s.sendall(b"POST /auth/token HTTP/1.1\r\nHost: x\r\nContent-Length: 100\r\n\r\n{")
        assert s.recv(100).startswith(b"HTTP/1.1 408")
    run.should_exit = True
    thread.join(5)


def test_exports_are_few(world):
    a = world.user("ann")
    assert [a.get("/me/export").status_code for _ in range(6)] == [200] * 5 + [429]


def test_when_google_hangs_everybody_else_goes_on(world, monkeypatch):
    wait = threading.Event()
    real = world.exchange
    app = create_app({"DAY_ENV": "production", "DAY_DB": str(world.path), "DAY_URL": "https://day.test",
                      "DAY_SECRET": "s" * 40, "GOOGLE_CLIENT_ID": "client", "GOOGLE_CLIENT_SECRET": "hush"},
                     clock=lambda: world.time, exchange=lambda *a: wait.wait(20) and real(*a))
    world.app = app
    monkeypatch.setattr(app.state.limiter, "full", lambda *_a: False)
    signing = []
    for _ in range(50):
        browser = world.browser()
        signing.append((browser, world.start(browser)))
    threads = [threading.Thread(target=finish, args=(world, *x)) for x in signing]
    for t in threads:
        t.start()
    began = time.monotonic()
    assert world.browser().get("/health").status_code == 200 and time.monotonic() - began < 5
    wait.set()
    for t in threads:
        t.join()


def test_a_limit_is_for_a_network_not_an_address(world):
    from server.app import network
    assert network("2001:db8:1:2::1") == network("2001:db8:1:2:ffff::9") != network("2001:db8:1:3::1")
    assert network("203.0.113.9") == "203.0.113.9" == network("::ffff:203.0.113.9") != network("203.0.113.8")


def test_the_limiter_does_not_go_through_all_it_knows_every_time():
    from server.app import Limiter
    limiter = Limiter()
    limiter.hits = {f"k{i}": (time.monotonic(), 1) for i in range(60_000)}
    limiter.full("a", 1)
    swept = limiter.swept
    limiter.full("b", 1)
    assert limiter.swept == swept > 0
    limiter.hits, limiter.swept = {k: (-100.0, 1) for k in limiter.hits}, -100.0
    limiter.full("c", 1)
    assert list(limiter.hits) == ["c"]


def test_a_visitor_cannot_pick_his_own_address():
    """With the settings of the Dockerfile, and a proxy that adds to the header."""
    from uvicorn.middleware.proxy_headers import ProxyHeadersMiddleware
    text = open(os.path.join(os.path.dirname(__file__), "..", "Dockerfile"), encoding="utf-8").read()
    trusted = re.search(r'"--forwarded-allow-ips", "([^"]+)"', text)[1]

    def seen(client, header):
        got = {}

        async def app(scope, _r, _s):
            got.update(scope)
        coroutine = ProxyHeadersMiddleware(app, trusted)(
            {"type": "http", "client": (client, 1), "headers": [(b"x-forwarded-for", header)]}, None, None)
        with pytest.raises(StopIteration):
            coroutine.send(None)
        return got["client"][0]
    assert seen("172.18.0.2", b"203.0.113.9") == "203.0.113.9"
    assert seen("172.18.0.2", b"9.9.9.9, 203.0.113.9") == "203.0.113.9"
    assert seen("203.0.113.9", b"9.9.9.9") == "203.0.113.9"


def test_answers_are_never_cached_or_framed(world):
    h = world.http.get("/health").headers
    assert h["cache-control"] == "no-store" and "frame-ancestors 'none'" in h["content-security-policy"]


def test_the_api_describes_itself_to_nobody(world):
    assert [world.http.get(p).status_code for p in ("/docs", "/redoc", "/openapi.json")] == [404] * 3


def test_backups_are_whole_private_and_few(world):
    from server.backup import backup
    push(world.user("ann"), item("t1", 1000, "keep me"))
    for i in range(16):
        last = backup(str(world.path), now=dt.datetime(2026, 12, 1 + i))
    kept = sorted(last.parent.iterdir())
    assert len(kept) == 14 and last == kept[-1] and last.stat().st_mode & 0o077 == 0
    assert sqlite3.connect(last).execute("SELECT body FROM items").fetchone()[0] == "keep me"


def test_half_a_backup_is_no_backup(world, monkeypatch):
    from server import backup
    first = backup.backup(str(world.path), now=dt.datetime(2026, 12, 1))

    def full(_part, _target):
        raise OSError("no space left")
    monkeypatch.setattr(backup.os, "replace", full)
    with pytest.raises(OSError):
        backup.backup(str(world.path), now=dt.datetime(2026, 12, 2))
    assert list(first.parent.iterdir()) == [first]


def test_a_day_of_releases_does_not_push_out_the_nights_before(world):
    from server.backup import backup
    night = backup(str(world.path), now=dt.datetime(2026, 12, 1, 3))
    for i in range(20):
        backup(str(world.path), now=dt.datetime(2026, 12, 2, 10, i))
    assert night.exists() and len(list(night.parent.iterdir())) == 15


def test_deleted_means_gone_from_the_files_too(world):
    reader = sqlite3.connect(world.path)                 # keeps the write-ahead log alive
    reader.execute("SELECT count(*) FROM users").fetchall()
    a = world.user("ann")
    push(a, item("t1", 1000, "my secret plan"))
    a.delete("/me")
    assert b"my secret plan" not in b"".join(
        p.read_bytes() for p in world.path.parent.iterdir() if p.is_file())
    reader.close()


def test_made_up_methods_do_not_fill_the_numbers(world):
    for i in range(5):
        world.http.request(f"MADE-UP-{i}", "/health")
    text = world.app.state.metrics.text()
    assert "MADE-UP" not in text and 'route="/health",method="other",status="405"} 5' in text


def test_the_numbers_for_the_dashboard(world):
    a, b = world.user("ann"), world.user("bob")
    g = a.post("/groups", json={"name": "Secret Study"}).json()
    b.post("/groups/join", json={"invite": g["invite"]})
    a.put("/totals", json={"totals": [{"day": MONDAY, "minutes": 60, "tasks": 2}]})
    a.get(f"/groups/{g['id']}/board", params={"week": MONDAY})
    a.get("/wp-admin/setup.php")
    text = world.app.state.metrics.text()
    lines = text.splitlines()
    for line in ("day_users 2", "day_groups_shared 1", "day_minutes_7d 60",
                 'day_requests_total{route="/groups/{tid}/board",method="GET",status="200"} 1',
                 'day_requests_total{route="other",method="any",status="404"} 1'):
        assert line in lines, line
    for private in ("ann", "Secret", g["id"], g["invite"], "wp-admin", a.get("/me").json()["id"]):
        assert private not in text


def test_the_numbers_have_a_port_of_their_own(world):
    import urllib.request
    assert world.http.get("/metrics").status_code == 404          # not on the public one
    server = world.app.state.metrics.serve(0)
    url = f"http://127.0.0.1:{server.server_address[1]}"
    assert b"day_users 0" in urllib.request.urlopen(f"{url}/metrics").read()
    server.shutdown()


def test_the_pages_people_read(world):
    home, privacy = world.http.get("/"), world.http.get("/privacy")
    assert 'href="/privacy"' in home.text and "Delete account" in privacy.text
    assert "script" not in privacy.headers["content-security-policy"]


def test_all_groups_with_my_place_in_each(world):
    a, b = world.user("ann"), world.user("bob")
    g = a.post("/groups", json={"name": "Study"}).json()
    b.post("/groups/join", json={"invite": g["invite"]})
    a.post("/groups", json={"name": "Alone"})
    day = dt.datetime.fromtimestamp(world.time, dt.timezone.utc).date()
    week = (day - dt.timedelta(days=day.weekday())).isoformat()
    b.put("/totals", json={"totals": [{"day": day.isoformat(), "minutes": 50, "tasks": 0}]})

    def seen(who):
        return [(x["name"], x["people"], x["minutes"], x["place"])
                for x in who.get(f"/groups?week={week}").json()]
    assert seen(a) == [("Study", 2, 50, 0), ("Alone", 1, 0, 0)] and seen(b) == [("Study", 2, 50, 1)]
    a.put("/totals", json={"totals": [{"day": day.isoformat(), "minutes": 20, "tasks": 0}]})
    assert seen(a)[0] == ("Study", 2, 70, 2)
    assert "people" not in a.get("/groups").json()[0]                       # as before, without a week
    assert a.get("/groups?week=soon").status_code == 422
