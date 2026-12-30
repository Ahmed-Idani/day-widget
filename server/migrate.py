"""python -m server.migrate: bring the database (DAY_DB) up to date. Safe to run again.

migrations/0002_what.sql is the second step. A step that ran is never edited: add another.
While a release goes out, the version before still runs on the new tables. So a step only
adds things; what nobody uses any more goes in a later release.
"""
import hashlib
import os
import pathlib
import re

from server import db

FOLDER = pathlib.Path(__file__).parent / "migrations"
LOCK = 7_306_000


def steps(folder=FOLDER):
    """[(number, name, sql)], without gaps."""
    out = []
    for f in sorted(folder.glob("*.sql")):
        if not re.fullmatch(r"\d{4}_[a-z0-9_]+\.sql", f.name):
            raise RuntimeError(f"{f.name}: call it 0002_what.sql")
        out.append((int(f.name[:4]), f.stem, f.read_text(encoding="utf-8")))
    if [n for n, _name, _sql in out] != list(range(1, len(out) + 1)):
        raise RuntimeError("the numbers of the migrations have a gap, or one twice")
    return out


def done(con):
    if con.execute("SELECT to_regclass('schema_migrations') t").fetchone()["t"] is None:
        return {}
    return {r["version"]: r["sha256"] for r in con.execute("SELECT version, sha256 FROM schema_migrations")}


def missing(con, folder=FOLDER):
    """What still has to run. More in the database than here is fine: that is a rollback."""
    ran, out = done(con), []
    for number, name, sql in steps(folder):
        sha = hashlib.sha256(sql.encode()).hexdigest()
        if number not in ran:
            out.append((number, name, sql, sha))
        elif ran[number] != sha:
            raise RuntimeError(f"{name} was changed after it ran. Undo that and add a new step.")
    return out


def migrate(con, folder=FOLDER):
    """Run what is missing, each step whole or not at all. The names of what ran."""
    con.execute("SELECT pg_advisory_lock(%s)", (LOCK,))         # two at once: the second finds nothing to do
    try:
        con.execute("CREATE TABLE IF NOT EXISTS schema_migrations (version INTEGER PRIMARY KEY, "
                    "name TEXT NOT NULL, sha256 TEXT NOT NULL, ran TIMESTAMPTZ NOT NULL DEFAULT now())")
        con.execute("COMMENT ON TABLE schema_migrations IS 'Which steps of server/migrations have run'")
        names = []
        for number, name, sql, sha in missing(con, folder):
            with con.transaction():
                con.execute(sql)
                con.execute("INSERT INTO schema_migrations (version, name, sha256) VALUES (%s, %s, %s)",
                            (number, name, sha))
            names.append(name)
        return names
    finally:
        con.execute("SELECT pg_advisory_unlock(%s)", (LOCK,))


def panel(con):
    """What the login of the control panel may see. False: this database has no panel."""
    if con.execute("SELECT 1 FROM pg_roles WHERE rolname = 'day_panel'").fetchone() is None:
        return False
    with con.transaction():
        con.execute("SELECT pg_advisory_xact_lock(%s)", (LOCK,))
        con.execute((FOLDER.parent / "panel" / "access.sql").read_text(encoding="utf-8"))
    return True


if __name__ == "__main__":
    with db.connect(os.environ["DAY_DB"]) as connection:
        print("ran:", ", ".join(migrate(connection)) or "nothing, all is up to date")
        print("panel:", "may look" if panel(connection) else "none")
