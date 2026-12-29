"""Migrations, the copy from SQLite, and several copies of the server on one database."""
import contextlib
import datetime as dt
import hashlib
import sqlite3
import threading

import pytest

pytest.importorskip("fastapi")
import psycopg  # noqa: E402

from server import db, from_sqlite, migrate  # noqa: E402
from server.app import create_app  # noqa: E402
from server.tests import pg  # noqa: E402
from server.tests.test_server import MONDAY, NOW, World, item, push, together  # noqa: E402


@contextlib.contextmanager
def copies(n):
    """The same server n times, as in the cluster."""
    where = pg.fresh()
    worlds = [World(where=where) for _ in range(n)]
    try:
        yield worlds
    finally:
        for w in worlds:
            w.close()


def as_seen_by(world, client):
    """The same signed-in person, but answered by another copy."""
    other = world.browser()
    other.headers["Authorization"] = client.headers["Authorization"]
    return other


# ── migrations ──

def test_migrating_an_empty_database_and_again():
    with db.connect(pg.fresh(tables=False)) as con:
        assert migrate.migrate(con) == [name for _n, name, _sql in migrate.steps()]
        assert migrate.migrate(con) == [] == migrate.missing(con)


def test_two_migrations_at_once_run_every_step_once():
    where, out = pg.fresh(tables=False), []

    def go():
        with db.connect(where) as con:
            out.append(migrate.migrate(con))
    threads = [threading.Thread(target=go) for _ in range(4)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert sorted(map(len, out)) == [0, 0, 0, len(migrate.steps())]


def test_a_step_that_fails_leaves_nothing_behind(tmp_path):
    (tmp_path / "0001_good.sql").write_text("CREATE TABLE good (id INT)")
    (tmp_path / "0002_bad.sql").write_text("CREATE TABLE half (id INT); SELECT nonsense")
    with db.connect(pg.fresh(tables=False)) as con:
        with pytest.raises(psycopg.Error):
            migrate.migrate(con, tmp_path)
        assert [name for _n, name, *_ in migrate.missing(con, tmp_path)] == ["0002_bad"]
        assert con.execute("SELECT to_regclass('half') t").fetchone()["t"] is None
        (tmp_path / "0002_bad.sql").write_text("CREATE TABLE half (id INT)")
        assert migrate.migrate(con, tmp_path) == ["0002_bad"]           # and the lock is free again


def test_a_step_that_ran_cannot_be_changed(tmp_path):
    step = tmp_path / "0001_a.sql"
    step.write_text("CREATE TABLE a (id INT)")
    with db.connect(pg.fresh(tables=False)) as con:
        migrate.migrate(con, tmp_path)
        step.write_text("CREATE TABLE a (id BIGINT)")
        with pytest.raises(RuntimeError, match="was changed"):
            migrate.migrate(con, tmp_path)


@pytest.mark.parametrize("names", [["0001_a.sql", "0003_b.sql"], ["0002_a.sql"], ["1_a.sql"],
                                   ["0001_a.sql", "0001_b.sql"]])
def test_steps_are_numbered_without_gaps(tmp_path, names):
    for name in names:
        (tmp_path / name).write_text("SELECT 1")
    with pytest.raises(RuntimeError):
        migrate.steps(tmp_path)


def env(where, **more):
    return {"DAY_ENV": "production", "DAY_DB": where, "DAY_URL": "https://day.test", "DAY_SECRET": "s" * 40, **more}


def test_the_server_does_not_start_on_old_tables_but_does_on_newer_ones():
    where = pg.fresh(tables=False)
    with pytest.raises(RuntimeError, match="server.migrate"):
        create_app(env(where))
    with db.connect(where) as con:
        migrate.migrate(con)
        con.execute("INSERT INTO schema_migrations (version, name, sha256) VALUES (9999, 'later', 'x')")
    create_app(env(where)).state.pool.close()           # a rollback: the tables stay ahead


def test_every_table_and_column_says_what_it_is():
    """The ER diagram in the control panel is made of these."""
    with db.connect(pg.fresh()) as con:
        silent = con.execute(
            "SELECT c.relname, a.attname FROM pg_class c JOIN pg_attribute a ON a.attrelid = c.oid "
            "WHERE c.relnamespace = 'public'::regnamespace AND c.relkind = 'r' AND a.attnum >= 0 "
            "AND NOT a.attisdropped AND c.relname <> 'schema_migrations' "
            "AND col_description(c.oid, a.attnum) IS NULL "
            "UNION ALL SELECT relname, '' FROM pg_class WHERE relnamespace = 'public'::regnamespace "
            "AND relkind = 'r' AND obj_description(oid) IS NULL").fetchall()
    assert silent == []


def test_no_dev_login_in_production():
    app = create_app(env(pg.fresh(), DAY_DEV_KEY="dev"))
    try:
        assert not any("/dev/" in getattr(r, "path", "") for r in app.routes)
    finally:
        app.state.pool.close()


# ── several copies of the server ──

def test_limits_hold_across_copies():
    with copies(3) as worlds:
        a = worlds[0].user("ann")
        g = a.post("/groups", json={"name": "Study"}).json()
        users = [worlds[0].user(f"user {i}") for i in range(24)]
        for w in worlds:
            w.app.state.limiter.hits.clear()
        codes = together(*[lambda u=as_seen_by(worlds[i % 3], u): u.post("/groups/join", json={"invite": g["invite"]})
                           for i, u in enumerate(users)])
        assert sorted(codes) == [200] * 19 + [402] * 5
        codes = together(*[lambda c=as_seen_by(worlds[i % 3], a), i=i: c.post("/groups", json={"name": f"Group {i}"})
                           for i in range(6)])
        assert sorted(codes) == [200] * 2 + [402] * 4


def test_nobody_gets_a_twin_across_copies():
    with copies(2) as (one, two):
        a, b = one.user("ann"), one.user("bob")
        g = a.post("/groups", json={"name": "Study"}).json()
        assert b.post("/groups/join", json={"invite": g["invite"]}).status_code == 200
        for i in range(8):
            codes = together(lambda: a.patch("/me", json={"nickname": f"Zoe {i}"}),
                             lambda: as_seen_by(two, b).patch("/me", json={"nickname": f"zoe {i}"}))
            assert sorted(codes) == [200, 409]


def test_no_change_is_lost_or_numbered_twice_across_copies():
    with copies(2) as (one, two):
        a = one.user("ann")
        b = as_seen_by(two, a)
        codes = together(*[lambda c=c, i=i: c.post("/sync", json={"since": 0, "changes": [
            item(f"{'ab'[c is b]}{i}-{j}", 1, "x") for j in range(20)]}) for i in range(5) for c in (a, b)])
        assert codes == [200] * 10
        with db.connect(one.where) as con:
            seqs = [r["seq"] for r in con.execute("SELECT seq FROM items ORDER BY seq")]
        assert seqs == list(range(1, 201))


def test_one_person_signing_in_twice_at_once_is_one_account():
    with copies(2) as worlds:
        codes = together(*[lambda w=w: w.http.post("/dev/login/ann", headers={"X-Dev-Key": "dev"})
                           for w in worlds * 4])
        assert codes == [200] * 8
        with db.connect(worlds[0].where) as con:
            assert con.execute("SELECT count(*) n FROM users").fetchone()["n"] == 1


# ── when Postgres is not well, or everybody comes at once ──

def test_a_rush_does_not_freeze_the_server():
    """A real server: far more requests than threads, far more threads than connections."""
    import time

    import httpx
    import uvicorn
    app = create_app(env(pg.fresh()))
    app.state.limiter.full = lambda *_a: False
    run = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=0, log_level="error"))
    thread = threading.Thread(target=run.run, daemon=True)
    thread.start()
    while not run.started:
        time.sleep(0.01)
    url = f"http://127.0.0.1:{run.servers[0].sockets[0].getsockname()[1]}/health"
    out = []

    def visitor():
        with httpx.Client(timeout=5) as c:
            for _ in range(5):
                try:
                    out.append(c.get(url).status_code)
                except httpx.HTTPError as e:
                    out.append(repr(e))
                    return
    visitors = [threading.Thread(target=visitor) for _ in range(100)]
    for t in visitors:
        t.start()
    for t in visitors:
        t.join()
    run.should_exit = True
    thread.join(5)
    assert set(out) == {200} and len(out) == 500, out[-3:]


