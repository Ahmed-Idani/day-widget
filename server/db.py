"""The server's database: one SQLite file, one connection per request."""
import contextlib
import os
import sqlite3
import threading

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id TEXT PRIMARY KEY,
    google TEXT UNIQUE NOT NULL,          -- HMAC of the Google id, never the id or an email
    nickname TEXT NOT NULL,
    plan TEXT NOT NULL DEFAULT 'free',
    seq INTEGER NOT NULL DEFAULT 0,       -- counts the user's synced changes
    created INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS sessions (
    token TEXT PRIMARY KEY,               -- SHA-256 of the token
    user TEXT NOT NULL REFERENCES users ON DELETE CASCADE,
    used INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS logins (       -- sign-ins under way
    state TEXT PRIMARY KEY, challenge TEXT NOT NULL, app_state TEXT NOT NULL,
    port INTEGER NOT NULL, nonce TEXT NOT NULL, created INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS codes (        -- one-time codes handed to the app
    code TEXT PRIMARY KEY, user TEXT NOT NULL REFERENCES users ON DELETE CASCADE,
    challenge TEXT NOT NULL, created INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS teams (
    id TEXT PRIMARY KEY, name TEXT NOT NULL, invite TEXT UNIQUE NOT NULL,
    owner TEXT NOT NULL REFERENCES users ON DELETE CASCADE,
    goal INTEGER NOT NULL DEFAULT 0,      -- minutes a week, together
    created INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS members (
    team TEXT NOT NULL REFERENCES teams ON DELETE CASCADE,
    user TEXT NOT NULL REFERENCES users ON DELETE CASCADE,
    joined INTEGER NOT NULL, PRIMARY KEY (team, user));
CREATE INDEX IF NOT EXISTS members_user ON members (user);
CREATE TABLE IF NOT EXISTS totals (       -- the only thing a group sees
    user TEXT NOT NULL REFERENCES users ON DELETE CASCADE,
    day TEXT NOT NULL, minutes INTEGER NOT NULL, tasks INTEGER NOT NULL,
    PRIMARY KEY (user, day));
CREATE TABLE IF NOT EXISTS items (        -- synced tasks and entries, only for their owner
    user TEXT NOT NULL REFERENCES users ON DELETE CASCADE,
    kind TEXT NOT NULL, id TEXT NOT NULL, seq INTEGER NOT NULL,
    changed INTEGER NOT NULL, body TEXT,  -- body NULL: deleted
    PRIMARY KEY (user, kind, id));
CREATE INDEX IF NOT EXISTS items_seq ON items (user, seq);
CREATE TABLE IF NOT EXISTS erased (       -- how often somebody erased their synced copy
    user TEXT PRIMARY KEY REFERENCES users ON DELETE CASCADE, times INTEGER NOT NULL);
"""


def connect(path):
    con = sqlite3.connect(path, isolation_level=None, timeout=10, check_same_thread=False)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys = ON")
    con.execute("PRAGMA secure_delete = ON")          # deleted really means gone
    return con


def private(path):
    """Make the file, readable by the server only. SQLite gives its -wal and -shm the same mode."""
    os.close(os.open(path, os.O_RDWR | os.O_CREAT, 0o600))
    os.chmod(path, 0o600)


def prepare(path):
    private(path)
    con = connect(path)
    con.execute("PRAGMA journal_mode = WAL")
    con.executescript(SCHEMA)
    con.close()


class Busy(Exception):
    pass


# The server is one process, so its threads can queue here. Left to SQLite, whoever
# waits asks again now and then, and under load some wait for seconds.
_turn = threading.Lock()


@contextlib.contextmanager
def writing(con):
    """One writer at a time; everything inside happens, or nothing."""
    if not _turn.acquire(timeout=10):
        raise Busy
    try:
        try:
            con.execute("BEGIN IMMEDIATE")
        except sqlite3.OperationalError as e:           # another process, for more than 10 s
            raise Busy from e
        try:
            yield con
        except BaseException:
            con.execute("ROLLBACK")
            raise
        con.execute("COMMIT")
    finally:
        _turn.release()


def forget_old_pages(con):
    """Clear the write-ahead log, which still holds what was just deleted. If a reader
    is in the way it is cleared a little later, when the last connection closes."""
    con.execute("PRAGMA busy_timeout = 500")
    con.execute("PRAGMA wal_checkpoint(TRUNCATE)").fetchall()
