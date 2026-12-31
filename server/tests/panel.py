"""A pretend control panel, only for tests and screenshots: the desk of the help site, and
a header anybody could send instead of a real sign-in. Never use this for anything else.

It connects as the role of panel/access.sql, so whatever works here works with those rights.
"""
import time

import psycopg
from fastapi import FastAPI
from psycopg_pool import ConnectionPool

from server import db, help_admin, migrate

URL = "https://panel.test"


def grant(where):
    with db.connect(where) as con:
        try:
            con.execute("CREATE ROLE day_panel LOGIN")
        except psycopg.errors.DuplicateObject:
            pass
        assert migrate.panel(con)


def as_panel(where, size=4):
    """Connections that have become the panel's role."""
    grant(where)
    return ConnectionPool(where, min_size=1, max_size=size, open=True, configure=lambda c: c.execute("SET ROLE day_panel"),
                          kwargs={"autocommit": True, "row_factory": db.dict_row, "options": db.OPTIONS})


def create_panel(where, who=lambda request: request.headers.get("x-pretend"), url=URL, clock=time.time, **more):
    panel = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
    panel.state.pool = as_panel(where)
    panel.state.desk = help_admin.router(who, panel.state.pool, url=url, secret="p" * 40, clock=clock, **more)
    panel.include_router(panel.state.desk)
    return panel
