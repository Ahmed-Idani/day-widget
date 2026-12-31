"""The control panel: who gets in, what its database login can't do, and what it shows."""
import re
import json
import time

import pytest

pytest.importorskip("fastapi")
jwt = pytest.importorskip("jwt")
import psycopg  # noqa: E402
from cryptography.hazmat.primitives.asymmetric import rsa  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from server import db, migrate  # noqa: E402
from server.panel import database, numbers, pages  # noqa: E402
from server.panel.app import create_app, read_links  # noqa: E402
from server.tests import pg  # noqa: E402

ME, CLIENT, NOW, URL = "maker@example.com", "client-1", int(time.time()), "https://panel.test"
KEY, OTHER_KEY = (rsa.generate_private_key(public_exponent=65537, key_size=2048) for _ in range(2))
TASK = json.dumps({"v": 1, "title": ["water <b>the</b> cactus", 1], "prio": [2, 1], "pos": [1, 1], "end": [None, 1], "days": ["2026-12-30", "1"]})
ENTRY = json.dumps({"what": [["dig a well", None], 1], "when": [["2026-12-30T09:00:00", 5400], 1]})


class Keys:
    def get_signing_key_from_jwt(self, token):
        jwt.get_unverified_header(token)
        return type("Key", (), {"key": KEY.public_key()})


class Quiet:
    """A Prometheus that knows what it is told, and nothing else."""

    def __init__(self, **known):
        self.known = known

    def everything(self, env, now):
        return {**dict.fromkeys(numbers.queries(env)), "hours": None, **self.known}


FINE = {"up": 2, "wanted": 2, "db": 1, "slow": 0.02, "failed": 0, "cpu": 0.2, "free": 4 * 2 ** 30, "memory": 8 * 2 ** 30,
        "disk_free": 50 * 2 ** 30, "disk": 70 * 2 ** 30, "backup": NOW - 3600, "since": NOW - 7200}


def fine(**other):
    known = {k: [({}, float(v))] for k, v in FINE.items()}
    return Quiet(**{**known, "alerts": [], "parts": [({"name": "day", "sync_status": "Synced", "health_status": "Healthy"}, 1.0)],
                    "image": [({"image": "ghcr.io/x/day-server:abcdef1234@sha256:00"}, 1.0)],
                    "hours": [(NOW, 12.0)], **other})


def token(key=KEY, alg="RS256", **claims):
    return jwt.encode({"iss": "https://accounts.google.com", "aud": CLIENT, "sub": "1", "email": ME, "email_verified": True,
                       "iat": NOW - 5, "exp": NOW + 3000, **claims}, key, algorithm=alg)


@pytest.fixture
def where():
    """A database with three made-up people."""
    where = pg.fresh()
    with db.connect(where) as con:
        try:
            con.execute("CREATE ROLE day_panel LOGIN")
        except psycopg.errors.DuplicateObject:
            pass
        assert migrate.panel(con) and migrate.panel(con)            # twice: every release runs it again
        for who, name, used in (("a", "Nomad 1", NOW - 60), ("b", "<script>x</script>", NOW - 9000), ("c", "Nomad 3", None)):
            con.execute("INSERT INTO users (id, google, nickname, created) VALUES (%s, %s, %s, %s)", (who, "hash-" + who, name, NOW - 90000))
            if used:
                con.execute("INSERT INTO sessions (token, user_id, used) VALUES (%s, %s, %s)", ("token-" + who, who, used))
        con.execute("INSERT INTO teams VALUES ('t', 'Oasis', 'SECRETINVITE', 'a', 0, %s)", (NOW,))
        con.execute("INSERT INTO members (team, user_id, joined) VALUES ('t', 'a', %s), ('t', 'b', %s)", (NOW, NOW))
        con.execute("INSERT INTO totals VALUES ('a', to_timestamp(%s)::date, 95, 4)", (NOW,))
        con.execute("INSERT INTO items VALUES ('a', 'task', '1', 1, %s, %s), ('a', 'entry', '2', 2, %s, %s), ('a', 'task', '3', 3, 5, NULL)",
                    (NOW * 1000, TASK, NOW * 1000, ENTRY))
    return where


def panel(where, prometheus=None, clock=lambda: NOW):
    as_panel = where.replace("//postgres@", "//day_panel@")
    assert as_panel != where
    app = create_app({"DAY_ENV": "staging", "PANEL_DB": as_panel, "PANEL_EMAIL": ME, "GOOGLE_CLIENT_ID": CLIENT,
                      "PANEL_URL": URL, "PANEL_SECRET": "s" * 40, "PANEL_PUBLIC": "https://day.test"},
                     clock, Keys(), prometheus or fine())
    return TestClient(app, headers={"Authorization": f"Bearer {token()}", "Sec-Fetch-Site": "same-origin"})


