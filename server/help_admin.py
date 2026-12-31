"""The help site for the creator of the app: pages and JSON for the private control panel.

The public server never loads this. The panel adds it with one line:

    panel.include_router(help_admin.router(who, pool, url="https://panel.example", secret=…))

who(request) answers "who is this": a short name for the log, or None. It is the panel's job
to check that properly (a signed token; never a header that anybody can send), and to give no
email here. Without `who`, and whenever it answers None, every address refuses.

pool: connections as the role of panel/access.sql. url: the panel's own address, because
forms and changes are taken from there only. secret: 32 characters or more, for the forms.
overview: the panel's first page. links: what is at the top, as for help_pages.frame. The look (the folder look/) is served from here too, and the
panel can use it for its own pages: help_pages.frame(..., at="/help", panel=True).
"""
import time
import urllib.parse

import psycopg
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse
from fastapi.routing import APIRoute
from pydantic import BaseModel, ConfigDict, Field

from server import NAME, help_data as data, help_pages as pages
from server.help_pages import Html, join, number, page_number, put, read_form, same, token_for

SAID = {"state": "The state is changed.", "deleted": "Deleted.", "answered": "Your answer is public now.",
        "cleared": "The reports are cleared.", "blocked": "This account can't write any more.",
        "unblocked": "This account can write again."}


DESK = f"{NAME}: panel"
LISTS = {"reported": "Reported", **pages.STATE, "all": "All"}
FIRST = "open"
BACK = '<p><a href="{at}">All posts</a></p>'


