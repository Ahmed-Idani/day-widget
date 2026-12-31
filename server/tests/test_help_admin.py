"""The help desk of the control panel, run with the rights of its own database role."""
import json
import re

import pytest

pytest.importorskip("fastapi")
import psycopg  # noqa: E402
from fastapi import FastAPI  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from server import db, help_admin, help_data  # noqa: E402
from server.tests import panel as pretend  # noqa: E402
from server.tests.test_help import NASTY, account, person, post, press as press_public, reply, write  # noqa: E402
from server.tests.test_server import World  # noqa: E402

OWNER = {"X-Pretend": "owner"}
PANEL = {"Origin": pretend.URL}


@pytest.fixture
def world():
    w = World()
    yield w
    w.close()


@pytest.fixture
def desk(world):
    panel = pretend.create_panel(world.where, clock=lambda: world.time, public="https://day.test")
    client = TestClient(panel, base_url=pretend.URL, follow_redirects=False, headers=OWNER)
    client.app = panel
    yield client
    panel.state.pool.close()


def press(desk, path, headers=PANEL, csrf=None, **fields):
    if csrf is None:
        csrf = help_admin.token_for("p" * 40, "panel:owner")
    return desk.post(path, data={"csrf": csrf, **fields}, headers=headers)


def call(desk, method, path, body=None, headers=PANEL):
    return desk.request(method, f"/help/api{path}", json=body, headers=headers)


def log(desk):
    return [(r["what"], r["post"], r["reply"]) for r in desk.get("/help/api/log").json()]


# ── who may come in ──

def every_address(desk):
    for r in desk.routes:
        yield from ((m, re.sub(r"\{\w+\}", "1", r.path)) for m in r.methods)


@pytest.mark.parametrize("who", [None, lambda _r: None, lambda _r: "", lambda _r: 0, lambda _r: True],
                         ids=["no function", "nobody", "empty", "zero", "not a name"])
def test_without_a_name_every_address_refuses(world, who):
    n = post(person(world, "Ann"))
    panel = FastAPI()
    router = help_admin.router(who, None, url=pretend.URL, secret="p" * 40)
    panel.include_router(router)
    client, tried = TestClient(panel, base_url=pretend.URL, follow_redirects=False), 0
    for method, path in every_address(router):
        r = client.request(method, path, headers={
            **PANEL, **OWNER, "X-Forwarded-Email": "a@b.test", "X-Forwarded-User": "owner", "X-Auth-Request-Email": "a@b.test"})
        assert r.status_code == 403, (method, path)
        assert r.headers["content-type"].startswith("application/json" if "/api/" in path else "text/html")
        tried += 1
    assert tried == 23 and world.http.get(f"/help/{n}").status_code == 200


def test_the_public_server_has_none_of_it(world):
    ann = person(world, "Ann")
    n = post(ann)
    for method, path in (("GET", "/help/api/posts"), ("GET", "/help/api/counts"), ("GET", f"/help/posts/{n}"),
                         ("DELETE", f"/help/api/posts/{n}"), ("POST", f"/help/{n}/state"), ("GET", "/help/log"),
                         ("GET", "/help/blocked"), ("GET", "/admin/help/posts")):
        assert ann.request(method, path, headers={"Origin": "https://day.test"}).status_code in (404, 405)
    page = ann.get(f"/help/{n}").text
    assert "Block" not in page and "Set to" not in page


def test_loading_the_server_does_not_load_the_desk():
    import subprocess
    import sys
    code = ("import sys, server.app; assert 'server.help_admin' not in sys.modules\n"
            "for m in [m for m in sys.modules if m.startswith('server')]: del sys.modules[m]\n"
            "import server.help_admin; assert 'server.app' not in sys.modules")
    assert subprocess.run([sys.executable, "-c", code]).returncode == 0


def test_a_short_secret_is_refused():
    with pytest.raises(RuntimeError):
        help_admin.router(lambda _r: "owner", None, url=pretend.URL, secret="short")