def test_nothing_is_shown_without_the_right_login(where):
    with panel(where) as c:
        paths = ["/", "/live/online", "/people", "/people/a", "/people/a/tasks", "/database", "/help", "/help/posts/1",
                 "/help/posts/1/answer", "/help/posts/1/delete", "/help/replies/1/delete", "/help/blocked/a", "/help/log",
                 "/help/api/posts", "/help/look/day.css"]
        for path in paths + ["/static/panel.css", "/nothing", "/docs", "/openapi.json"]:
            for method in ("GET", "POST"):
                for bad in ("", "Bearer", "Basic abc", f"Bearer {token()}x"):
                    r = c.request(method, path, headers={"Authorization": bad})
                    assert (r.status_code, r.text) == (401, "Sign in first."), (method, path, bad)
        assert c.get("/").status_code == c.get("/static/panel.css").status_code == 200


@pytest.mark.parametrize("bad", [
    lambda: token(email="somebody@example.com"), lambda: token(email=f"x{ME}"), lambda: token(email_verified=False),
    lambda: token(email_verified="true"), lambda: token(aud="another-app"), lambda: token(iss="https://evil.example"),
    lambda: token(exp=NOW - 60), lambda: token(key=OTHER_KEY), lambda: token(key="k" * 40, alg="HS256"),
    lambda: jwt.encode({"email": ME, "aud": CLIENT}, None, algorithm="none")])
def test_tokens_that_open_nothing(where, bad):
    with panel(where) as c:
        assert c.get("/people", headers={"Authorization": f"Bearer {bad()}"}).status_code == 401
        # and a name in a header from outside is no login
        assert c.get("/people", headers={"Authorization": "", "X-Forwarded-Email": ME, "X-Forwarded-User": ME}).status_code == 401


def test_the_database_refuses_what_the_panel_should_not_see(where):
    with psycopg.connect(where.replace("//postgres@", "//day_panel@"), autocommit=True) as con:
        for sql in ("SELECT google FROM users", "SELECT * FROM users", "SELECT token FROM sessions", "SELECT * FROM sessions",
                    "SELECT * FROM logins", "SELECT * FROM codes", "SELECT invite FROM teams", "SELECT * FROM teams",
                    "SELECT body FROM items", "SELECT count(*) FROM items",
                    "UPDATE users SET plan = 'plus'", "DELETE FROM users", "INSERT INTO members VALUES ('t', 'c', 1)",
                    "DELETE FROM panel.looked", "UPDATE panel.looked SET who = 'x'", "INSERT INTO panel.looked (who) VALUES ('x')",
                    "TRUNCATE totals", "DROP VIEW panel.stored", "CREATE TABLE panel.mine (a INT)", "CREATE TABLE public.mine (a INT)",
                    "SELECT pg_read_file('/etc/passwd')", "SET ROLE postgres"):
            with pytest.raises(psycopg.errors.InsufficientPrivilege):
                con.execute(sql)
        with pytest.raises(psycopg.errors.RaiseException):
            con.execute("SELECT * FROM panel.show('', 'a')")


def test_opening_tasks_is_written_down_and_only_the_button_does_it(where):
    with panel(where) as c:
        assert "cactus" not in c.get("/people/a").text and "Never opened" in c.get("/people/a").text
        for site in ("cross-site", "none", "same-site", ""):
            assert c.post("/people/a/tasks", headers={"Sec-Fetch-Site": site}).status_code == 403
        assert c.get("/people/a/tasks").status_code == 405
        with db.connect(where) as con:
            assert con.execute("SELECT count(*) AS n FROM panel.looked").fetchone()["n"] == 0
            page = c.post("/people/a/tasks").text
            assert "water &lt;b&gt;the&lt;/b&gt; cactus" in page and "dig a well" in page and "1 h 30" in page
            assert [(r["who"], r["person"]) for r in con.execute("SELECT * FROM panel.looked")] == [(ME, "a")]
        assert f"Last opened just now by {ME}" in c.get("/people/a").text
        assert c.post("/people/nobody/tasks").status_code == 404


