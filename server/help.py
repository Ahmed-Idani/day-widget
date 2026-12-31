"""The public help site, /help: questions, ideas and bugs. Everybody can read, an account can write.

mount() adds it to the server. Nothing here can do more than the person who is signed in:
what the creator of the app does with the posts is in help_admin.py, which this server never loads.

Signing in is the app's sign-in with Google, with the same address to come back to. What comes
out is different: a cookie for these pages (web_sessions). It is no token for the app's API,
and it does not count as one of the ten computers.
"""
import contextlib
import json
import re
import secrets
import urllib.parse

from fastapi import Depends, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from starlette.datastructures import MutableHeaders

from server import NAME, db, google, help_data as data, help_pages as pages
from server.help_pages import Html, join, number, page_number, put, read_form, same, token_for

SESSION_DAYS, LOGIN_SECS = 30, 600
COOKIE, LOGIN_COOKIE = "__Host-day-web", "__Host-day-web-login"
STATE = "web."                              # a sign-in that began here; the app's states have no dot
SAID = {
    "posted": "Posted. Thank you!", "saved": "Saved.", "deleted": "Deleted.",
    "reported": f"Thank you. The creator of {NAME} will look at it.", "out": "You are signed out.",
    "gone": "Your account and everything in it are deleted.",
    "failed": "Signing in did not work. Please try again."}
GET = ("https://parasang.ahmedbuilds.dev/", f"Get {NAME}")


def inside(target):
    """Where to go after signing in: one of our own help pages, whatever the address says."""
    ours = re.fullmatch(r"/help((?:/[A-Za-z0-9_-]+)*)", target)
    return "/help" + (ours[1] if ours else "")


KINDS = {"": "Everything", "question": "Questions", "idea": "Ideas", "bug": "Bugs"}


