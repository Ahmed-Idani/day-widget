"""The server's database: Postgres, with a small pool of connections per copy of the server."""
import contextlib

import psycopg
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

GROUPS = 7_306_001                      # the number of the lock for groups. Any will do, but the same everywhere
# Waiting for ever helps nobody. All of these end as psycopg.OperationalError: a 503.
OPTIONS = "-c lock_timeout=10s -c statement_timeout=30s -c idle_in_transaction_session_timeout=60s"


def connect(where):
    """One connection. where: "postgresql://…", or "" for PGHOST, PGUSER, PGPASSWORD and so on."""
    return psycopg.connect(where, autocommit=True, row_factory=dict_row, options=OPTIONS, connect_timeout=10)


def pool(where, size=10):
    """Connections that are tried before they are handed out, so a restart of Postgres
    is over when it is over. Each statement counts at once, outside of writing()."""
    return ConnectionPool(where, min_size=1, max_size=size, timeout=10, open=True,
                          check=ConnectionPool.check_connection,
                          kwargs={"autocommit": True, "row_factory": dict_row, "options": OPTIONS})


class Con:
    """The database, for one request. Takes a connection from the pool for one statement, or
    for one writing(), and gives it back at once.

    Never keep one between two steps of a request. FastAPI runs each step on one of 40
    threads: with every connection kept by a request that waits for a thread, and every
    thread waiting for a connection, the server stands still for ever.
    """

    def __init__(self, pool):
        self.pool, self.held = pool, None

    @contextlib.contextmanager
    def one(self):
        if self.held is not None:
            yield self.held
        else:
            with self.pool.connection() as c:
                yield c

    def execute(self, sql, args=None):
        with self.one() as c:
            return c.execute(sql, args)             # the rows are all here already

    def executemany(self, sql, rows):
        with self.one() as c, c.cursor() as cur:
            cur.executemany(sql, rows)


@contextlib.contextmanager
def writing(con, user=None, groups=False):
    """Everything inside happens, or nothing.

    Several copies of the server write at the same time, so what is counted or compared
    first needs a lock: `user` for all that belongs to one person, `groups` for who is
    in which group and under which name. Always taken in this order, or two writers
    could wait for each other.
    """
    with con.one() as c, c.transaction():
        con.held = c
        try:
            if groups:
                c.execute("SELECT pg_advisory_xact_lock(%s)", (GROUPS,))
            if user is not None:
                c.execute("SELECT 1 FROM users WHERE id = %s FOR UPDATE", (user,))
            yield con
        finally:
            con.held = None
