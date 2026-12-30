"""A real Postgres for the tests: DAY_TEST_PG if it is set (CI), or a throwaway container."""
import atexit
import os
import shutil
import subprocess
import time
import uuid

import pytest

IMAGE = "postgres:18"
_ready, _made = {}, []


def _start():
    if not shutil.which("docker"):
        pytest.skip("needs Docker, or DAY_TEST_PG=postgresql://…")
    name = f"day-test-pg-{uuid.uuid4().hex[:8]}"
    made = subprocess.run(
        ["docker", "run", "-d", "--rm", "--name", name, "-p", "127.0.0.1::5432", "--tmpfs", "/var/lib/postgresql",
         "-e", "POSTGRES_HOST_AUTH_METHOD=trust", IMAGE, "-c", "fsync=off", "-c", "max_connections=300"],
        capture_output=True, text=True)
    if made.returncode:
        pytest.skip(f"Docker does not start Postgres: {made.stderr.strip()[-200:]}")
    atexit.register(subprocess.run, ["docker", "rm", "-f", name], capture_output=True)
    port = subprocess.run(["docker", "port", name, "5432"], capture_output=True, text=True).stdout.split(":")[-1].strip()
    return f"postgresql://postgres@127.0.0.1:{port}/postgres"


def server():
    """Where Postgres is, with a template that has all the tables."""
    if not _ready:
        import psycopg

        from server import db, migrate
        where = os.environ.get("DAY_TEST_PG") or _start()
        for i in range(120):
            try:
                psycopg.connect(where, connect_timeout=2).close()
                break
            except psycopg.OperationalError:
                if i == 119:
                    raise
                time.sleep(0.25)
        _ready.update(where=where, template=f"day_t_{uuid.uuid4().hex[:12]}")
        with db.connect(where) as con:
            con.execute(f"CREATE DATABASE {_ready['template']}")
        with db.connect(named(_ready["template"])) as con:
            migrate.migrate(con)
    return _ready["where"]


def named(database):
    return f"{_ready['where'].rsplit('/', 1)[0]}/{database}"


def fresh(tables=True):
    """The address of a new database, with empty tables or with none at all."""
    from server import db
    name = f"day_{uuid.uuid4().hex[:12]}"
    with db.connect(server()) as con:
        while len(_made) > 3:               # 8 MB each, in memory; no test needs more than a few
            con.execute(f"DROP DATABASE IF EXISTS {_made.pop(0)} WITH (FORCE)")
        _made.append(name)
        con.execute(f"CREATE DATABASE {name} TEMPLATE {_ready['template'] if tables else 'template0'}")
    return named(name)
