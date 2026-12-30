"""The control panel: how the server is doing, and who uses it. For one person, and only to look.

It stands behind oauth2-proxy, but checks the login again by itself (login.py). Its own login for
the database can't change anything and can't see what lets somebody in (access.sql).

Settings: DAY_ENV, PANEL_DB, PANEL_EMAIL, GOOGLE_CLIENT_ID, PANEL_PROMETHEUS, and PANEL_LINKS (a JSON
file: [{"name": …, "url": …, "group": …, "about": …}]).

    uvicorn --factory server.panel.app:create_app
"""
import contextlib
import json
import os
import pathlib
import re
import time

import psycopg
from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles

from server import db
from server.panel import database, pages, people
from server.panel.login import Login, Refused
from server.panel.numbers import Prometheus

HERE = pathlib.Path(__file__).parent
HEADERS = {
    "Cache-Control": "no-store", "X-Content-Type-Options": "nosniff", "Referrer-Policy": "no-referrer",
    "X-Robots-Tag": "noindex, nofollow", "Cross-Origin-Opener-Policy": "same-origin",
    "Strict-Transport-Security": "max-age=31536000",
    "Content-Security-Policy": "default-src 'none'; img-src 'self'; style-src 'self'; font-src 'self'; script-src 'self'; "
                               "connect-src 'self'; base-uri 'none'; form-action 'self'; frame-ancestors 'none'"}


def read_links(path):
    """The doors on the home page. A password or a token has no place in an address."""
    links = json.loads(pathlib.Path(path).read_text(encoding="utf-8")) if path else []
    for link in links:
        if not re.fullmatch(r"(/(?!/)|https://)[^\s@?#]*", link["url"]):
            raise RuntimeError(f"{link['name']}: only https:// or a path, without ?, # or @")
    return links


def create_app(env=None, clock=time.time, keys=None, prometheus=None):
    env = os.environ if env is None else env
    stage, login = env["DAY_ENV"], Login(env["GOOGLE_CLIENT_ID"], env["PANEL_EMAIL"], keys)
    links = read_links(env.get("PANEL_LINKS"))
    prometheus = prometheus or Prometheus(env["PANEL_PROMETHEUS"])
    pool = db.pool(env["PANEL_DB"], 4)

    @contextlib.asynccontextmanager
    async def lifespan(_app):
        yield
        pool.close()

    def me(request: Request):
        try:
            return login.who(request.headers.get("authorization", ""))
        except Refused as e:
            raise HTTPException(401, "Sign in first.") from e

    def con():
        return db.Con(pool)

    app = FastAPI(title="Day: panel", docs_url=None, redoc_url=None, openapi_url=None, lifespan=lifespan,
                  default_response_class=HTMLResponse)

    @app.middleware("http")
    async def careful(request: Request, call_next):
        # Everything but /health needs the login, also what somebody adds later and forgets about.
        if request.url.path != "/health":
            try:
                await run_in_threadpool(login.who, request.headers.get("authorization", ""))
            except Refused:
                return HTMLResponse("Sign in first.", 401, HEADERS)
        response = await call_next(request)
        response.headers.update(HEADERS)
        return response

    @app.exception_handler(psycopg.OperationalError)
    def away(_request, _exc):
        return HTMLResponse(pages.sentence("The database does not answer", "Try again in a minute.", stage), 503)

    @app.get("/health")
    def health():
        return "ok"

    @app.get("/")
    def home(c=Depends(con)):
        now = clock()
        return pages.home(people.online(c, int(now)), prometheus.everything(stage, now), now, links, stage)

    @app.get("/live/online")
    def live(c=Depends(con)):
        return pages.online(people.online(c, int(clock())))

    @app.get("/people")
    def everybody(c=Depends(con)):
        now = int(clock())
        return pages.people(people.everybody(c, now), people.count(c), people.looked(c), now, stage, people.ONLINE)

    def one(c, who):
        row = people.person(c, who, int(clock()))
        if row is None:
            raise HTTPException(404, "Nobody here. Maybe the account was deleted.")
        return row

    @app.get("/people/{who}")
    def person(who: str, c=Depends(con)):
        return pages.person(one(c, who), int(clock()), stage, people.ONLINE)

    @app.post("/people/{who}/tasks")
    def tasks(who: str, request: Request, asks=Depends(me), c=Depends(con)):
        # Only from a click on the button: another site must not be able to open them.
        if request.headers.get("sec-fetch-site") != "same-origin":
            raise HTTPException(403, "Use the button.")
        row = one(c, who)
        return pages.person(row, int(clock()), stage, people.ONLINE, people.show(c, asks, who))

    @app.get("/database")
    def tables(c=Depends(con)):
        return pages.database(database.tables(c), database.now(c), database.steps(c), database.slow(c), stage)

    app.mount("/static", StaticFiles(directory=HERE / "static"))
    return app