def test_somebody_who_deletes_the_account_is_gone_at_once(where):
    with panel(where) as c, db.connect(where) as con:
        c.post("/people/a/tasks")
        assert "Nomad 1" in c.get("/people").text and "Nomad 1" in c.get("/live/online").text
        con.execute("DELETE FROM users WHERE id = 'a'")
        assert "Nomad 1" not in c.get("/people").text + c.get("/live/online").text + c.get("/").text
        assert c.get("/people/a").status_code == 404
        assert "an account that is gone" in c.get("/people").text


def test_online_means_the_last_twelve_minutes(where):
    clock = [NOW]
    with panel(where, clock=lambda: clock[0]) as c:
        assert '<p class="number">1</p>' in c.get("/live/online").text
        clock[0] += 12 * 60
        assert '<p class="number">0</p>' in c.get("/live/online").text


def test_names_stay_text_and_pages_are_not_kept(where):
    with panel(where) as c:
        for path in ("/", "/people", "/people/b", "/database"):
            r = c.get(path)
            assert "<script>x" not in r.text and r.headers["cache-control"] == "no-store"
            assert "noindex" in r.headers["x-robots-tag"] and "default-src 'none'" in r.headers["content-security-policy"]


def test_what_cannot_be_seen_is_never_called_fine(where):
    with panel(where) as c:
        page = c.get("/").text
        assert "All is well" in page and "abcdef1" in page
    with panel(where, Quiet()) as c:
        page = c.get("/").text
        assert "All is well" not in page and "can&#x27;t see" in page and page.count("unknown") >= 8
    with panel(where, fine(slow=None)) as c:
        assert "Not everything can be seen" in c.get("/").text
    with panel(where, fine(alerts=[({"alertname": "Disk almost full"}, 1.0)])) as c:
        assert "1 thing needs a look" in c.get("/").text
    assert numbers.one([({}, float("nan"))]) is None


def test_links_carry_no_secrets(tmp_path):
    file = tmp_path / "links.json"
    for url in ("http://a.example", "https://user:pass@a.example", "https://a.example/?token=1", "javascript:alert(1)", "//a.example"):
        file.write_text(json.dumps([{"name": "x", "url": url, "group": "g"}]))
        with pytest.raises(RuntimeError):
            read_links(file)
    file.write_text(json.dumps([{"name": "x", "url": "https://a.example/b", "group": "g"}]))
    assert len(read_links(file)) == 1
    assert read_links(None) == []


def test_the_database_page_draws_what_is_there_and_shows_no_content(where):
    with panel(where) as c, db.connect(where) as con:
        page = c.get("/database").text
        for name in ("users", "sessions", "teams", "members", "totals", "items", "logins", "codes", "erased"):
            assert f'<section id="{name}">' in page
        assert "members.team belongs to teams" in page and "0001_start" in page and "doesn't keep that" in page
        for secret in ("Nomad 3", "x&lt;/script", "SECRETINVITE", "hash-a", "token-a", "Oasis", "cactus"):
            assert secret not in page
        tables = int(re.search(r"(\d+) tables", page)[1])
        assert not con.execute("""SELECT c.relname, a.attname FROM pg_class c JOIN pg_attribute a ON a.attrelid = c.oid
            WHERE c.relnamespace = 'public'::regnamespace AND c.relkind = 'r' AND a.attnum >= 0 AND NOT a.attisdropped
              AND c.relname NOT IN ('migrations', 'schema_migrations')
              AND (col_description(c.oid, a.attnum) IS NULL OR obj_description(c.oid, 'pg_class') IS NULL)""").fetchall()
        # a release that changes the tables: right on the next look
        con.execute("CREATE TABLE camels (id INT PRIMARY KEY, rider TEXT REFERENCES users)")
        con.execute("COMMENT ON COLUMN camels.rider IS 'Who <rides> it'")
        page = c.get("/database").text
        assert "camels.rider belongs to users" in page and "Who &lt;rides&gt; it" in page and f"{tables + 1} tables" in page


def test_slow_questions_come_from_a_function_that_the_cluster_makes(where):
    with panel(where) as c, db.connect(where) as con:
        con.execute("CREATE SCHEMA watch")
        con.execute("CREATE FUNCTION watch.slow() RETURNS TABLE (query TEXT, calls BIGINT, ms FLOAT8) LANGUAGE sql AS "
                    "$$ SELECT 'SELECT <x>  FROM t WHERE a = $1', 1200::bigint, 3.25::float8 $$")
        con.execute("GRANT USAGE ON SCHEMA watch TO day_panel")
        page = c.get("/database").text
        assert "SELECT &lt;x&gt; FROM t WHERE a = $1" in page and "1,200" in page and "3.2 ms" in page


