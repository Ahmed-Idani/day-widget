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


@contextlib.contextmanager
def writing(con, user=None, groups=False):
    """Everything inside happens, or nothing.

    Several copies of the server write at the same time, so what is counted or compared
    first needs a lock: `user` for all that belongs to one person, `groups` for who is
    in which group and under which name. Always taken in this order, or two writers
    could wait for each other.
    """
    with con.transaction():
        if groups:
            con.execute("SELECT pg_advisory_xact_lock(%s)", (GROUPS,))
        if user is not None:
            con.execute("SELECT 1 FROM users WHERE id = %s FOR UPDATE", (user,))
        yield con