class Pages:
    """Around the whole server, for /help only: the headers of a page, and refusals people can read."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or not re.match(r"/help(/|$)", scope["path"]):
            return await self.app(scope, receive, send)
        held, parts = None, []

        async def out(message):
            nonlocal held
            if message["type"] == "http.response.start":
                headers = MutableHeaders(scope=message)
                headers.update(pages.FOR_EVER if message["status"] == 200 and scope["path"].startswith("/help/look/")
                               else pages.HEADERS)
                if message["status"] >= 400 and headers.get("content-type", "").startswith("application/json"):
                    held = message
                    return
            elif held:
                parts.append(message.get("body", b""))
                if message.get("more_body"):
                    return
                detail = json.loads(b"".join(parts)).get("detail")
                body = pages.refusal(held["status"], detail if isinstance(detail, str) and detail != "Not Found" else
                                     "There is no such page.", signin=held["status"] == 401, links=[GET]).encode()
                headers = MutableHeaders(scope=held)
                headers["Content-Type"], headers["Content-Length"] = pages.TYPE, str(len(body))
                await send(held)
                message = {"type": "http.response.body", "body": body}
            await send(message)
        await self.app(scope, receive, out)


def mount(app, *, con, url, secret, client, callback, now, ip, who_signed_in, user_for, export, forget):
    """Adds /help to the server. Returns what /auth/callback calls for a sign-in that began here.

    con: the server's own way to the database, for Depends. client: Google's client id, or "" if
    signing in is not set up. The functions are the server's own too:
    who_signed_in(code, nonce), user_for(c, subject), export(user, c), forget(c, id).
    """
    from server.app import clean_name, looks, sha       # here, because app.py imports this file

    limiter = app.state.limiter
    parts = urllib.parse.urlsplit(url)
    origin = f"{parts.scheme}://{parts.netloc}"

    # ── who is it ──
    def viewer(request: Request, c=Depends(con)):
        """Who is signed in in this browser, or None."""
        cookie = request.cookies.get(COOKIE)
        if not cookie:
            return None
        row = c.execute("SELECT s.token, u.id, u.nickname, u.plan, u.created, w.name, w.blocked FROM web_sessions s "
                        "JOIN users u ON u.id = s.user_id LEFT JOIN help_people w ON w.user_id = u.id "
                        "WHERE s.token = %s AND s.created > %s",
                        (sha(cookie), now() - SESSION_DAYS * 86400)).fetchone()
        if row:
            limiter.check(f"web {row['id']}", 120)
            row["csrf"] = token_for(secret, row["token"])
        return row

    def signed_in(user=Depends(viewer)):
        if user is None:
            raise HTTPException(401, "You need to be signed in for this.")
        return user

    async def sent(request: Request):
        return await read_form(request, origin)

    def writer(request: Request, fields=Depends(sent), user=Depends(viewer)):
        """Who sends a form. None if signed out: then a text can be given back instead of lost."""
        limiter.check(f"write {ip(request)}", 40)
        if user:
            if not same(fields.get("csrf", ""), user["csrf"]):
                raise HTTPException(403, "This page was too old, so nothing was changed. Open it again.")
            limiter.check(f"write {user['id']}", 15)
        return user

    def presser(user=Depends(writer)):
        """The same for forms with only a button."""
        return signed_in(user)

    @contextlib.contextmanager
    def acting(c, user, groups=False):
        """Write as `user`, unless they were signed out or deleted at this very moment."""
        with db.writing(c, user["id"], groups):
            if c.execute("SELECT 1 FROM web_sessions WHERE token = %s", (user["token"],)).fetchone() is None:
                raise HTTPException(401, "You are not signed in any more.")
            yield

    def named(c, user, fields):
        """Before the first text: the public name that came with it."""
        if user["name"] is None:
            data.set_name(c, user["id"], clean_name(fields.get("name", "")), looks, now())

    # ── answering ──
    @app.get("/help/look/{name}")
    def look(name: str):
        """The stylesheet, the font and the pictures."""
        return pages.look_file(name)

    def show(title, body, user, status=200, told="", top="", here=False):
        me = ("/help/me", "*Account" if here else "Account")
        return HTMLResponse(pages.frame(
            title, join([pages.said(SAID.get(told, "")), body]), [GET, me if user else ("/help/signin", "Sign in")],
            top=top, foot=Html('Posts here are public. <a href="/privacy">Privacy</a>')), status)

    def go(where, told=""):
        path, hash_, spot = where.partition("#")
        return RedirectResponse(pages.address(path, said=told) + hash_ + spot, 303)

    def public(user):
        """Said to who writes: everybody can read it, and with which name."""
        if user is None:
            return Html("")
        return put('<p class="say"><b>This is public.</b> Everybody can read it, with the name {name}</p>', name=put(
            '<b>{n}</b>. <a href="/help/me">Change</a>', n=pages.person(user["name"])) if user["name"] else "you choose here.")

    def ask_name(user, fields):
        if user is None or user["name"]:
            return Html("")
        return pages.field_line("name", "Your public name", fields.get("name", ""), 24, least=2, hint=(
            "2 to 24 letters. Your real name is not needed, and your group nickname stays private"))

    def writing(user, title, to, fields, button, post=False, message="", status=200):
        """The page to write on: a post, a reply, or a change to one."""
        if user is None:
            message = "You are not signed in any more. Copy your text, sign in, and paste it again."
        body = join([
            put("<h1>{t}</h1>", t=title), pages.wrong(message),
            pages.google("/help/signin") if user is None else "",
            public(user) if post else "",
            pages.form(to, user["csrf"] if user else "", join([
                join([pages.field_kind(fields.get("kind")),
                      pages.field_line("title", "Title", fields.get("title", ""), least=3, hint="in one line")])
                if post else "", pages.field_text("body", "Your text", fields.get("body", "")), ask_name(user, fields),
            ]), button, long=True)])
        return show(title, body, user, status)

    # ── reading ──
    @app.get("/help")
    def index(kind: str = "", state: str = "", words: str = "", page: str = "", said: str = "",
              user=Depends(viewer), c=Depends(con)):
        kind, state = kind if kind in data.KINDS else "", state if state in data.STATES else ""
        words, at = words.replace("\0", "")[:80].strip(), page_number(page)
        rows, more = data.posts(c, at, kind=kind, state=state, words=words)
        ask = Html('<a class="button" href="/help/new">Write a post</a>') if rows else Html("")
        return show(f"{NAME}: help", join([
            put('<div class="head"><h1>Help</h1>{ask}</div><div class="find">{kinds}{search}</div>', ask=ask, kinds=pages.choose(
                "What", [(pages.address("/help", kind=k, words=words), text, k == kind) for k, text in KINDS.items()]),
                search=pages.search("/help", words, kind=kind)),
            # nothing here leads to a state, but an address with one works
            put('<p class="say">Only what is {state}. <a href="{to}">Show the others too</a></p>', to=pages.address(
                "/help", kind=kind, words=words), state=pages.STATE[state].lower()) if state else "",
            pages.post_list(rows, "/help/{}".format) if rows else nothing(kind, bool(words or state or at > 1)),
            pages.turn("/help", at, more, kind=kind, state=state, words=words),
            "" if kind or state or words or at > 1 else pages.ANSWERS]), user, told=said)

    def nothing(kind, asked):
        """Instead of an empty list. asked: for more than a kind."""
        if asked:
            return pages.one("Nothing found", "There is no post like that.", ("/help", "All posts"), title="h2")
        return pages.one(f"No {KINDS[kind].lower() if kind else 'posts'} yet", "You can be the first.",
                         ("/help/new", "Write a post"), title="h2")

    @app.get("/help/new")
    def new(user=Depends(viewer)):
        if user is None:
            return show("Sign in to write", pages.one(
                "Sign in to write", "Come and sit with us. Reading works without an account, only writing needs one. "
                f"{NAME} gets neither your email nor your name from Google.",
                pages.google("/help/signin?next=/help/new")), user, top="quiet")
        return writing(user, "Write a post", "/help/new", {}, "Post it", post=True)

    @app.post("/help/new")
    def add(fields=Depends(sent), user=Depends(writer), c=Depends(con)):
        def again(e=None):
            return writing(user, "Write a post", "/help/new", fields, "Post it", True,
                           *((e.detail, e.status_code) if e else ("", 401)))
        if user is None:
            return again()
        try:
            with acting(c, user):
                named(c, user, fields)
                made = data.add_post(c, user["id"], fields.get("kind", ""), fields.get("title", ""),
                                     fields.get("body", ""), now())
        except HTTPException as e:
            return again(e)
        return go(f"/help/{made}", "posted")

    # ── signing in and out ──
    @app.get("/help/signin")
    def signin(request: Request, next: str = "/help", user=Depends(viewer), c=Depends(con)):
        limiter.check(f"auth {ip(request)}", 20)
        if user:
            return RedirectResponse(inside(next), 303)
        if not client:
            raise HTTPException(503, "Signing in is not set up on this server yet. You can still read everything.")
        state, nonce = STATE + secrets.token_urlsafe(32), secrets.token_urlsafe(24)
        with db.writing(c):
            c.execute("DELETE FROM web_logins WHERE created < %s", (now() - LOGIN_SECS,))
            c.execute("INSERT INTO web_logins (state, nonce, next, created) VALUES (%s, %s, %s, %s)",
                      (sha(state), nonce, inside(next), now()))
        response = RedirectResponse(google.authorize_url(client, callback, state, nonce), 303)
        cookie(response, LOGIN_COOKIE, state, LOGIN_SECS)
        return response

    def cookie(response, name, value, secs):
        response.set_cookie(name, value, max_age=secs, secure=True, httponly=True, samesite="lax", path="/")

    def finish(request, state, code, c):
        """Back from Google. Its own little answer for everything that goes wrong: try again."""
        failed = go("/help", "failed")
        cookie(failed, LOGIN_COOKIE, "", 0)
        login = c.execute("DELETE FROM web_logins WHERE state = %s RETURNING *", (sha(state),)).fetchone()
        if login is None or login["created"] < now() - LOGIN_SECS \
                or not same(request.cookies.get(LOGIN_COOKIE, ""), state):
            return failed
        try:
            subject = who_signed_in(code, login["nonce"])
        except google.SignInError:
            return failed
        if subject is None:                             # too many at once
            return failed
        token = secrets.token_urlsafe(32)
        with db.writing(c):
            uid = user_for(c, subject)
            c.execute("DELETE FROM web_sessions WHERE created <= %s OR token = %s",
                      (now() - SESSION_DAYS * 86400, sha(request.cookies.get(COOKIE, ""))))
            c.execute("INSERT INTO web_sessions (token, user_id, created) VALUES (%s, %s, %s)", (sha(token), uid, now()))
            c.execute("DELETE FROM web_sessions WHERE user_id = %s AND token NOT IN (SELECT token FROM web_sessions "
                      "WHERE user_id = %s ORDER BY created DESC, token = %s DESC LIMIT 10)", (uid, uid, sha(token)))
        response = go(inside(login["next"]))
        cookie(response, LOGIN_COOKIE, "", 0)
        cookie(response, COOKIE, token, SESSION_DAYS * 86400)
        return response

    @app.post("/help/signout")
    def signout(user=Depends(presser), c=Depends(con)):
        c.execute("DELETE FROM web_sessions WHERE token = %s", (user["token"],))
        response = go("/help", "out")
        cookie(response, COOKIE, "", 0)
        return response

    # ── your account ──
    @app.get("/help/me")
    def account(page: str = "", said: str = "", user=Depends(signed_in), c=Depends(con)):
        return account_page(user, c, page, said)

    def account_page(user, c, page="", told="", message="", typed=None, status=200):
        at = page_number(page)
        rows, more = data.posts(c, at, writer=user["id"])
        name = typed if typed is not None else user["name"] or ""
        body = join([
            Html('<div class="account"><h1>Your account</h1>'), pages.wrong(message),
            pages.wrong("This account can't write here any more. You can still read, and delete what you wrote.")
            if user["blocked"] is not None else "",
            pages.form("/help/me/name", user["csrf"], pages.field_line(
                "name", "Your public name", name, 24, least=2,
                hint="Shown with everything you write here, also with what you wrote before"), "Save the name"),
            Html('<p class="soft small">Your group nickname is something else. It is never shown here.</p>'),
            Html("<h2>Your posts</h2>"), pages.post_list(rows, "/help/{}".format) if rows else
            Html('<p class="soft">Nothing yet.</p>'), pages.turn("/help/me", at, more),
            Html('<h2>Your data</h2><p><a href="/help/me/export">Download everything</a> that this server has '
                 "about you.</p>"),
            pages.form("/help/signout", user["csrf"], Html(""), "Sign out", "quiet"),
            Html("<h2>Delete</h2>"),
            pages.form("/help/me/delete", user["csrf"], Html(
                '<label class="check"><input type="checkbox" name="sure" value="yes" required><span>Delete my account, and with '
                "it at once: my posts here with the replies under them, my replies, my groups, my time in them, and my "
                "synced tasks. What is on my computer stays.</span></label>"), "Delete my account", "danger"),
            Html("</div>")])
        return show("Your account", body, user, status, told, here=True)

    @app.post("/help/me/name")
    def rename(fields=Depends(sent), user=Depends(presser), c=Depends(con)):
        typed = fields.get("name", "")
        try:
            with acting(c, user):
                data.set_name(c, user["id"], clean_name(typed), looks, now())
        except HTTPException as e:
            return account_page(user, c, message=e.detail, typed=typed, status=e.status_code)
        return go("/help/me", "saved")

    @app.get("/help/me/export")
    def download(user=Depends(signed_in), c=Depends(con)):
        response = export(user, c)                      # the same as for the app, with the same limits
        response.headers["Content-Disposition"] = 'attachment; filename="day-account.json"'
        return response

    @app.post("/help/me/delete")
    def delete_account(fields=Depends(sent), user=Depends(presser), c=Depends(con)):
        if fields.get("sure") != "yes":
            return account_page(user, c, message="Tick the box first, if you are sure.", status=422)
        with acting(c, user, groups=True):
            forget(c, user["id"])
        response = go("/help", "gone")
        cookie(response, COOKIE, "", 0)
        return response

    # ── one post ──
    @app.get("/help/{post}")
    def one(post: str, page: str = "", said: str = "", user=Depends(viewer), c=Depends(con)):
        p = data.post(c, number(post))
        here, last = f"/help/{p['id']}", data.pages_of(p["replies"])
        at = min(page_number(page), last)
        rows = data.replies(c, p["id"], at)
        return show(p["title"], join([
            put('<article><h1 dir="auto">{title}</h1><p>{tags}</p><p class="soft small">{told}</p>'
                "{text}{buttons}</article>", title=p["title"], tags=pages.tags(p), told=pages.told(p),
                text=pages.text(p["body"]), buttons=own_or_other(
                    user, p, here, user and data.voted(c, user["id"], p["id"]))),
            put('<h2 id="replies">{n}</h2>', n=pages.many(p["replies"], "reply", "replies")),
            join(one_reply(r, user) for r in rows),
            pages.turn(here, at, at < last, "Earlier replies", "Later replies"),
            reply_form(user, here)]), user, told=said)

    def one_reply(r, user):
        return put('<section class="card{maker}" id="r{id}"><p class="soft small">{name} · {when}</p>{text}{buttons}</section>',
                   maker=" maker" if r["maker"] else "", id=r["id"],
                   name=pages.CREATOR if r["maker"] else pages.person(r["name"]), when=pages.written(r),
                   text=pages.text(r["body"]), buttons=own_or_other(user, r, f"/help/replies/{r['id']}"))

    def own_or_other(user, row, at, voted=None):
        """The buttons under a post or a reply. voted: None under a reply."""
        if user is None or row.get("maker"):
            return Html("")
        if row["user_id"] == user["id"]:
            sure = "Yes, delete it" if voted is None else "Yes, delete it with all its replies"
            change = put('<a href="{at}/edit">Change</a>', at=at) if user["blocked"] is None else Html("")
            return put('<div class="row">{change}<details><summary>Delete</summary>{form}</details></div>', change=change,
                       form=pages.form(f"{at}/delete", user["csrf"], Html(""), sure, "danger"))
        if user["blocked"] is not None:
            return Html("")
        return put('<div class="row">{vote}<details><summary>Report</summary>{form}</details></div>',
                   vote=Html("") if voted is None else pages.form(
                       f"{at}/metoo", user["csrf"], pages.hidden("on", "" if voted else "1"),
                       "Not me any more" if voted else "Me too", "quiet"),
                   form=pages.form(f"{at}/report", user["csrf"], pages.field_line(
                       "reason", "What is wrong with it?", longest=data.REASON, must=False,
                       spot=f"-{row['id']}" if voted is None else "", hint=f"Only the creator of {NAME} reads this"), "Report it", "quiet"))

    def reply_form(user, here):
        if user is None:
            return put('<div class="say"><p>To reply, or to say "me too", sign in first.</p>{button}</div>',
                       button=pages.google(f"/help/signin?next={here}"))
        if user["blocked"] is not None:
            return Html("")
        return pages.form(f"{here}/reply", user["csrf"], join([
            pages.field_text("body", "Your reply", short=True), ask_name(user, {}), public(user)]), "Reply", long=True)

    @app.post("/help/{post}/reply")
    def answer(post: str, fields=Depends(sent), user=Depends(writer), c=Depends(con)):
        post = number(post)

        def again(e=None):
            return writing(user, "Reply", f"/help/{post}/reply", fields, "Reply", False,
                           *((e.detail, e.status_code) if e else ("", 401)))
        if user is None:
            return again()
        try:
            with acting(c, user):
                named(c, user, fields)
                made = data.add_reply(c, user["id"], post, fields.get("body", ""), now())
        except HTTPException as e:
            return again(e)
        last = data.pages_of(data.post(c, post)["replies"])
        return go(pages.address(f"/help/{post}", page=last if last > 1 else "") + f"#r{made}")

    @app.post("/help/{post}/metoo")
    def me_too(post: str, fields=Depends(sent), user=Depends(presser), c=Depends(con)):
        post = number(post)
        with acting(c, user):
            data.vote(c, user["id"], post, bool(fields.get("on")))
        return go(f"/help/{post}")

    @app.post("/help/{post}/report")
    def report(post: str, fields=Depends(sent), user=Depends(presser), c=Depends(con)):
        post = number(post)
        with acting(c, user):
            data.report(c, user["id"], post, None, fields.get("reason", ""), now())
        return go(f"/help/{post}", "reported")

    @app.get("/help/{post}/edit")
    def edit(post: str, user=Depends(signed_in), c=Depends(con)):
        p = data.mine(data.post(c, number(post)), user["id"])
        return writing(user, "Change your post", f"/help/{p['id']}/edit", p, "Save", post=True)

    @app.post("/help/{post}/edit")
    def save(post: str, fields=Depends(sent), user=Depends(writer), c=Depends(con)):
        post = number(post)
        try:
            with acting(c, signed_in(user)):
                data.change_post(c, user["id"], post, fields.get("kind", ""), fields.get("title", ""),
                                 fields.get("body", ""), now())
        except HTTPException as e:
            return writing(user, "Change your post", f"/help/{post}/edit", fields, "Save", True,
                           e.detail, e.status_code)
        return go(f"/help/{post}", "saved")

    @app.post("/help/{post}/delete")
    def delete(post: str, user=Depends(presser), c=Depends(con)):
        with acting(c, user):
            data.drop_post(c, user["id"], number(post))
        return go("/help", "deleted")

    # ── one reply ──
    @app.get("/help/replies/{reply}/edit")
    def edit_reply(reply: str, user=Depends(signed_in), c=Depends(con)):
        r = data.mine(data.reply(c, number(reply, "reply")), user["id"])
        return writing(user, "Change your reply", f"/help/replies/{r['id']}/edit", r, "Save")

    @app.post("/help/replies/{reply}/edit")
    def save_reply(reply: str, fields=Depends(sent), user=Depends(writer), c=Depends(con)):
        reply = number(reply, "reply")
        try:
            with acting(c, signed_in(user)):
                data.change_reply(c, user["id"], reply, fields.get("body", ""), now())
        except HTTPException as e:
            return writing(user, "Change your reply", f"/help/replies/{reply}/edit", fields, "Save", False,
                           e.detail, e.status_code)
        return go(f"/help/{data.reply(c, reply)['post']}", "saved")

    @app.post("/help/replies/{reply}/delete")
    def delete_reply(reply: str, user=Depends(presser), c=Depends(con)):
        reply = number(reply, "reply")
        with acting(c, user):
            post = data.reply(c, reply)["post"]
            data.drop_reply(c, user["id"], reply)
        return go(f"/help/{post}", "deleted")

    @app.post("/help/replies/{reply}/report")
    def report_reply(reply: str, fields=Depends(sent), user=Depends(presser), c=Depends(con)):
        reply = number(reply, "reply")
        with acting(c, user):
            post = data.reply(c, reply)["post"]
            data.report(c, user["id"], post, reply, fields.get("reason", ""), now())
        return go(f"/help/{post}", "reported")

    app.add_middleware(Pages)
    return finish
