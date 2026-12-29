"""Tests for the install page in site/ (no browser, no display)."""
import json
import os
import re
import struct
import subprocess
import sys
from html.parser import HTMLParser

import pytest

ROOT = os.path.join(os.path.dirname(__file__), "..")
sys.path.insert(0, ROOT)
import pixel  # noqa: E402

PAGE = os.path.join(ROOT, "site", "index.html")


class _Collect(HTMLParser):
    def __init__(self):
        super().__init__()
        self.refs = []              # (tag, attribute, value)
        self.tags = []              # (tag, attributes)
        self.words = ""             # everything one can read
        self.code = {}              # id of a <code> → its text
        self.meta = {}
        self._code_id = None

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        self.tags.append((tag, a))
        for name in ("src", "href", "srcset"):
            if a.get(name):
                self.refs.append((tag, name, a[name]))
        if tag == "code" and a.get("id"):
            self._code_id = a["id"]
            self.code[self._code_id] = ""
        if tag == "meta" and a.get("http-equiv"):
            self.meta[a["http-equiv"].lower()] = a.get("content", "")

    def handle_endtag(self, tag):
        if tag == "code":
            self._code_id = None

    def handle_data(self, data):
        self.words += " " + data
        if self._code_id:
            self.code[self._code_id] += data


@pytest.fixture(scope="module")
def page():
    p = _Collect()
    with open(PAGE, encoding="utf-8") as f:
        p.feed(f.read())
    return p


def _readme_command(heading):
    with open(os.path.join(ROOT, "README.md"), encoding="utf-8") as f:
        text = f.read()
    section = text.split(heading, 1)[1]
    return re.search(r"```bash\n(.+?)\n```", section, re.S).group(1).strip()


@pytest.mark.parametrize("code_id, heading", [
    ("cmd-install", "## Install"),
    ("cmd-preview", "## New in preview"),
    ("cmd-uninstall", "## Uninstall"),
])
def test_commands_match_the_readme(page, code_id, heading):
    assert page.code[code_id].strip() == _readme_command(heading)


def test_page_loads_nothing_from_other_sites(page):
    for tag, attr, value in page.refs:
        if tag == "a":
            continue                        # plain links are fine, they load nothing
        assert not re.match(r"^(https?:)?//", value), (tag, attr, value)
    csp = page.meta.get("content-security-policy", "")
    assert "default-src 'none'" in csp
    for directive in ("img-src", "style-src", "script-src"):
        assert f"{directive} 'self'" in csp


@pytest.fixture(scope="module")
def built(tmp_path_factory):
    out = tmp_path_factory.mktemp("site")
    subprocess.run(["bash", os.path.join(ROOT, "site", "build.sh"), str(out)],
                   check=True, capture_output=True)
    return out


def test_every_file_the_page_uses_is_built(page, built):
    for tag, attr, value in page.refs:
        if re.match(r"^([a-z]+:|//|#)", value):
            continue
        for path in value.split(","):        # srcset may list several
            path = path.strip().split(" ")[0]
            assert (built / path).is_file(), (tag, attr, path)


def test_font_js_is_the_font_from_pixel_py(built):
    js = (built / "font.js").read_text(encoding="utf-8")
    data = json.loads(js.split("window.DAY_FONT = ", 1)[1].rstrip().rstrip(";"))
    assert data["glyphs"] == pixel.FONT
    assert (data["width"], data["height"], data["advance"]) == (
        pixel.GLYPH_W, pixel.GLYPH_H, pixel.ADVANCE)


def test_the_new_things_are_called_a_preview(page):
    """They are not in the version the install command installs."""
    words = " ".join(page.words.split())
    preview = words.split("New in preview", 1)[1]
    assert "It works, but it's a preview" in preview
    assert "Linux only for now, Windows and macOS are in progress" in preview
    with open(os.path.join(ROOT, "README.md"), encoding="utf-8") as f:
        assert f"`{page.code['cmd-preview-start']}`" in f.read()


def _size(path):
    head = path.read_bytes()[:24]
    if head[:4] == b"GIF8":
        return struct.unpack("<HH", head[6:10])
    return struct.unpack(">II", head[16:24])


def test_pictures_have_words_and_their_real_size(page, built):
    """The size keeps the page from jumping while a picture loads."""
    for tag, a in page.tags:
        if tag == "img":
            assert len(a["alt"]) > 20, a["src"]
        if tag in ("img", "source") and "width" in a:
            path = a.get("src") or a["srcset"]
            assert (int(a["width"]), int(a["height"])) == _size(built / path), path


def test_moving_pictures_stand_still_for_who_asks(page):
    moving = [i for i, (tag, a) in enumerate(page.tags)
              if tag == "img" and a["src"].endswith(".gif")]
    assert moving
    for i in moving:
        tag, a = page.tags[i - 1]
        assert tag == "source" and "prefers-reduced-motion" in a["media"], page.tags[i]
        assert a["srcset"].endswith(".png")


def test_no_inline_styles_or_scripts(page):
    """The page's own security policy would block them, silently."""
    for tag, a in page.tags:
        assert "style" not in a and not any(name.startswith("on") for name in a), (tag, a)
        assert tag != "style" and (tag != "script" or a.get("src")), (tag, a)
