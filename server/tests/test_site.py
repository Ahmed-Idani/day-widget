"""The install page as the server gives it out."""
import pathlib
import subprocess

import pytest

pytest.importorskip("starlette", reason="the server's own packages (server/requirements.txt)")
from starlette.testclient import TestClient  # noqa: E402

from server.site import create_app  # noqa: E402

ROOT = pathlib.Path(__file__).parent.parent.parent


@pytest.fixture(scope="module")
def site(tmp_path_factory):
    out = tmp_path_factory.mktemp("site")
    subprocess.run(["bash", str(ROOT / "site" / "build.sh"), str(out)], check=True, capture_output=True)
    return TestClient(create_app(str(out)))


@pytest.mark.parametrize("path, kind", [
    ("/", "text/html"), ("/style.css", "text/css"), ("/app.js", "text/javascript"), ("/font.js", "text/javascript"),
    ("/favicon.svg", "image/svg+xml"), ("/docs/desert.png", "image/png")])
def test_the_page_and_what_it_needs(site, path, kind):
    r = site.get(path)
    assert r.status_code == 200 and r.headers["content-type"].startswith(kind)
    assert "default-src 'none'" in r.headers["content-security-policy"] and "set-cookie" not in r.headers


@pytest.mark.parametrize("path", ["/nothing", "/docs/", "/..%2f..%2fetc%2fpasswd", "/%2e%2e/build.sh"])
def test_nothing_else(site, path):
    assert site.get(path).status_code == 404


def test_health(site):
    assert site.get("/health").text == "ok"
