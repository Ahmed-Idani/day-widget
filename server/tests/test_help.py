"""The public help site: who may read, write and change what, and what strangers may try."""
import json
import pathlib
import re
import urllib.parse

import pytest

pytest.importorskip("fastapi")
from server import NAME, db, help, help_data, help_pages  # noqa: E402
from server.tests import pg  # noqa: E402
from server.tests.test_database import copies  # noqa: E402
from server.tests.test_server import VERIFIER, World, finish, item, sign_in, together  # noqa: E402

HERE = {"Origin": "https://day.test"}
GOOGLE = ["64cbfc1f786e", "38949b075b40", "1c8c1b947274"]
POST = {"kind": "question", "title": "Where did it go?", "body": "I can't see Day."}


@pytest.fixture
def world():
    w = World()
    yield w
    w.close()


def begin(world, browser, next="/help"):
    r = browser.get("/help/signin", params={"next": next})
    assert r.status_code == 303, r.text
    q = urllib.parse.parse_qs(urllib.parse.urlsplit(r.headers["location"]).query)
    world.nonce = q["nonce"][0]
    return q


def person(world, name=None, sub=None):
    """A browser signed in to the help pages; with a public name if one is given."""
    browser = world.browser()
    q = begin(world, browser)
    r = finish(world, browser, q, sub or f"google-{name}")
    assert r.status_code == 303 and help.COOKIE in browser.cookies, r.headers
    if name:
        assert press(browser, "/help/me/name", name=name).status_code == 303
    world.app.state.limiter.hits.clear()
    return browser


def token(browser):
    return re.search(r'name="csrf" value="([0-9a-f]{64})"', browser.get("/help/me").text)[1]


def press(browser, path, headers=HERE, csrf=None, **fields):
    return browser.post(path, data={"csrf": csrf or token(browser), **fields}, headers=headers)


def write(browser, path="/help/new", **fields):
    """As the browser sends the pages with a text."""
    return browser.post(path, headers=HERE, files={k: (None, v) for k, v in {"csrf": token(browser), **fields}.items()})


def post(browser, **fields):
    r = write(browser, **{**POST, **fields})
    assert r.status_code == 303, r.text
    return int(re.fullmatch(r"/help/(\d+)\?said=posted", r.headers["location"])[1])


def reply(browser, number, body="Me neither."):
    r = write(browser, f"/help/{number}/reply", body=body)
    assert r.status_code == 303, r.text
    return int(r.headers["location"].split("#r")[1])


def account(world, name):
    with db.connect(world.where) as con:
        return con.execute("SELECT user_id FROM help_people WHERE name = %s", (name,)).fetchone()["user_id"]


def block(world, name, on=True):
    with db.connect(world.where) as con:
        help_data.block(con, "test", account(world, name), on, int(world.time))


# ── reading and signing in ──

def test_everybody_can_read(world):
    ann, stranger = person(world, "Ann"), world.browser()
    n = post(ann)
    reply(ann, n)
    page = stranger.get("/help")
    assert page.status_code == 200 and "Where did it go?" in page.text and "<bdi>Ann</bdi>" in page.text
    page = stranger.get(f"/help/{n}")
    assert "I can't see Day." in page.text.replace("&#x27;", "'") and "Me neither." in page.text
    assert "<button" not in page.text and "/help/signin" in page.text


def test_writing_needs_an_account(world):
    n, stranger = post(person(world, "Ann")), world.browser()
    assert "signin" in stranger.get("/help/new").text and "<form" not in stranger.get("/help/new").text
    for path in ("/help/new", f"/help/{n}/reply", f"/help/{n}/edit"):
        r = stranger.post(path, data={**POST, "body": "a long text"}, headers=HERE)
        assert r.status_code == 401 and "a long text" in r.text         # nobody loses what they wrote
    for path in ("metoo", "report", "delete"):
        r = stranger.post(f"/help/{n}/{path}", data={"on": "1"}, headers=HERE)
        assert r.status_code == 401 and "/help/signin" in r.text
    assert stranger.get("/help/me").status_code == stranger.get("/help/me/export").status_code == 401
    assert stranger.get("/help").text.count("<li>") == 1


@pytest.mark.parametrize("next, to", [
    ("/help/new", "/help/new"), ("/help/12", "/help/12"), ("//evil.test", "/help"), ("https://evil.test", "/help"),
    ("/help/../me", "/help"), ("/help//evil.test", "/help"), ("/help\\evil", "/help"), ("/helpful", "/help"),
    ("/help/new\n", "/help"), ("/me/export", "/help"), ("/help@evil.test", "/help"), ("", "/help")])
def test_after_signing_in_only_to_our_own_pages(world, next, to):
    browser = world.browser()
    r = finish(world, browser, begin(world, browser, next))
    assert (r.status_code, r.headers["location"]) == (303, to)
    assert browser.get("/help/signin", params={"next": next}).headers["location"] == to      # also when signed in