def test_changes_only_come_from_the_panel_itself(world, desk):
    n = post(person(world, "Ann"))
    for method, path in every_address(desk.app.state.desk):
        if method == "GET":
            continue
        for headers in ({}, {"Origin": "https://day.test"}, {"Origin": "null"}):
            r = desk.request(method, path, headers=headers, json={"state": "done"} if method == "PATCH" else
                             {"text": "x"} if path.endswith("answers") else None)
            assert r.status_code == 403, (method, path)
        if "/api/" not in path:
            for csrf in ("0" * 64, "", help_admin.token_for("p" * 40, "panel:other")):
                assert press(desk, path, csrf=csrf, state="done", body="x", on="1").status_code == 403, path
    assert log(desk) == [] and world.http.get(f"/help/{n}").status_code == 200


# ── the work ──

def test_reading_filtering_and_counting(world, desk, monkeypatch):
    monkeypatch.setattr(help_data, "PAGE", 2)
    monkeypatch.setattr(help_data.posts, "__defaults__", (1, 2))
    ann, bob = person(world, "Ann"), person(world, "Bob")
    ids = [post(ann, title=f"Number {i}", kind=help_data.KINDS[i % 3]) for i in range(5)]
    reply(bob, ids[0], "Good")
    r = reply(bob, ids[0], "Bad")
    press_public(ann, f"/help/replies/{r}/report", reason="Rude")
    press_public(bob, f"/help/{ids[1]}/metoo", on="1")

    def seen(**query):
        out = desk.get("/help/api/posts", params=query).json()
        return [p["id"] for p in out["posts"]], out["more"]
    assert seen() == (ids[:2:-1], True) and seen(page=3) == ([ids[0]], False)
    assert seen(kind="idea") == ([ids[4], ids[1]], False) and seen(state="done") == ([], False)
    assert seen(reported=True) == ([ids[0]], False) and seen(words="number 3") == ([ids[3]], False)
    assert desk.get("/help/api/posts?kind=x").status_code == 422
    one = desk.get(f"/help/api/posts/{ids[0]}").json()
    assert one["name"] == "Ann" and one["account"] == account(world, "Ann") and one["reports"] == 1
    assert [a["text"] for a in one["answers"]] == ["Good", "Bad"] and one["answers"][1]["reports"] == 1
    assert one["reported"] == [{"reply": r, "reason": "Rude", "created": int(world.time)}]
    assert desk.get(f"/help/api/posts/{ids[1]}").json()["me_too"] == 1
    assert desk.get("/help/api/counts").json() == {
        "posts": 5, "open": 5, "answered": 0, "done": 0, "question": 2, "idea": 2, "bug": 1, "replies": 2,
        "reported": 1, "blocked": 0}
    page = desk.get(f"/help/posts/{ids[0]}").text
    assert "Rude" in page and 'href="https://day.test/help/' in page
    page = desk.get("/help?show=reported").text
    assert "Number 0" in page and "Number 1" not in page and ">Reported 1</a>" in page


@pytest.mark.parametrize("way", ["json", "page"])
def test_answer_change_and_delete(world, desk, way):
    ann = person(world, "Ann")
    n, other = post(ann), post(ann, title="Another")
    r = reply(ann, n, "Rude words")
    if way == "json":
        made = call(desk, "POST", f"/posts/{n}/answers", {"text": "Press Super+D", "state": "answered"}).json()["id"]
        assert call(desk, "PATCH", f"/posts/{other}", {"state": "done"}).json() == {"ok": True}
        assert call(desk, "DELETE", f"/replies/{r}").json() == {"ok": True}
    else:
        assert press(desk, f"/help/posts/{n}/answer", body="Press Super+D", state="answered").status_code == 303
        made = r + 1
        assert press(desk, f"/help/posts/{other}/state", state="done").status_code == 303
        assert press(desk, f"/help/replies/{r}/delete").headers["location"] == f"/help/posts/{n}?said=deleted"
    page = ann.get(f"/help/{n}").text
    assert "Press Super+D" in page and '<bdi>Ahmed</bdi> <span class="tag by">creator of Parasang</span>' in page and ">Answered<" in page and "Rude words" not in page
    assert ">Done<" in ann.get(f"/help/{other}").text
    with db.connect(world.where) as con:
        row = con.execute("SELECT * FROM help_replies WHERE id = %s", (made,)).fetchone()
    assert row["maker"] is True and row["user_id"] is None
    for path in (f"/help/replies/{made}/edit", f"/help/replies/{made}/delete"):
        assert write(ann, path, body="Mine now").status_code == 403         # nobody owns it
    if way == "json":
        assert call(desk, "DELETE", f"/posts/{n}").status_code == 200 and call(desk, "DELETE", f"/posts/{n}").status_code == 404
    else:
        assert press(desk, f"/help/posts/{n}/delete").headers["location"] == "/help?said=deleted"
    assert ann.get(f"/help/{n}").status_code == 404
    assert log(desk) == [("deleted post", n, None), ("deleted reply", n, r), ("set to done", other, None),
                         ("set to answered", n, None), ("answered", n, made)]
    raw = desk.get("/help/api/log").text + desk.get("/help/log").text
    assert "Rude" not in raw and "Where did" not in raw and "owner" in raw