def test_a_database_that_is_away_is_a_503_and_comes_back():
    with copies(1) as (world,):
        a = world.user("ann")
        name = world.where.rsplit("/", 1)[1]
        with db.connect(pg.server()) as con:
            con.execute(f"ALTER DATABASE {name} ALLOW_CONNECTIONS false")
            con.execute("SELECT pg_terminate_backend(pid) FROM pg_stat_activity WHERE datname = %s", (name,))
            world.app.state.pool.timeout = 1
            assert world.http.get("/health").status_code == 503
            big = {"since": 0, "changes": [item(f"t{i}", 1, "x" * 3000) for i in range(10)]}
            assert a.post("/sync", json=big).status_code == 503         # looked up before the body is read
            text = world.app.state.metrics.text()
            assert "day_db_up 0" in text and "day_requests_total" in text and "day_users" not in text
            con.execute(f"ALTER DATABASE {name} ALLOW_CONNECTIONS true")
        world.app.state.pool.timeout = 10
        assert a.get("/me").status_code == 200


def test_text_postgres_cannot_hold_is_refused_not_a_crash():
    with copies(1) as (world,):
        a = world.user("ann")
        assert a.post("/sync", json={"since": 0, "changes": [item("t", 1, "a\0b")]}).status_code == 422
        assert a.get("/groups/a%00b/board", params={"week": MONDAY}).status_code == 422
        assert push(a)["changes"] == []