def test_only_the_openid_scope_and_the_same_address_to_come_back_to(world):
    q = begin(world, world.browser())
    assert q["scope"] == ["openid"] and q["redirect_uri"] == ["https://day.test/auth/callback"]


def test_a_sign_in_only_works_in_its_own_browser_once_and_not_for_long(world):
    def refused(browser, q):
        r = finish(world, browser, q)
        return r.headers["location"] == "/help?said=failed" and help.COOKIE not in browser.cookies
    q = begin(world, world.browser())
    assert refused(world.browser(), q)
    browser = world.browser()
    q = begin(world, browser)
    world.claims = {"nonce": "other"}
    assert refused(browser, q)
    world.claims = {}
    assert refused(browser, q)                                      # used up, although it failed
    q = begin(world, browser)
    world.time += 601
    assert refused(browser, q)
    assert "did not work" in browser.get("/help?said=failed").text


def test_the_cookie_is_strict_and_only_its_hash_is_stored(world):
    browser = world.browser()
    r = finish(world, browser, begin(world, browser))
    line = next(h for h in r.headers.get_list("set-cookie") if h.startswith("__Host-day-web="))
    for part in ("HttpOnly", "Secure", "SameSite=lax", "Path=/"):
        assert part in line
    assert "Domain" not in line
    with db.connect(world.where) as con:
        raw = str(con.execute("SELECT * FROM web_sessions").fetchall()) + str(con.execute("SELECT * FROM web_logins").fetchall())
    assert browser.cookies[help.COOKIE] not in raw and "google-id-1" not in raw


def test_the_cookie_is_no_key_to_anything_else(world):
    ann = person(world, "Ann")
    for headers in ({}, {"Authorization": f"Bearer {ann.cookies[help.COOKIE]}"}):
        assert ann.post("/sync", json={"since": 0, "changes": []}, headers=headers).status_code == 401
        assert ann.get("/me", headers=headers).status_code == 401
    app = world.user("bob").headers["Authorization"].split()[1]
    assert world.http.get("/help/me", cookies={help.COOKIE: app}).status_code == 401       # nor the other way round


def test_browsers_and_computers_do_not_push_each_other_out(world):
    computers = []
    for _ in range(10):
        r = world.http.post("/auth/token", json={"code": sign_in(world, "ann"), "verifier": VERIFIER})
        computers.append({"Authorization": f"Bearer {r.json()['token']}"})
        world.app.state.limiter.hits.clear()
    browsers = []
    for _ in range(12):
        world.time += 1
        browsers.append(person(world, sub="ann"))
    assert [world.http.get("/me", headers=h).status_code for h in computers] == [200] * 10
    assert [b.get("/help/me").status_code for b in browsers] == [401] * 2 + [200] * 10
    assert press(browsers[-1], "/help/signout").status_code == 303
    assert browsers[-1].get("/help/me").status_code == 401 and browsers[-2].get("/help/me").status_code == 200
    world.http.post("/auth/logout", headers=computers[0])
    assert browsers[-2].get("/help/me").status_code == 200
    world.http.post("/auth/logout?everywhere=true", headers=computers[1])
    assert browsers[-2].get("/help/me").status_code == 401          # everywhere is everywhere


def test_a_signed_in_browser_is_signed_out_after_thirty_days(world):
    ann = person(world, "Ann")
    world.time += 29 * 86400
    assert ann.get("/help/me").status_code == 200
    world.time += 2 * 86400
    assert ann.get("/help/me").status_code == 401


def test_without_google_keys_people_can_still_read():
    w = World(GOOGLE_CLIENT_SECRET="")
    assert w.http.get("/help").status_code == 200
    r = w.http.get("/help/signin")
    assert r.status_code == 503 and "not set up" in r.text and "text/html" in r.headers["content-type"]
    w.close()


# ── names ──

def test_the_group_nickname_never_becomes_public(world):
    ann = person(world, sub="ann")
    app = world.http.post("/auth/token", json={"code": sign_in(world, "ann"), "verifier": VERIFIER}).json()["token"]
    world.http.patch("/me", json={"nickname": "Secret Nick"}, headers={"Authorization": f"Bearer {app}"})
    page = ann.get("/help/new").text
    assert "This is public." in page and 'name="name"' in page and "Secret Nick" not in page
    r = write(ann, **POST)
    assert r.status_code == 422 and "I can" in r.text                       # no name, no post
    assert write(ann, **POST, name="Ann").status_code == 303
    everything = "".join(ann.get(p).text for p in ("/help", "/help/new", "/help/me", "/help/1"))
    assert "Secret Nick" not in everything and "<bdi>Ann</bdi>" in ann.get("/help/new").text