@pytest.mark.parametrize("way", ["json", "page"])
def test_block_unblock_and_clear_reports(world, desk, way):
    ann, eve = person(world, "Ann"), person(world, "Eve")
    n, uid = post(eve), account(world, "Eve")
    press_public(ann, f"/help/{n}/report")
    for on in (True, False):
        if way == "json":
            assert call(desk, "PUT" if on else "DELETE", f"/blocked/{uid}").status_code == 200
        else:
            assert press(desk, f"/help/blocked/{uid}", on="1" if on else "", post=str(n)).status_code == 303
        assert [b["name"] for b in desk.get("/help/api/blocked").json()] == ["Eve"] * on
        assert ("Eve" in desk.get("/help/blocked").text) is on
        assert write(eve, f"/help/{n}/reply", body=f"Hello {on}").status_code == (403 if on else 303)
    clear = (lambda: call(desk, "DELETE", f"/posts/{n}/reports")) if way == "json" else \
        (lambda: press(desk, f"/help/posts/{n}/reports"))
    assert clear().status_code in (200, 303) and desk.get("/help/api/counts").json()["reported"] == 0
    assert clear().status_code == 404 and call(desk, "PUT", "/blocked/nobody").status_code == 404
    assert [w for w, *_ in log(desk)] == ["cleared reports", "unblocked", "blocked"]
    assert "Eve" in desk.get("/help/log").text
    assert press_public(eve, "/help/me/delete", sure="yes").status_code == 303
    assert "an account that is deleted" in desk.get("/help/log").text and uid not in desk.get("/help/api/log").text


@pytest.mark.parametrize("method, path, body, status", [
    ("GET", "/posts/99", None, 404), ("GET", "/posts/abc", None, 404), ("PATCH", "/posts/99", {"state": "done"}, 404),
    ("PATCH", "/posts/1", {"state": "gone"}, 422), ("PATCH", "/posts/1", {}, 422), ("DELETE", "/replies/99", None, 404),
    ("POST", "/posts/99/answers", {"text": "x"}, 404), ("POST", "/posts/1/answers", {"text": " "}, 422),
    ("POST", "/posts/1/answers", {"text": "x", "state": "gone"}, 422), ("PUT", "/blocked/a%00b", None, 422),
    ("POST", "/posts/1/answers", {"text": "x", "user_id": "a"}, 422)])
def test_what_does_not_work_says_so_and_changes_nothing(world, desk, method, path, body, status):
    post(person(world, "Ann"))
    r = call(desk, method, path, body)
    assert r.status_code == status and isinstance(r.json()["detail"], str)
    assert log(desk) == [] and desk.get("/help/api/counts").json()["replies"] == 0
    if method == "GET":
        assert "<h1>" in desk.get(f"/help{path}").text


def test_code_is_text_here_too_and_the_policy_is_strict(world, desk):
    ann, eve = person(world, "Ann"), person(world, "Eve")
    n = post(eve, title=NASTY[:90], body=NASTY)
    reply(eve, n, NASTY)
    press_public(ann, f"/help/{n}/report", reason=NASTY)
    pages = [desk.get(p) for p in ("/help", f"/help/posts/{n}", "/help/log", "/help/blocked")]
    pages.append(press(desk, f"/help/posts/{n}/answer", body=NASTY, state=NASTY))
    assert pages[-1].status_code == 422 and "&lt;script" in pages[-1].text      # the text is not lost
    for p in pages:
        assert "<script" not in p.text and "<img src=x" not in p.text and p.text.count("<img ") == 1 and " style=" not in p.text
        assert "default-src 'none'" in p.headers["content-security-policy"] and p.headers["cache-control"] == "no-store"
    assert json.loads(desk.get(f"/help/api/posts/{n}").text)["text"].startswith("<script>")


