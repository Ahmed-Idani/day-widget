"""The install page (site/), as files. It knows nobody: no database, no cookies, no log of who came.

    uvicorn --factory server.site:create_app
"""
import os

from starlette.applications import Starlette
from starlette.responses import PlainTextResponse
from starlette.routing import Mount, Route
from starlette.staticfiles import StaticFiles

HEADERS = {
    "Cache-Control": "public, max-age=300", "X-Content-Type-Options": "nosniff", "Referrer-Policy": "no-referrer",
    "Content-Security-Policy": "default-src 'none'; img-src 'self'; style-src 'self'; font-src 'self'; script-src 'self'; "
                               "base-uri 'none'; form-action 'none'; frame-ancestors 'none'"}


class Files(StaticFiles):
    async def get_response(self, path, scope):
        response = await super().get_response(path, scope)
        response.headers.update(HEADERS)
        return response


def create_app(folder=None):
    return Starlette(routes=[
        Route("/health", lambda _request: PlainTextResponse("ok")),
        Mount("/", Files(directory=folder or os.environ.get("DAY_SITE", "/srv/site"), html=True))])