# ── the move from SQLite ──

OLD = """
CREATE TABLE users (id TEXT PRIMARY KEY, google TEXT UNIQUE NOT NULL, nickname TEXT NOT NULL,
    plan TEXT NOT NULL DEFAULT 'free', seq INTEGER NOT NULL DEFAULT 0, created INTEGER NOT NULL);
CREATE TABLE sessions (token TEXT PRIMARY KEY, user TEXT NOT NULL, used INTEGER NOT NULL);
CREATE TABLE logins (state TEXT PRIMARY KEY, challenge TEXT, app_state TEXT, port INTEGER, nonce TEXT, created INTEGER);
CREATE TABLE codes (code TEXT PRIMARY KEY, user TEXT, challenge TEXT, created INTEGER);
CREATE TABLE teams (id TEXT PRIMARY KEY, name TEXT NOT NULL, invite TEXT UNIQUE NOT NULL, owner TEXT NOT NULL,
    goal INTEGER NOT NULL DEFAULT 0, created INTEGER NOT NULL);
CREATE TABLE members (team TEXT NOT NULL, user TEXT NOT NULL, joined INTEGER NOT NULL, PRIMARY KEY (team, user));
CREATE TABLE totals (user TEXT NOT NULL, day TEXT NOT NULL, minutes INTEGER NOT NULL, tasks INTEGER NOT NULL,
    PRIMARY KEY (user, day));
CREATE TABLE items (user TEXT NOT NULL, kind TEXT NOT NULL, id TEXT NOT NULL, seq INTEGER NOT NULL,
    changed INTEGER NOT NULL, body TEXT, PRIMARY KEY (user, kind, id));
CREATE TABLE erased (user TEXT PRIMARY KEY, times INTEGER NOT NULL);
"""