def test_another_place_in_the_panel(world):
    n = post(person(world, "Ann"))
    panel = pretend.create_panel(world.where, at="/day/questions", overview="/panel")
    client = TestClient(panel, base_url=pretend.URL, follow_redirects=False, headers=OWNER)
    for path in ("", f"/posts/{n}", "/log", "/blocked"):
        page = client.get(f"/day/questions{path}")
        assert page.status_code == 200
        addresses = re.findall(r'(?:href|action|src)="([^"]*)"', page.text)
        assert all(a.startswith(("/day/questions", "#")) or a == "/panel" for a in addresses), path
        for a in addresses:
            if "/look/" in a:
                r = client.get(a)
                assert r.status_code == 200 and "immutable" in r.headers["cache-control"], a
    panel.state.pool.close()


def test_the_chosen_list_is_still_there_after_a_click(world, desk):
    ann = person(world, "Ann")
    n, other = post(ann, title="First one"), post(ann, title="Second one", kind="bug")
    press(desk, f"/help/posts/{other}/state", state="done")
    assert "Second one" not in desk.get("/help").text                       # begins with what is open
    page = desk.get("/help?show=done&words=second").text
    to = f"/help/posts/{other}?show=done&amp;words=second"
    assert f'href="{to}"' in page and "First one" not in page
    page = desk.get(to.replace("&amp;", "&")).text
    assert 'aria-current="true"><span class="tag bug">' in page and "First one" not in page
    action = re.search(r'action="(/help/posts/\d+/state[^"]*)"', page)[1].replace("&amp;", "&")
    r = press(desk, action, state="open")
    assert r.headers["location"] == f"/help/posts/{other}?show=done&words=second&said=state"
    assert "First one" in desk.get("/help?show=all").text and "Second one" in desk.get(f"/help/posts/{n}?show=all").text
    assert desk.get("/help?show=nonsense&kind=nonsense&page=x").status_code == 200


def test_deleting_at_the_same_moment_as_the_writer(world, desk):
    from server.tests.test_server import together
    from server.tests.test_help import token
    for i in range(6):
        ann = person(world, f"Ann {i}")
        n, uid = post(ann), account(world, f"Ann {i}")
        key = token(ann)
        codes = together(lambda: press_public(ann, "/help/me/delete", csrf=key, sure="yes"),
                         lambda: call(desk, "DELETE", f"/posts/{n}"), lambda: call(desk, "PUT", f"/blocked/{uid}"),
                         lambda: call(desk, "POST", f"/posts/{n}/answers", {"text": "Hello"}))
        assert codes[0] == 303 and set(codes[1:]) <= {200, 404}, codes
    with db.connect(world.where) as con:
        for table in ("users", "help_posts", "help_replies", "help_people"):
            assert con.execute(f"SELECT count(*) n FROM {table}").fetchone()["n"] == 0, table


# ── the rights of the role ──

ALLOWED = {
    *[("users", "SELECT", c) for c in ("id", "nickname", "plan", "created")],
    *[("sessions", "SELECT", c) for c in ("user_id", "used", "n")],
    *[("teams", "SELECT", c) for c in ("id", "name", "owner", "goal", "created")],
    ("members", "SELECT", "*"), ("totals", "SELECT", "*"), ("schema_migrations", "SELECT", "*"),
    ("help_posts", "SELECT", "*"), ("help_posts", "DELETE", "*"), ("help_posts", "UPDATE", "state"),
    ("help_replies", "SELECT", "*"), ("help_replies", "DELETE", "*"),
    *[("help_replies", "INSERT", c) for c in ("post", "maker", "body", "created")],
    *[("help_people", "SELECT", c) for c in ("user_id", "name", "blocked", "created")], ("help_people", "UPDATE", "blocked"),
    ("help_votes", "SELECT", "post"), ("help_reports", "DELETE", "*"),
    *[("help_reports", "SELECT", c) for c in ("id", "post", "reply", "reason", "created")], ("help_log", "SELECT", "*"),
    *[("help_log", "INSERT", c) for c in ("who", "what", "post", "reply", "person", "created")]}