@pytest.mark.parametrize("name", ["Admin", "adm1n", "The Maker of Day", "The Creator", "cre4tor", "Parasang Creator", "Ahmed", "\u0410hmed", "4hmed", "Day", "D\u0430y", "support", "0fficial Day",
                                  "Ahmed Idani", "Parasang", "The Maker of Parasang", "P4RA5ANG", "p\u0430r\u0430s\u0430ng",
                                  "Parassang fan", "P.a.r.a.s.a.n.g", "P\u00e1ras\u00e4ng", "par@sang", "Parasanq", "d4y", "x", "a" * 25, "<b>hi</b>", "a\u202eb", "\u3164\u3164"])
def test_names_that_mislead_are_refused(world, name):
    r = press(person(world, sub="eve"), "/help/me/name", name=name)
    assert r.status_code == 422 and 'role="alert"' in r.text


def test_ordinary_names_are_fine(world):
    eve = person(world, sub="eve")
    for name in ("Sara Pang", "Sunday", "Dayana", "Parsa", "Helper", "Ahmed B", "Mohamed", "Creative"):
        assert press(eve, "/help/me/name", name=name).status_code == 303, name


def test_nobody_passes_for_somebody_else(world):
    ann, eve = person(world, "Ann"), person(world, sub="eve")
    n = post(ann)
    for twin in ("ann", "ANN", "\u0410nn", "A.n.n"):
        assert press(eve, "/help/me/name", name=twin).status_code == 409
        assert write(eve, f"/help/{n}/reply", body="It is me", name=twin).status_code == 409
    assert press(ann, "/help/me/name", name="Ann B").status_code == 303     # her own is hers to change
    assert "<bdi>Ann B</bdi>" in world.http.get(f"/help/{n}").text
    assert press(eve, "/help/me/name", name="Eve").status_code == 303


# ── what comes from other sites, and what is meant as code ──

FORMS = ["/help/new", "/help/signout", "/help/me/name", "/help/me/delete", "/help/1/reply", "/help/1/metoo", "/help/1/report",
         "/help/1/edit", "/help/1/delete", "/help/replies/1/edit", "/help/replies/1/delete", "/help/replies/1/report"]


def test_every_form_is_in_the_list_and_every_address_is_known(world):
    routes = [r for r in world.app.routes if r.path.startswith("/help")]
    forms = {r.path for r in routes if "POST" in r.methods}
    assert forms == {re.sub("replies/1", "replies/{reply}", f).replace("/1", "/{post}") for f in FORMS}
    assert not any("admin" in r.path or "panel" in r.path for r in world.app.routes)
    assert {r.path for r in routes} - forms == {"/help", "/help/signin", "/help/me", "/help/me/export", "/help/{post}",
                                             "/help/look/{name}"}


@pytest.mark.parametrize("path", FORMS)
def test_forms_from_elsewhere_change_nothing(world, path):
    ann = person(world, "Ann")
    reply(ann, post(ann))
    key, fields = token(ann), {**POST, "name": "Changed", "sure": "yes", "on": "1", "body": "Changed"}
    for headers in ({}, {"Origin": "https://evil.test"}, {"Origin": "null"}, {"Origin": "https://day.test.evil.test"}):
        assert press(ann, path, headers, key, **fields).status_code == 403
    for wrong in ("0" * 64, token(person(world, "Bob")), "\u00e9"):
        assert press(ann, path, HERE, wrong, **fields).status_code == 403
    page = ann.get("/help/1").text
    assert "Where did it go?" in page and "Me neither." in page and "Changed" not in page
    assert ann.get("/help/me").status_code == 200


@pytest.mark.parametrize("kind, body", [("application/json", b"{}"), ("text/plain", b"csrf=x"), ("multipart/form-data", b"x"),
                                        ("multipart/form-data; boundary=x", b"--x\r\n\r\n--x--"), ("", b""),
                                        ("multipart/form-data; boundary=x", b"--x\r\nContent-Type: multipart/mixed; boundary=y"
                                                                            b"\r\n\r\n--y\r\n\r\na\r\n--y--\r\n--x--\r\n"),
                                        ("application/x-www-form-urlencoded", b"a=1&" * 100),
                                        ("application/x-www-form-urlencoded", b"csrf=%ff"),
                                        ("application/x-www-form-urlencoded", b"\xff")])
def test_odd_forms_are_refused(world, kind, body):
    r = person(world, "Ann").post("/help/new", content=body, headers={**HERE, "Content-Type": kind})
    assert r.status_code in (403, 422) and "<h1>" in r.text


NASTY = "<script>alert(1)</script>\"'><img src=x onerror=alert(1)> {style} %s &lt;b&gt;"


