"""python -m server.backup: a consistent copy of the running database, the last 14 kept."""
import datetime as dt
import os
import pathlib
import sqlite3


def backup(path, keep=14, now=None):
    now = now or dt.datetime.now(dt.timezone.utc)
    folder = pathlib.Path(path).parent / "backups"
    folder.mkdir(mode=0o700, exist_ok=True)
    target = folder / f"day-{now:%Y%m%d-%H%M%S}.db"
    os.umask(0o077)
    src, dst = sqlite3.connect(path), sqlite3.connect(target)
    with dst:
        src.backup(dst)
    ok = dst.execute("PRAGMA integrity_check").fetchone()[0]
    src.close()
    dst.close()
    if ok != "ok":
        target.unlink()
        raise SystemExit(f"backup failed: {ok}")
    for old in sorted(folder.glob("day-*.db"))[:-keep]:
        old.unlink()
    return target


if __name__ == "__main__":
    print(backup(os.environ["DAY_DB"]))