def test_tables_that_point_at_each_other_can_be_drawn():
    def made(name, *to):
        return {"name": name, "about": "", "columns": [{"name": x, "type": "text", "key": False, "points": x, "about": ""} for x in to]}
    found = [made("a", "b"), made("b", "a"), made("c", "c"), made("d")]
    assert database.levels(found)["d"] is None
    assert pages.drawing(found).count("<path") == 2 and pages.drawing([])


# ── the help pages ──

@pytest.fixture
def asked(where):
    """Two posts by made-up people."""
    with db.connect(where) as con:
        for who, name in (("a", "Dune Fox"), ("b", "Spam Lord")):
            con.execute("INSERT INTO help_people (user_id, name, looks, created) VALUES (%s, %s, %s, %s)", (who, name, name, NOW))
            con.execute("INSERT INTO help_posts (user_id, kind, title, body, created) VALUES (%s, 'bug', %s, 'It <b>broke</b>', %s)",
                        (who, f"From {name}", NOW - 600))
    return where


def form(c, page, what):
    """What a click on the button of that form sends."""
    found = next(f for f in re.findall(r"<form.*?</form>", c.get(page).text, re.S) if f'action="{what}' in f)
    return re.search(r'name="csrf" value="([^"]+)"', found)[1]


def test_the_creator_answers_deletes_and_blocks(asked):
    with panel(asked) as c, db.connect(asked) as con:
        assert '<a href="/help">2</a>' in c.get("/").text and "posts wait for an answer" in c.get("/").text
        page = c.get("/help/posts/1")
        assert "From Dune Fox" in page.text and "It &lt;b&gt;broke&lt;/b&gt;" in page.text and "https://day.test/help/1" in page.text
        assert 'href="/people"' in page.text and 'href="/help" aria-current="page"' in page.text
        # with "no-referrer" a browser says "Origin: null", and every button would be refused
        assert page.headers["referrer-policy"] == "same-origin" and page.headers["cache-control"] == "no-store"
        assert "noindex" in page.headers["x-robots-tag"]
        me = {"Origin": URL}
        key = form(c, "/help/posts/1", "/help/posts/1/answer")
        r = c.post("/help/posts/1/answer", data={"csrf": key, "body": "Fixed!", "state": "done"}, headers=me, follow_redirects=False)
        assert r.status_code == 303 and "Your answer is public now" in c.get(r.headers["location"]).text
        assert "<bdi>Ahmed</bdi>" in c.get("/help/posts/1").text and "creator of Parasang" in c.get("/help/posts/1").text
        assert con.execute("SELECT state FROM help_posts WHERE id = 1").fetchone()["state"] == "done"
        assert '<a href="/help">1</a>' in c.get("/").text and "post waits for an answer" in c.get("/").text
        c.post("/help/blocked/b", data={"csrf": key, "on": "1"}, headers=me)
        c.post("/help/posts/2/delete", data={"csrf": key}, headers=me)
        assert con.execute("SELECT blocked FROM help_people WHERE user_id = 'b'").fetchone()["blocked"]
        assert [r["id"] for r in con.execute("SELECT id FROM help_posts")] == [1]
        rows = con.execute("SELECT who, what FROM help_log ORDER BY id").fetchall()
        assert {r["who"] for r in rows} == {"the creator"} and [r["what"] for r in rows] == ["answered", "set to done", "blocked", "deleted post"]


def test_nobody_else_can_press_these_buttons(asked):
    with panel(asked) as c, db.connect(asked) as con:
        key = form(c, "/help/posts/1", "/help/posts/1/answer")
        for headers, sent in (({"Origin": "https://evil.example"}, key), ({"Origin": "null"}, key), ({}, key), ({"Origin": URL}, "0" * 64),
                              ({"Origin": URL}, "")):
            assert c.post("/help/posts/1/delete", data={"csrf": sent}, headers=headers).status_code == 403
        for bad in ("", f"Bearer {token(email='somebody@example.com')}", f"Bearer {token(key=OTHER_KEY)}"):
            assert c.post("/help/posts/1/delete", data={"csrf": key}, headers={"Origin": URL, "Authorization": bad}).status_code == 401
        assert con.execute("SELECT count(*) AS n FROM help_posts").fetchone()["n"] == 2


def test_a_new_panel_on_a_database_that_is_not_ready_yet(asked):
    """The panel gets a new version before production does."""
    with panel(asked) as c, db.connect(asked) as con:
        con.execute("REVOKE ALL ON help_posts, help_replies FROM day_panel")
        assert c.get("/").status_code == 200 and "does not let me see them yet" in c.get("/").text