def test_code_is_shown_as_text(world):
    ann = person(world, "Ann")
    n = post(ann, title=NASTY[:90], body=NASTY)
    r = reply(ann, n, NASTY)
    pages = [ann.get(p) for p in (f"/help/{n}", f"/help/{n}/edit", f"/help/replies/{r}/edit", "/help", "/help/me")]
    pages += [ann.get("/help", params={"words": NASTY}), write(ann, **{**POST, "title": NASTY[:90], "body": NASTY, "kind": NASTY}),
              press(ann, "/help/me/name", name=NASTY), ann.get("/help", params={"said": NASTY, "kind": NASTY, "page": NASTY})]
    for page in pages:
        assert "<script" not in page.text and "<img src=x" not in page.text and page.text.count("<img ") == 1      # the logo
        policy = page.headers["content-security-policy"]
        assert "default-src 'none'" in policy and "unsafe" not in policy and "script-src" not in policy
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in pages[0].text and "&amp;lt;b&amp;gt;" in pages[0].text
    assert re.search(r"<textarea[^>]*>\n&lt;script&gt;", pages[1].text)
    assert " style=" not in "".join(p.text for p in pages)


def test_the_look_comes_from_our_own_address_and_is_kept(world):
    page = world.http.get("/help")
    assert "style-src 'self'; img-src 'self'; font-src 'self'" in page.headers["content-security-policy"]
    # with "no-referrer" browsers send "Origin: null" with our own forms
    assert page.headers["referrer-policy"] == "same-origin" and page.headers["cache-control"] == "no-store"
    assert world.http.get("/health").headers["referrer-policy"] == "no-referrer"
    files = set(re.findall(r'(?:src|href)="(/help/look/[^"]*)"', page.text))
    css = next(f for f in files if f.endswith(".css"))
    files |= {f"/help/look/{f}" for f in re.findall(r"url\(([\w.-]+)\)", world.http.get(css).text)}
    assert len(files) == 10 and all(re.search(r"\.[0-9a-f]{12}\.(css|png|svg|woff)$", f) for f in files), files
    for f in files:
        r = world.http.get(f)
        assert r.status_code == 200 and "immutable" in r.headers["cache-control"] and "set-cookie" not in r.headers, f
        assert r.headers["content-type"].split(";")[0] in ("text/css", "image/png", "image/svg+xml", "font/woff")
        assert r.headers["x-content-type-options"] == "nosniff"
    for f in ("day.css", "x.png", "..%2fapp.py", css.rsplit("/", 1)[1] + "x"):
        r = world.http.get(f"/help/look/{f}")
        assert r.status_code == 404 and r.headers["cache-control"] == "no-store", f


def test_the_name_of_a_file_changes_with_what_is_in_it(tmp_path, monkeypatch):
    before = help_pages.NAMES
    for f in help_pages.LOOK.iterdir():
        (tmp_path / f.name).write_bytes(f.read_bytes() + (b" " if f.name == "camp.png" else b""))
    monkeypatch.setattr(help_pages, "LOOK", tmp_path)
    after = help_pages._gather()[0]
    assert {f for f in before if before[f] != after[f]} == {"camp.png", "day.css"}      # the stylesheet names the picture


def test_nothing_on_a_page_comes_from_elsewhere(world):
    n = post(person(world, "Ann"))
    for path in ("/help", "/help/new", f"/help/{n}", "/help/me"):
        page = world.http.get(path).text
        assert all(a.startswith("/help/look/") for a in re.findall(r'(?:src|srcset|<link[^>]* href)="([^"]*)"', page)), path
        assert "<style" not in page and " style=" not in page


def test_the_google_button_is_googles_own_file(world):
    """Their rules: not redrawn, not recoloured, not resized. From signin-assets.zip: dark, square, 15 April 2026."""
    import hashlib
    n = post(person(world, "Ann"))
    for path in ("/help/new", f"/help/{n}", "/help/me"):
        page = world.http.get(path).text
        assert page.count('alt="Sign in with Google"') == 1 and 'width="180" height="40"' in page
    assert [hashlib.sha256((help_pages.LOOK / f"google-{x}x.png").read_bytes()).hexdigest()[:12] for x in (1, 2, 4)] == GOOGLE


@pytest.mark.parametrize("raw, links", [
    ("see https://a.test/x?y=1&z=2.", ["https://a.test/x?y=1&amp;z=2"]), ("(http://a.test)", ["http://a.test"]),
    ("https://a.test/wiki_(x)", ["https://a.test/wiki_(x)"]), ("javascript:alert(1)", []), ("HTTPS://a.test", []),
    ("https://bank.test@evil.test/", []), ("https://", []), ("https://[", []), ("ftp://a.test data:text/html,x", []),
    ('https://a.test/"onclick="x', ["https://a.test/"]), ("https://a.test<script>", ["https://a.test"])])
def test_only_honest_addresses_become_links(raw, links):
    out = help_pages.text(raw)
    assert re.findall(r'<a href="([^"]*)" rel="nofollow ugc noopener">\1</a>', out) == links
    assert out.count("<a ") == len(links) and "<script" not in out