@pytest.fixture
def old(tmp_path):
    """A SQLite database as version 0.4.1 left it. Bob joined in the same second as Ann, after her."""
    path, now = tmp_path / "day.db", int(NOW)
    with contextlib.closing(sqlite3.connect(path)) as con:
        con.executescript(OLD)
        con.executemany("INSERT INTO users VALUES (?, ?, ?, 'free', ?, ?)",
                        [("ub", "gb", "Bób 🐛", 0, now), ("ua", "ga", "ann", 3, now)])
        con.executemany("INSERT INTO sessions VALUES (?, ?, ?)", [
            (hashlib.sha256(t.encode()).hexdigest(), u, now) for t, u in (("token-b", "ub"), ("token-a", "ua"))])
        con.execute("INSERT INTO codes VALUES ('c', 'ua', 'x', ?)", (now,))
        con.execute("INSERT INTO teams VALUES ('t1', 'Study', 'ABCDEFGHJK', 'ua', 600, ?)", (now,))
        con.executemany("INSERT INTO members VALUES ('t1', ?, ?)", [(u, now - 5 * 86400) for u in ("ua", "ub")])
        con.executemany("INSERT INTO totals VALUES (?, ?, ?, ?)", [("ua", MONDAY, 60, 2), ("ub", "2026-12-29", 5, 0)])
        con.executemany("INSERT INTO items VALUES ('ua', 'task', ?, ?, ?, ?)",
                        [("t1", 1, 1000, '{"text": "caf\u00e9"}'), ("t2", 3, 2000, None)])
        con.execute("INSERT INTO erased VALUES ('ua', 2)")
        con.commit()
    return path


def test_everybody_finds_their_things_after_the_move(old):
    before, where = old.read_bytes(), pg.fresh()
    with db.connect(where) as con:
        assert from_sqlite.copy(str(old), con) == {
            "users": 2, "sessions": 2, "teams": 1, "members": 2, "totals": 2, "items": 2, "erased": 1}
    assert old.read_bytes() == before
    world = World(where=where)
    try:
        a, b = world.browser(), world.browser()
        a.headers["Authorization"], b.headers["Authorization"] = "Bearer token-a", "Bearer token-b"
        assert b.get("/me").json()["nickname"] == "Bób 🐛"
        got = a.post("/sync", json={"since": 0, "changes": [], "copy": 2}).json()
        assert [(c["id"], c["body"]) for c in got["changes"]] == [("t1", '{"text": "caf\u00e9"}'), ("t2", None)]
        assert push(a, item("t3", 3000, "new"), since=3)["cursor"] == 4         # the count goes on
        board = a.get("/groups/t1/board", params={"week": MONDAY}).json()
        assert [(m["nickname"], m["minutes"]) for m in board["members"]] == [("ann", 60), ("Bób 🐛", 5)]
        a.delete("/me")
        assert b.get("/groups").json()[0]["owner"] is True
    finally:
        world.close()


def test_an_older_backup_moves_too(old):
    with contextlib.closing(sqlite3.connect(old)) as con:
        con.execute("DROP TABLE erased")
    with db.connect(pg.fresh()) as con:
        counts = from_sqlite.copy(str(old), con)
    assert counts["erased"] == 0 and counts["items"] == 2


def test_the_move_never_touches_a_database_in_use(old):
    with db.connect(pg.fresh()) as con:
        con.execute("INSERT INTO users (id, google, nickname, created) VALUES ('x', 'x', 'x', 1)")
        with pytest.raises(SystemExit, match="not empty"):
            from_sqlite.copy(str(old), con)
        assert con.execute("SELECT count(*) n FROM users").fetchone()["n"] == 1


def test_a_move_that_fails_halfway_copies_nothing(old):
    with contextlib.closing(sqlite3.connect(old)) as con:
        con.execute("INSERT INTO items VALUES ('nobody', 'task', 'x', 1, 1, 'x')")
        con.commit()
    with db.connect(pg.fresh()) as con:
        with pytest.raises(psycopg.errors.ForeignKeyViolation):
            from_sqlite.copy(str(old), con)
        assert con.execute("SELECT count(*) n FROM users").fetchone()["n"] == 0


def test_days_survive_as_days(old):
    with db.connect(pg.fresh()) as con:
        from_sqlite.copy(str(old), con)
        assert con.execute("SELECT day FROM totals ORDER BY day").fetchone()["day"] == dt.date(2026, 12, 28)
