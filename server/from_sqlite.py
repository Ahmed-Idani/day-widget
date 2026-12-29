"""python -m server.from_sqlite day-….db: the SQLite database of before, into an empty Postgres (DAY_DB).

Reads the file only. All or nothing, and every row is read back and compared.
"""
import contextlib
import datetime as dt
import os
import pathlib
import sqlite3
import sys

from psycopg import sql

from server import db

# In this order: who is pointed at comes first. Sign-ins under way (logins, codes) stay behind.
TABLES = {
    "users": ("id", "google", "nickname", "plan", "seq", "created"),
    "sessions": ("token", "user_id", "used"),
    "teams": ("id", "name", "invite", "owner", "goal", "created"),
    "members": ("team", "user_id", "joined"),
    "totals": ("user_id", "day", "minutes", "tasks"),
    "items": ("user_id", "kind", "id", "seq", "changed", "body"),
    "erased": ("user_id", "times"),
}


def rows_of(old, table):
    if table == "erased" and not old.execute("SELECT 1 FROM sqlite_master WHERE name = 'erased'").fetchone():
        return []                                               # a backup from before 0.4.0
    names = ", ".join('"user"' if c == "user_id" else c for c in TABLES[table])
    rows = [tuple(r) for r in old.execute(f"SELECT {names} FROM {table} ORDER BY rowid")]
    if table == "totals":
        rows = [(user, dt.date.fromisoformat(day), *rest) for user, day, *rest in rows]
    return rows


def copy(path, con):
    """{table: number of rows}"""
    where = f"{pathlib.Path(path).resolve().as_uri()}?mode=ro"
    counts = {}
    with contextlib.closing(sqlite3.connect(where, uri=True)) as old, con.transaction():
        old.execute("BEGIN")                                    # the same moment for every table
        for table in TABLES:
            con.execute(sql.SQL("LOCK TABLE {}").format(sql.Identifier(table)))
            if con.execute(sql.SQL("SELECT EXISTS (SELECT 1 FROM {}) x").format(
                    sql.Identifier(table))).fetchone()["x"]:
                raise SystemExit(f"{table} is not empty. Nothing was copied.")
        for table, columns in TABLES.items():
            rows, names = rows_of(old, table), sql.SQL(", ").join(map(sql.Identifier, columns))
            with con.cursor() as cur:
                cur.executemany(sql.SQL("INSERT INTO {} ({}) VALUES ({})").format(
                    sql.Identifier(table), names, sql.SQL(", ").join([sql.Placeholder()] * len(columns))), rows)
            back = [tuple(r.values()) for r in con.execute(
                sql.SQL("SELECT {} FROM {}").format(names, sql.Identifier(table)))]
            if sorted(map(repr, back)) != sorted(map(repr, rows)):
                raise SystemExit(f"{table} is not the same after copying. Nothing was copied.")
            counts[table] = len(rows)
    return counts


if __name__ == "__main__":
    with db.connect(os.environ["DAY_DB"]) as connection:
        for name, count in copy(sys.argv[1], connection).items():
            print(f"{name:10}{count:8}  the same")