@pytest.mark.parametrize("raw, clean", [
    ("a\r\nb\rc\n\n\n\n\nd  \n", "a\nb\nc\n\nd"), ("a\u202eb\u2066c\u200fd", "abcd"), ("a\u200bb\ufeffc\u00add", "abcd"),
    ("a\0b\x1b[31m", "ab[31m"), ("\U0001f469\u200d\U0001f4bb x", "\U0001f469\u200d\U0001f4bb x"), ("a \u200d\u200d b", "a  b"),
    ("a" + "\u0301" * 50, "\u00e1" + "\u0301" * 4), ("a\U000e0041\U000e0101b", "ab"), ("\u0645\u06cc\u200c\u062e", "\u0645\u06cc\u200c\u062e"),
    ("  code\n    more", "code\n    more"), ("a\u2028b", "a\nb"), ("caf\u00e9 \u4f60\u597d", "caf\u00e9 \u4f60\u597d")])
def test_hidden_characters_are_dropped(raw, clean):
    assert help_data.clean_text(raw, 100, lines=True) == clean


def test_texts_have_limits(world):
    ann = person(world, "Ann")
    for fields in ({"title": "ab"}, {"title": "x" * 101}, {"body": ""}, {"body": "x" * 4001}, {"body": "\u200b\u3164 \n"},
                   {"kind": "advert"}, {"kind": ""}):
        r = write(ann, **{**POST, **fields})
        assert r.status_code == 422 and 'role="alert"' in r.text and "<textarea" in r.text
    n = post(ann, body="\u4f60" * 4000)                                     # 12 kB: long, but one text
    assert "\u4f60" * 4000 in world.http.get(f"/help/{n}").text
    r = ann.post("/help/new", content=b"x" * 17_000, headers=HERE)
    assert r.status_code == 413 and "Too large" in r.text and "<h1>" in r.text


# ── yours and not yours ──

def test_people_change_and_delete_their_own_and_nobody_elses(world):
    ann, eve = person(world, "Ann"), person(world, "Eve")
    n = post(ann)
    r = reply(ann, n)
    for path in (f"/help/{n}/edit", f"/help/replies/{r}/edit"):
        assert eve.get(path).status_code == 403 and write(eve, path, **{**POST, "body": "Evil"}).status_code == 403
    for path in (f"/help/{n}/delete", f"/help/replies/{r}/delete"):
        assert press(eve, path).status_code == 403
    page = eve.get(f"/help/{n}").text
    assert "Evil" not in page and "/edit" not in page and "/delete" not in page
    assert write(ann, f"/help/{n}/edit", kind="bug", title="Found it", body="Behind my windows").status_code == 303
    assert write(ann, f"/help/replies/{r}/edit", body="Solved").status_code == 303
    page = eve.get(f"/help/{n}").text
    assert "Found it" in page and "Solved" in page and page.count(", edited") == 2 and ">Bug<" in page
    assert press(ann, f"/help/replies/{r}/delete").status_code == 303 and "Solved" not in eve.get(f"/help/{n}").text
    reply(eve, n)
    assert press(ann, f"/help/{n}/delete").status_code == 303 and eve.get(f"/help/{n}").status_code == 404


@pytest.mark.parametrize("path", ["/help/999", "/help/0", "/help/abc", "/help/" + "9" * 5000, "/help/1/nothing",
                                  "/help/-1", "/help/%00", "/help/\u0661"])
def test_what_is_not_there_is_an_honest_page(world, path):
    r = world.http.get(path)
    assert r.status_code == 404 and "text/html" in r.headers["content-type"] and 'href="/help"' in r.text


def test_replying_to_what_is_gone(world):
    ann = person(world, "Ann")
    r = write(ann, "/help/7/reply", body="Too late")
    assert r.status_code == 404 and "Too late" in r.text
    assert press(ann, "/help/7/metoo", on="1").status_code == press(ann, "/help/7/report").status_code == 404


def test_me_too_counts_once_and_can_be_taken_back(world):
    n, eve = post(person(world, "Ann")), person(world, "Eve")

    def votes():
        found = re.search(r"(\d+) me too", world.http.get(f"/help/{n}").text)
        return int(found[1]) if found else 0
    key = token(eve)
    assert together(*[lambda: press(eve, f"/help/{n}/metoo", csrf=key, on="1")] * 8) == [303] * 8 and votes() == 1
    assert "Not me any more" in eve.get(f"/help/{n}").text
    press(eve, f"/help/{n}/metoo")
    assert votes() == 0
    ann = person(world, sub="google-Ann")
    assert press(ann, f"/help/{n}/metoo", on="1").status_code == 422 and votes() == 0


