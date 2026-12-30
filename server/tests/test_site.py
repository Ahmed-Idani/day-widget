"""The install page as the server gives it out."""
import pathlib
import re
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
    ("/", "text/html"), ("/day.css", "text/css"), ("/day.js", "text/javascript"), ("/art/day.woff", "font/woff"),
    ("/art/icon.svg", "image/svg+xml"), ("/art/hero-dusk.png", "image/png")])
def test_the_page_and_what_it_needs(site, path, kind):
    r = site.get(path)
    assert r.status_code == 200 and r.headers["content-type"].startswith(kind)
    assert "default-src 'none'" in r.headers["content-security-policy"] and "set-cookie" not in r.headers


def test_the_page_keeps_to_its_own_rules(site):
    """Everything it asks for is there, is its own, and is of a kind the policy lets through."""
    page, style = site.get("/").text, site.get("/day.css").text
    policy = site.get("/").headers["content-security-policy"]
    assert not re.search(r"<style|\sstyle=|\son\w+=|<script(?![^>]*\ssrc=)", page)
    wanted = re.findall(r'<(?:img|script|link)[^>]*?\s(?:src|href)="([^"]+)"', page) + re.findall(r"url\(([^)]+)\)", style)
    assert len(wanted) > 10
    for path in wanted:
        if path.startswith("https://parasang.ahmedbuilds.dev"):
            path = path.removeprefix("https://parasang.ahmedbuilds.dev") or "/"
        assert ":" not in path and site.get("/" + path.lstrip("/")).status_code == 200, path
        if path.endswith(".woff"):
            assert "font-src 'self'" in policy


@pytest.mark.parametrize("path", ["/nothing", "/art/", "/..%2f..%2fetc%2fpasswd", "/%2e%2e/build.sh"])
def test_nothing_else(site, path):
    assert site.get(path).status_code == 404


def test_health(site):
    assert site.get("/health").text == "ok"
