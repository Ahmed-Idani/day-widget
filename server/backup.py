"""python -m server.backup: a consistent copy of the running database.

Kept: the last 14, and the last one of each of the last 14 days, so that a busy
afternoon of releases doesn't push out the nights before.
"""
import contextlib
import datetime as dt
import os
import pathlib
import sqlite3

from server import db


def backup(path, keep=14, now=None):
    now = now or dt.datetime.now(dt.timezone.utc)
    folder = pathlib.Path(path).parent / "backups"
    folder.mkdir(mode=0o700, exist_ok=True)
    target = folder / f"day-{now:%Y%m%d-%H%M%S}.db"
    part = target.with_suffix(".part")          # half a backup must never look like one
    try:
        db.private(part)
        with contextlib.closing(sqlite3.connect(path)) as src, \
                contextlib.closing(sqlite3.connect(part)) as dst:
            src.backup(dst)
            ok = dst.execute("PRAGMA integrity_check").fetchone()[0]
        if ok != "ok":
            raise SystemExit(f"backup failed: {ok}")
        os.replace(part, target)
    finally:
        for left in folder.glob("day-*.part*"):         # also what a crash left
            left.unlink()
    files = sorted(folder.glob("day-*.db"))
    days = {f.name[:12]: f for f in files}              # "day-20261230" -> the last of that day
    for old in set(files) - set(files[-keep:]) - set(sorted(days.values())[-keep:]):
        old.unlink()
    return target


if __name__ == "__main__":
    print(backup(os.environ["DAY_DB"]))