def test_a_report_is_only_for_the_maker(world):
    ann, eve = person(world, "Ann"), person(world, "Eve")
    n = post(ann)
    r = reply(ann, n)
    for path in (f"/help/{n}/report", f"/help/replies/{r}/report"):
        for _ in range(2):
            assert press(eve, path, reason="Private reason").status_code == 303
    assert press(eve, f"/help/{n}/report", reason="x" * 301).status_code == 422
    for who in (ann, eve, world.http):
        assert "Private reason" not in who.get(f"/help/{n}").text and "eported</span>" not in who.get("/help").text
    with db.connect(world.where) as con:
        assert [x["reply"] for x in con.execute("SELECT reply FROM help_reports ORDER BY id")] == [None, r]


def test_who_is_blocked_can_only_read_and_delete(world):
    ann, eve = person(world, "Ann"), person(world, "Eve")
    n, hers = post(ann), post(eve, title="Spam")
    r = reply(eve, n, "More spam")
    block(world, "Eve")
    assert write(eve, **{**POST, "title": "Again"}).status_code == 403
    assert write(eve, f"/help/{n}/reply", body="Again").status_code == 403
    assert write(eve, f"/help/{hers}/edit", **{**POST, "body": "Again"}).status_code == 403
    assert write(eve, f"/help/replies/{r}/edit", body="Again").status_code == 403
    for path, fields in ((f"/help/{n}/metoo", {"on": "1"}), (f"/help/{n}/report", {}), ("/help/me/name", {"name": "Eva"})):
        assert press(eve, path, **fields).status_code == 403
    assert "write here any more" in eve.get("/help/me").text
    assert re.findall(r'<form method="post" action="([^"]*)"', eve.get(f"/help/{n}").text) == [f"/help/replies/{r}/delete"]
    assert press(eve, f"/help/{hers}/delete").status_code == 303
    assert press(eve, f"/help/replies/{r}/delete").status_code == 303
    block(world, "Eve", False)
    post(eve)


# ── finding things ──

def test_filters_search_and_pages(world, monkeypatch):
    monkeypatch.setattr(help_data, "POSTS_A_DAY", 100)
    ann = person(world, "Ann")
    for i in range(45):
        world.app.state.limiter.hits.clear()
        post(ann, kind=help_data.KINDS[i % 3], title=f"Number {i}", body="100% snake_case" if i == 7 else "text")

    def seen(**query):
        return [int(x) for x in re.findall(r">Number (\d+)</a>", world.http.get("/help", params=query).text)]
    assert seen() == list(range(44, 24, -1)) and seen(page=3) == [4, 3, 2, 1, 0] and seen(page=4) == []
    assert seen(kind="bug") == list(range(44, 0, -3)) and seen(kind="bug", state="done") == []
    assert seen(words="snake 100%") == [7] == seen(words="SNAKE_case") and seen(words="1%0") == []
    assert seen(words="number 12") == [12] and seen(kind="nonsense", page="x") == seen()
    assert "/help?kind=bug&amp;words=e&amp;page=2" not in world.http.get("/help", params={"kind": "bug", "words": "e"}).text
    page = world.http.get("/help", params={"kind": "bug", "state": "open"}).text       # an address from before still works
    assert "Only what is open." in page and "state=" not in re.sub(r'<nav class="choose" aria-label="Pages">.*?</nav>', "", page)
    assert "state=" not in world.http.get("/help").text and "Quick answers" in world.http.get("/help").text
    assert "Nothing found" in world.http.get("/help", params={"words": "zebra"}).text


def test_an_empty_list_asks_for_the_first_post(world):
    page = world.http.get("/help").text
    assert "No posts yet" in page and page.count(">Write a post<") == 1 and "Quick answers" in page
    assert "No ideas yet" in world.http.get("/help?kind=idea").text


def test_many_replies_come_in_pages(world, monkeypatch):
    monkeypatch.setattr(help_data, "REPLIES", 2)
    ann = person(world, "Ann")
    n = post(ann)
    for i in range(5):
        reply(ann, n, f"Reply {i}")
    assert write(ann, f"/help/{n}/reply", body="Last").headers["location"] == f"/help/{n}?page=3#r6"

    def seen(page):
        return re.findall(r">(Reply \d|Last)</div>", world.http.get(f"/help/{n}?page={page}").text)
    assert seen(1) == ["Reply 0", "Reply 1"] and seen(3) == ["Reply 4", "Last"] == seen(99)


# ── limits, also with several copies of the server ──

def test_one_account_and_one_network_can_only_write_so_much(world):
    ann = person(world, "Ann")
    key = token(ann)
    codes = [press(ann, "/help/new", csrf=key, **{**POST, "title": f"Post {i}"}).status_code for i in range(17)]
    assert codes == [303] * 10 + [429] * 7                                  # ten a day, then fifteen a minute
    world.app.state.limiter.hits.clear()
    stranger = world.browser()
    codes = [stranger.post("/help/new", data=POST, headers=HERE).status_code for _ in range(42)]
    assert codes == [401] * 40 + [429] * 2
    world.app.state.limiter.hits.clear()
    world.time += 86401
    post(ann)