def test_the_role_has_exactly_these_rights(world):
    """Asked of Postgres for every table and column there is, so a new table is covered too."""
    pretend.grant(world.where)
    with db.connect(world.where) as con:
        con.execute("GRANT UPDATE (body), SELECT ON help_posts TO day_panel")       # as if an older file had
        pretend.grant(world.where)                                                  # running it again takes it back
        rights = set()
        tables = con.execute("SELECT oid, relname FROM pg_class WHERE relnamespace = 'public'::regnamespace "
                             "AND relkind IN ('r', 'v', 'm', 'p', 'f')").fetchall()
        for t in tables:
            columns = [r["attname"] for r in con.execute("SELECT attname FROM pg_attribute WHERE attrelid = %s AND attnum > 0 "
                                                         "AND NOT attisdropped", (t["oid"],))]
            for right in ("SELECT", "INSERT", "UPDATE", "DELETE", "TRUNCATE", "TRIGGER", "REFERENCES"):
                if con.execute("SELECT has_table_privilege('day_panel', %s::oid, %s) x", (t["oid"], right)).fetchone()["x"]:
                    rights.add((t["relname"], right, "*"))
                elif right in ("SELECT", "INSERT", "UPDATE", "REFERENCES"):
                    rights |= {(t["relname"], right, c) for c in columns if con.execute(
                        "SELECT has_column_privilege('day_panel', %s::oid, %s, %s) x", (t["oid"], c, right)).fetchone()["x"]}
        assert rights == ALLOWED
        role = con.execute("SELECT * FROM pg_roles WHERE rolname = 'day_panel'").fetchone()
        assert not any(role[k] for k in ("rolsuper", "rolcreaterole", "rolcreatedb", "rolreplication", "rolbypassrls"))
        assert con.execute("SELECT has_schema_privilege('day_panel', 'public', 'CREATE') x").fetchone()["x"] is False
        assert con.execute("SELECT count(*) n FROM pg_auth_members WHERE member = 'day_panel'::regrole").fetchone()["n"] == 0


@pytest.mark.parametrize("sql", [
    "SELECT * FROM sessions", "SELECT token FROM web_sessions", "SELECT * FROM web_logins", "SELECT * FROM codes",
    "SELECT * FROM logins", "SELECT google FROM users", "SELECT invite FROM teams", "SELECT * FROM items",
    "UPDATE totals SET minutes = 1", "SELECT user_id FROM help_votes", "SELECT user_id FROM help_reports", "SELECT looks FROM help_people",
    "UPDATE users SET plan = 'plus'", "DELETE FROM users", "UPDATE help_posts SET body = 'x'", "UPDATE help_people SET name = 'x'",
    "UPDATE help_replies SET body = 'x'", "DELETE FROM help_people", "DELETE FROM help_log", "UPDATE help_log SET who = 'x'",
    "INSERT INTO help_posts (user_id, kind, title, body, created) VALUES ('u', 'bug', 'x', 'x', 1)",
    "INSERT INTO help_replies (post, user_id, body, created) VALUES (1, 'u', 'x', 1)",
    "INSERT INTO web_sessions VALUES ('t', 'u', 1)", "INSERT INTO sessions (token, user_id, used) VALUES ('t', 'u', 1)",
    "CREATE TABLE mine (id INT)", "TRUNCATE help_posts"])
def test_what_the_role_must_not_do_is_refused_by_postgres(world, sql):
    pretend.grant(world.where)
    with db.connect(world.where) as con:
        con.execute("SET ROLE day_panel")
        with pytest.raises(psycopg.errors.InsufficientPrivilege):
            con.execute(sql)


def test_the_role_cannot_answer_in_the_name_of_an_account(world):
    n = post(person(world, "Ann"))
    pretend.grant(world.where)
    with db.connect(world.where) as con:
        con.execute("SET ROLE day_panel")
        with pytest.raises(psycopg.errors.CheckViolation):                  # no account, so it has to say "maker"
            con.execute("INSERT INTO help_replies (post, maker, body, created) VALUES (%s, false, 'x', 1)", (n,))
