"""The documents for contributors name files that exist, and no join was left half done."""
import os
import re
import subprocess

import pytest

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
DOCS = ("AGENTS.md", "CONTRIBUTING.md", "ROADMAP.md", "README.md", "docs/architecture.md", "docs/guide.md",
        "docs/agents/architecture.md", "docs/agents/pitfalls.md", "docs/agents/server.md",
        ".github/CODEOWNERS", ".github/pull_request_template.md")
PLACES = ("", "src", "src/parasang", "docs", "tests", "server", ".github",
          *(f"src/parasang/{f}" for f in ("timer", "pages", "scenes", "art", "online", "system", "qt")))


def read(path):
    with open(os.path.join(ROOT, path), encoding="utf-8") as f:
        return f.read()


@pytest.mark.parametrize("doc", DOCS)
def test_files_named_in_the_docs_exist(doc):
    named = re.findall(r"`/?((?:[\w.-]+/)*[\w.-]+\.(?:py|sh|ps1|yml|md)|(?:src|tests|docs|site|server|day)/[\w./-]*)`",
                       read(doc))
    named = {n for n in named if not n.startswith("app/")}          # in an installed copy, not here
    missing = {n for n in named if not any(os.path.exists(os.path.join(ROOT, p, n)) for p in PLACES)}
    assert not missing


def test_no_join_is_left_half_done():
    files = subprocess.run(["git", "ls-files"], cwd=ROOT, capture_output=True, text=True).stdout.split("\n")
    texts = [f for f in files if f.endswith((".py", ".md", ".yml", ".sh", ".ps1", ".txt", ".html", ".css", ".js"))]
    left = [f for f in texts if os.path.isfile(os.path.join(ROOT, f))
            and re.search(r"^(<<<<<<< |>>>>>>> )", read(f), re.M)]
    assert left == []


@pytest.mark.parametrize("doc", [d for d in DOCS if d.endswith(".md")])
def test_links_inside_the_repository_lead_somewhere(doc):
    text = read(doc)
    links = re.findall(r"\]\(([^)#\s]+)", text) + re.findall(r'<img src="([^"]+)"', text)
    gone = [x for x in links if "://" not in x
            and not os.path.exists(os.path.join(ROOT, os.path.dirname(doc), x))]
    assert gone == []