def test_a_double_click_posts_once(world):
    ann = person(world, "Ann")
    n = post(ann)
    assert post(ann) == n and reply(ann, n) == reply(ann, n)
    world.time += 601
    assert post(ann) != n


def elsewhere(world, browser):
    other = world.browser()
    other.cookies.set(help.COOKIE, browser.cookies[help.COOKIE], domain="day.test")
    return other


def test_limits_names_and_votes_hold_across_copies():
    with copies(2) as (one, two):
        ann, bob, cat = person(one, "Ann"), person(one, sub="bob"), person(two, sub="cat")
        n, key = post(ann), token(ann)
        both = [ann, elsewhere(two, ann)]
        codes = together(*[lambda b=both[i % 2], i=i: press(b, "/help/new", csrf=key, **{**POST, "title": f"Post {i}"})
                           for i in range(12)])
        assert sorted(codes) == [303] * 9 + [429] * 3
        keys = {bob: token(bob), cat: token(cat)}
        assert sorted(together(*[lambda b=b: press(b, "/help/me/name", csrf=keys[b], name="Zoe") for b in keys])) == [303, 409]
        both = [bob, elsewhere(two, bob)]
        assert together(*[lambda b=both[i % 2]: press(b, f"/help/{n}/metoo", csrf=keys[bob], on="1") for i in range(8)]) == [303] * 8
        assert "1 me too" in two.http.get(f"/help/{n}").text


def test_two_people_with_the_same_first_click_get_one_account_each():
    with copies(2) as worlds:
        signing = []
        for w in worlds:
            browser = w.browser()
            signing.append((w, browser, begin(w, browser)))
        assert together(*[lambda s=s: finish(*s) for s in signing]) == [303, 303]
        with db.connect(worlds[0].where) as con:
            assert con.execute("SELECT count(*) n FROM users").fetchone()["n"] == 1
            assert con.execute("SELECT count(*) n FROM web_sessions").fetchone()["n"] == 2


# ── the account ──

HELP_TABLES = ("web_sessions", "help_people", "help_posts", "help_replies", "help_votes", "help_reports")


def busy_person(world):
    """Ann, who used everything, next to Bob. Also signed in with the app."""
    ann, bob = person(world, "Ann"), person(world, "Bob")
    n = post(bob)
    reply(ann, n, "From Ann")
    press(ann, f"/help/{n}/metoo", on="1")
    press(ann, f"/help/{n}/report", reason="Because")
    reply(bob, post(ann, title="Ann's own"), "From Bob")
    app = world.browser()
    code = sign_in(world, "google-Ann")
    app.headers["Authorization"] = "Bearer " + world.http.post(
        "/auth/token", json={"code": code, "verifier": VERIFIER}).json()["token"]
    app.post("/sync", json={"since": 0, "changes": [item("t1", 1, "x")]})
    return ann, bob, app, n


def left(world, uid):
    with db.connect(world.where) as con:
        return {t for t in HELP_TABLES if con.execute(f"SELECT 1 FROM {t} WHERE user_id = %s", (uid,)).fetchone()}


def test_the_export_has_all_of_it(world):
    ann, _bob, app, n = busy_person(world)
    out = app.get("/me/export").json()
    help_ = out["help"]
    assert help_["person"]["name"] == "Ann" and [p["title"] for p in help_["posts"]] == ["Ann's own"]
    assert [r["body"] for r in help_["replies"]] == ["From Ann"] and help_["me_too"] == [{"post": n}]
    assert help_["reports"][0]["reason"] == "Because" and len(help_["browsers"]) == 1
    same = ann.get("/help/me/export")
    assert same.json() == out and "attachment" in same.headers["content-disposition"]
    assert ann.cookies[help.COOKIE] not in same.text


@pytest.mark.parametrize("where", ["app", "page"])
def test_deleting_the_account_deletes_all_of_it(world, where):
    ann, bob, app, n = busy_person(world)
    uid = account(world, "Ann")
    block(world, "Ann")
    assert left(world, uid) == set(HELP_TABLES)
    if where == "app":
        assert app.delete("/me").json() == {"ok": True}
    else:
        assert press(ann, "/help/me/delete").status_code == 422             # without the tick
        assert press(ann, "/help/me/delete", sure="yes").headers["location"] == "/help?said=gone"
    assert left(world, uid) == set() and app.get("/me").status_code == ann.get("/help/me").status_code == 401
    page = bob.get(f"/help/{n}").text
    assert "From Ann" not in page and "Where did it go?" in page and "Ann" not in bob.get("/help").text
    with db.connect(world.where) as con:
        assert uid not in str(con.execute("SELECT * FROM help_log").fetchall())
        assert con.execute("SELECT count(*) n FROM items").fetchone()["n"] == 0