class StateIn(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    state: str = Field(max_length=20)


class AnswerIn(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    text: str = Field(max_length=20_000)
    state: str | None = Field(None, max_length=20)


def router(who=None, pool=None, *, url="", secret="", at="/help", public="", overview="/", links=(), clock=time.time):
    """at: where the panel wants it. public: address of the public site, for links to it."""
    if who and len(secret) < 32:
        raise RuntimeError("the secret for the forms is too short")
    parts, public = urllib.parse.urlsplit(url), public.rstrip("/")
    origin = f"{parts.scheme}://{parts.netloc}"

    class Answer(APIRoute):
        """Refusals people (or programs) can read, and the strict headers, whatever the panel around does."""

        def get_route_handler(self):
            inner = super().get_route_handler()

            async def handler(request):
                try:
                    response = await inner(request)
                except HTTPException as e:
                    response = self.no(e.status_code, e.detail)
                except (RequestValidationError, psycopg.DataError):
                    response = self.no(422, "That can't be read.")
                except psycopg.OperationalError:
                    response = self.no(503, "The database is busy. Try again.")
                for name, value in pages.HEADERS.items():       # look/ has some of its own
                    response.headers.setdefault(name, value)
                return response
            return handler

        def no(self, status, detail):
            if self.path.startswith(f"{at}/api/"):
                return JSONResponse({"detail": detail}, status)
            return HTMLResponse(pages.refusal(status, detail, at=at, name=DESK, panel=True), status)

    def admin(request: Request):
        """The name of who asks. On every request, before anything else."""
        name = who(request) if who else None
        if not isinstance(name, str) or not name:
            raise HTTPException(403, f"This is only for the creator of {NAME}.")
        return name[:60]

    def changer(request: Request, name=Depends(admin)):
        """For JSON: changes come from the panel's own pages only."""
        if request.headers.get("origin") != origin:
            raise HTTPException(403, "This was not sent from the panel, so nothing was changed.")
        return name

    async def sent(request: Request, _name=Depends(admin)):
        return await read_form(request, origin)

    def writer(fields=Depends(sent), name=Depends(admin)):
        """For forms: also with the token of the form."""
        if not same(fields.get("csrf", ""), csrf(name)):
            raise HTTPException(403, "This page was too old, so nothing was changed. Open it again.")
        return name

    def csrf(name):
        return token_for(secret, f"panel:{name}")

    def con():
        with pool.connection() as c:
            yield c

    def now():
        return int(clock())

    routes = APIRouter(prefix=at, route_class=Answer, dependencies=[Depends(admin)])

    # ── JSON ──
    def post_json(p):
        return {"id": p["id"], "kind": p["kind"], "title": p["title"], "text": p["body"], "state": p["state"],
                "created": p["created"], "changed": p["changed"], "account": p["user_id"], "name": p["name"],
                "blocked": p["blocked"] is not None, "replies": p["replies"], "me_too": p["votes"], "reports": p["reports"]}

    def reply_json(r):
        return {"id": r["id"], "text": r["body"], "created": r["created"], "changed": r["changed"], "maker": r["maker"],
                "account": r["user_id"], "name": r["name"], "blocked": r["blocked"] is not None, "reports": r["reports"]}

    @routes.get("/api/counts")
    def counts(c=Depends(con)):
        return data.counts(c)

    @routes.get("/api/posts")
    def posts(kind: str = "", state: str = "", words: str = "", reported: bool = False, page: str = "1", c=Depends(con)):
        for value, allowed in ((kind, data.KINDS), (state, data.STATES)):
            if value:
                data.one_of(value, allowed)
        rows, more = data.posts(c, page_number(page), kind=kind, state=state, words=words[:80], reported=reported)
        return {"posts": [post_json(p) for p in rows], "page": page_number(page), "more": more}

    @routes.get("/api/posts/{post}")
    def one(post: str, page: str = "1", c=Depends(con)):
        p, at_page = data.post(c, number(post)), page_number(page)
        return {**post_json(p), "answers": [reply_json(r) for r in data.replies(c, p["id"], at_page)],
                "page": at_page, "pages": data.pages_of(p["replies"]),
                "reported": [dict(r) for r in data.reports(c, p["id"])]}

    @routes.patch("/api/posts/{post}")
    def change(post: str, body: StateIn, name=Depends(changer), c=Depends(con)):
        data.set_state(c, name, number(post), body.state, now())
        return {"ok": True}

    @routes.delete("/api/posts/{post}")
    def delete(post: str, name=Depends(changer), c=Depends(con)):
        data.delete_post(c, name, number(post), now())
        return {"ok": True}

    @routes.post("/api/posts/{post}/answers")
    def answer(post: str, body: AnswerIn, name=Depends(changer), c=Depends(con)):
        return {"id": data.answer(c, name, number(post), body.text, now(), body.state)}

    @routes.delete("/api/posts/{post}/reports")
    def clear(post: str, name=Depends(changer), c=Depends(con)):
        data.clear_reports(c, name, number(post), now())
        return {"ok": True}

    @routes.delete("/api/replies/{reply}")
    def delete_reply(reply: str, name=Depends(changer), c=Depends(con)):
        data.delete_reply(c, name, number(reply, "reply"), now())
        return {"ok": True}

    @routes.get("/api/blocked")
    def blocked(c=Depends(con)):
        return [{"account": r["user_id"], "name": r["name"], "since": r["blocked"]} for r in data.blocked(c)]

    @routes.put("/api/blocked/{account}")
    def block(account: str, name=Depends(changer), c=Depends(con)):
        data.block(c, name, account, True, now())
        return {"ok": True}

    @routes.delete("/api/blocked/{account}")
    def unblock(account: str, name=Depends(changer), c=Depends(con)):
        data.block(c, name, account, False, now())
        return {"ok": True}

    @routes.get("/api/log")
    def log(page: str = "1", c=Depends(con)):
        return [{"id": r["id"], "who": r["who"], "what": r["what"], "post": r["post"], "reply": r["reply"],
                 "account": r["person"], "name": r["name"], "when": r["created"]} for r in data.log(c, page_number(page))]

    # ── pages ──
    @routes.get("/look/{name}")
    def look(name: str):
        return pages.look_file(name)

    def show(title, body, status=200, told=""):
        return HTMLResponse(pages.frame(title, join([pages.said(SAID.get(told, "")), body]), [
            *(links or [(overview, "Overview"), (at, "*Help posts")])], at=at, home=overview, name=DESK, top="town", panel=True,
            foot=Html("Only you see this page.")), status)

    def go(where, told="", **query):
        target = (where or "").replace("\\", "/")
        parsed = urllib.parse.urlparse(target)
        if parsed.scheme or parsed.netloc or not target.startswith("/"):
            target = at
        location = pages.address(target, **query, said=told).replace("\\", "/")
        checked = urllib.parse.urlparse(location)
        if checked.scheme or checked.netloc or not location.startswith("/"):
            location = pages.address(at, said=told)
        return RedirectResponse(location, 303)

    def chosen(show: str = "", kind: str = "", words: str = ""):
        """Which list. Every address of a page carries it, so it is still there after a click."""
        return {"show": show if show in LISTS and show != FIRST else "", "kind": kind if kind in data.KINDS else "",
                "words": words.replace("\0", "")[:80].strip()}

    def listed(c, view, page=1, opened=None):
        """The posts to choose from: a page of its own, or next to the open one."""
        now_at, words, kind = view["show"] or FIRST, view["words"], view["kind"]
        rows, more = data.posts(c, page, kind=kind, words=words, reported=now_at == "reported",
                                state=now_at if now_at in data.STATES else "")
        n = data.counts(c)
        tag = Html("h2" if opened else "h1")
        return put('<section aria-label="Posts"><{tag}>{title}</{tag}>{lists}{search}{posts}{turn}<nav class="row" '
                   'aria-label="More"><a href="{at}/blocked">Blocked accounts</a><a href="{at}/log">What was done here</a></nav>'
                   '</section>', tag=tag, title=LISTS[now_at], at=at, lists=pages.choose("Which posts", [
                       (pages.address(at, **{**view, "show": key if key != FIRST else ""}),
                        f"{text} {n[key]}" if key in n else text, key == now_at) for key, text in LISTS.items()]),
                   search=pages.search(at, words, show=view["show"], kind=kind),
                   posts=pages.post_list(rows, lambda post: pages.address(f"{at}/posts/{post}", **view), True, opened)
                   if rows else Html('<p class="soft">Nothing here.</p>'), turn=pages.turn(at, page, more, **view))

    @routes.get("")
    def index(page: str = "", said: str = "", view=Depends(chosen), c=Depends(con)):
        return show("Help posts", put('<div class="desk">{posts}</div>', posts=listed(c, view, page_number(page))), told=said)

    @routes.get("/posts/{post}")
    def show_post(post: str, page: str = "", said: str = "", view=Depends(chosen), name=Depends(admin), c=Depends(con)):
        return post_page(c, name, number(post), view, page_number(page), said)

    def post_page(c, name, post, view, page=1, told="", message="", text="", status=200):
        p, key = data.post(c, post), csrf(name)
        here, last = f"{at}/posts/{post}", data.pages_of(p["replies"])
        page = min(page, last)
        about = data.reports(c, post)

        def to(path):
            return pages.address(path, **view)
        after = "answered" if p["state"] == "open" and p["kind"] == "question" else p["state"]
        choices = join(put('<option value="{s}"{on}>{t}</option>', s=s, t=t, on=Html(" selected") if s == after else Html(""))
                       for s, t in pages.STATE.items())
        other = "open" if p["state"] == "done" else "done"
        return show(p["title"], put(
            '<div class="desk opened">{posts}<div><a class="back" href="{back}">All posts</a>{wrong}{article}{reports}'
            '<h2 id="replies">{n}</h2>{replies}{turn}{answer}{whole}</div></div>', posts=listed(c, view, opened=post),
            back=to(at), wrong=pages.wrong(message),
            article=put('<article><h1 dir="auto">{title}</h1><p>{tags}</p><p class="soft small">{told}</p>{text}</article>',
                        title=p["title"], tags=pages.tags(p), text=pages.text(p["body"]), told=pages.told(p, put(
                            ' · <a href="{to}">public page</a>', to=f"{public}/help/{post}") if public else Html(""))),
            reports=put('<section class="say wrong"><h3>Reported {n}</h3><ul>{rows}</ul>{form}</section>',
                        n="once" if len(about) == 1 else f"{len(about)} times", rows=join(map(reported, about)),
                        form=pages.form(to(f"{here}/reports"), key, Html(""), "It is fine, clear it", "quiet"))
            if about else Html(""), n=pages.many(p["replies"], "reply", "replies"),
            replies=join(put(
                '<section class="card{maker}" id="r{id}"><p class="soft small">{name} · {when}</p>{text}'
                '<div class="row">{delete}{block}</div></section>', maker=" maker" if r["maker"] else "", id=r["id"],
                name=pages.CREATOR if r["maker"] else pages.person(r["name"]), when=pages.written(r), text=pages.text(r["body"]),
                delete=sure(to(f"{at}/replies/{r['id']}/delete"), key, "Delete", "Yes, delete this reply"),
                block=Html("") if r["maker"] else block_form(r, key, post, view)) for r in data.replies(c, post, page)),
            turn=pages.turn(here, page, page < last, "Earlier replies", "Later replies", **view),
            answer=pages.form(to(f"{here}/answer"), key, join([
                pages.field_text("body", f"Answer as the creator of {NAME}", text, short=True),
                put('<div class="finish"><div><label for="state">Then the post is</label><select id="state" name="state">{c}'
                    "</select></div>", c=choices)]), "Answer", long=True, end=Html("</div>")),
            whole=put('<div class="row whole">{state}{delete}{block}</div>', state=pages.form(
                to(f"{here}/state"), key, pages.hidden("state", other), f"Set to {other}", "quiet"),
                delete=sure(to(f"{here}/delete"), key, "Delete the post", "Yes, delete it" + (
                    f" with its {pages.many(p['replies'], 'reply', 'replies')}" if p["replies"] else "")),
                block=block_form(p, key, post, view))), status, told)

    def reported(r):
        return put('<li>{what}{reason} <span class="soft small">{when}</span></li>', when=pages.day(r["created"]),
                   what=put('<a href="#r{id}">A reply</a>: ', id=r["reply"]) if r["reply"] else Html(""),
                   reason=put("<bdi>\u201c{r}\u201d</bdi>", r=r["reason"]) if r["reason"] else "no reason given")

    def sure(to, key, what, yes, fields=Html("")):
        """Asks before it does something."""
        return put("<details><summary>{what}</summary>{form}</details>", what=what,
                   form=pages.form(to, key, fields, yes, "danger"))

    def block_form(row, key, post, view):
        """For who wrote this. post: where to go on after it."""
        to = pages.address(f"{at}/blocked/{urllib.parse.quote(row['user_id'], safe='')}", **view)
        if row["blocked"] is not None:
            return pages.form(to, key, pages.hidden("post", post), join(["Unblock ", pages.person(row["name"])]), "quiet")
        return sure(to, key, join(["Block ", pages.person(row["name"])]), "Yes, block this account",
                    join([pages.hidden("on", "1"), pages.hidden("post", post)]))

    @routes.post("/posts/{post}/state")
    def set_state(post: str, fields=Depends(sent), view=Depends(chosen), name=Depends(writer), c=Depends(con)):
        data.set_state(c, name, number(post), fields.get("state", ""), now())
        return go(f"{at}/posts/{number(post)}", "state", **view)

    @routes.post("/posts/{post}/delete")
    def drop(post: str, view=Depends(chosen), name=Depends(writer), c=Depends(con)):
        data.delete_post(c, name, number(post), now())
        return go(at, "deleted", **view)

    @routes.post("/posts/{post}/reports")
    def clear_them(post: str, view=Depends(chosen), name=Depends(writer), c=Depends(con)):
        data.clear_reports(c, name, number(post), now())
        return go(f"{at}/posts/{number(post)}", "cleared", **view)

    @routes.post("/posts/{post}/answer")
    def add(post: str, fields=Depends(sent), view=Depends(chosen), name=Depends(writer), c=Depends(con)):
        text = fields.get("body", "")
        try:
            data.answer(c, name, number(post), text, now(), fields.get("state"))
        except HTTPException as e:
            if e.status_code == 404:
                raise
            return post_page(c, name, number(post), view, message=e.detail, text=text, status=e.status_code)
        last = data.pages_of(data.post(c, number(post))["replies"])
        return go(f"{at}/posts/{number(post)}", "answered", **view, page=last if last > 1 else "")

    @routes.post("/replies/{reply}/delete")
    def drop_reply(reply: str, view=Depends(chosen), name=Depends(writer), c=Depends(con)):
        return go(f"{at}/posts/{data.delete_reply(c, name, number(reply, 'reply'), now())}", "deleted", **view)

    @routes.get("/blocked")
    def blocked_page(said: str = "", name=Depends(admin), c=Depends(con)):
        rows = data.blocked(c)
        return show("Blocked accounts", join([put(BACK, at=at), Html("<h1>Blocked accounts</h1>"), put(
            "<table><tr><th>Name</th><th>Since</th><th></th></tr>{rows}</table>", rows=join(put(
                "<tr><td>{name}</td><td>{since}</td><td>{form}</td></tr>", name=pages.person(r["name"]),
                since=pages.day(r["blocked"]), form=pages.form(
                    f"{at}/blocked/{urllib.parse.quote(r['user_id'], safe='')}", csrf(name),
                    pages.hidden("on", ""), "Unblock", "quiet"))
                for r in rows)) if rows else Html('<p class="soft">Nobody is blocked.</p>')]), told=said)

    @routes.post("/blocked/{account}")
    def set_blocked(account: str, fields=Depends(sent), view=Depends(chosen), name=Depends(writer), c=Depends(con)):
        on = bool(fields.get("on"))
        data.block(c, name, account, on, now())
        back = f"{at}/posts/{number(fields['post'])}" if fields.get("post") else f"{at}/blocked"
        return go(back, "blocked" if on else "unblocked", **(view if fields.get("post") else {}))

    @routes.get("/log")
    def log_page(page: str = "", c=Depends(con)):
        here = page_number(page)
        rows = data.log(c, here, 101)
        return show("What was done here", join([put(BACK, at=at), Html("<h1>What was done here</h1>"), put(
            "<table><tr><th>When</th><th>Who</th><th>What</th><th>Where</th></tr>{rows}</table>", rows=join(put(
                "<tr><td>{when}</td><td>{who}</td><td>{what}</td><td>{where}</td></tr>", when=pages.day(r["created"]),
                who=r["who"], what=r["what"], where=where(r)) for r in rows[:100])) if rows else
            Html('<p class="soft">Nothing yet.</p>'), pages.turn(f"{at}/log", here, len(rows) > 100)]))

    def where(r):
        if r["post"]:
            return f"post {r['post']}" + (f", reply {r['reply']}" if r["reply"] else "")
        return pages.person(r["name"]) if r["name"] else "an account that is deleted"

    return routes