def test_what_a_deleted_account_was_still_sending_is_refused(world):
    bob = person(world, "Bob")
    for i in range(6):
        ann = person(world, f"Ann {i}")
        n = post(bob, title=f"Post {i}")
        key = token(ann)
        codes = together(lambda: press(ann, "/help/me/delete", csrf=key, sure="yes"),
                         lambda: press(ann, "/help/new", csrf=key, **POST),
                         lambda: press(ann, f"/help/{n}/metoo", csrf=key, on="1"),
                         lambda: press(ann, f"/help/{n}/reply", csrf=key, body="Bye"))
        assert codes[0] == 303 and set(codes) <= {303, 401}, codes
    with db.connect(world.where) as con:
        assert con.execute("SELECT count(*) n FROM users").fetchone()["n"] == 1
        for table in ("help_replies", "help_votes"):
            assert con.execute(f"SELECT count(*) n FROM {table}").fetchone()["n"] == 0


def test_a_database_that_is_away_is_an_honest_page(world):
    n = post(person(world, "Ann"))
    with db.connect(pg.server()) as con:
        name = world.where.rsplit("/", 1)[1]
        con.execute(f"ALTER DATABASE {name} ALLOW_CONNECTIONS false")
        con.execute("SELECT pg_terminate_backend(pid) FROM pg_stat_activity WHERE datname = %s", (name,))
        world.app.state.pool.timeout = 1
        r = world.http.get(f"/help/{n}")
        con.execute(f"ALTER DATABASE {name} ALLOW_CONNECTIONS true")
    assert r.status_code == 503 and "Try again" in r.text and "<h1>" in r.text


# ── the rest stays as it was ──

def test_the_server_of_before_still_runs_on_these_tables(world):
    """While a release goes out. Its statements that name no columns."""
    with db.connect(world.where) as con:
        con.execute("INSERT INTO logins VALUES ('s', 'c', 'a', 1, 'n', 1)")
        con.execute("INSERT INTO users (id, google, nickname, created) VALUES ('u', 'g', 'n', 1)")
        con.execute("INSERT INTO codes VALUES ('c', 'u', 'x', 1)")
        con.execute("INSERT INTO sessions (token, user_id, used) VALUES ('t', 'u', 1)")
        con.execute("INSERT INTO help_people VALUES ('u', 'Ann', 'ann', NULL, 1)")
        con.execute("INSERT INTO help_posts (user_id, kind, title, body, created) VALUES ('u', 'bug', 'x', 'x', 1)")
        con.execute("DELETE FROM users WHERE id = 'u'")                     # its DELETE /me
        assert con.execute("SELECT count(*) n FROM help_posts").fetchone()["n"] == 0


def test_the_app_and_the_pages_sign_in_side_by_side(world):
    browser = world.browser()
    app = world.start(browser)
    app_nonce = world.nonce
    web = begin(world, browser)
    assert finish(world, browser, web).headers["location"] == "/help"
    world.nonce = app_nonce
    r = finish(world, browser, app)
    assert r.status_code == 302 and r.headers["location"].startswith("http://127.0.0.1:4321/?code=")


def test_other_addresses_still_refuse_in_json(world):
    for path, status in (("/nothing", 404), ("/helpful", 404), ("/me", 401)):
        r = world.http.get(path)
        assert r.status_code == status and isinstance(json.loads(r.text)["detail"], str)


def test_the_first_page_and_the_privacy_page_tell_about_it(world):
    privacy = world.http.get("/privacy").text
    assert 'href="/help"' in world.http.get("/").text and "public" in privacy and "cookie" in privacy
    assert privacy.count(f"{NAME} was called Day before.") == 1


def test_the_old_name_is_nowhere_else(world):
    ann = person(world, "Ann")
    n = post(ann, body="Hello")
    for path in ("/", "/privacy", "/help", "/help/new", "/help/me", f"/help/{n}", "/help/0"):
        page = ann.get(path).text
        assert NAME in page and not re.search(r"\bDay\b(?! before)", page), path


def test_the_quick_answers_fit_the_guide_and_the_website():
    root = pathlib.Path(__file__).parent.parent.parent
    text = str(help_pages.ANSWERS)
    heads = {re.sub(r"[^a-z0-9 -]", "", h.lower()).replace(" ", "-")
             for h in re.findall(r"^#+ (.+)$", (root / "docs" / "guide.md").read_text(encoding="utf-8"), re.M)}
    wanted = re.findall(r"guide\.md#([a-z0-9-]+)", text)
    assert wanted and set(wanted) <= heads
    assert 'id="install"' in (root / "site" / "index.html").read_text(encoding="utf-8")
    assert "%APPDATA%\\parasang" in text and "new interface" not in text and "github.io" not in text
