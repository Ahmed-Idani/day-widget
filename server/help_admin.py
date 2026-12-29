"""The help site for the maker of Day: pages and JSON for the private control panel.

The public server never loads this. The panel adds it with one line:

    panel.include_router(help_admin.router(who, pool, url="https://panel.example", secret=…))

who(request) answers "who is this": a short name for the log, or None. It is the panel's job
to check that properly (a signed token; never a header that anybody can send), and to give no
email here. Without `who`, and whenever it answers None, every address refuses.

pool: connections as the role in help_panel_role.sql. url: the panel's own address, because
forms and changes are taken from there only. secret: 32 characters or more, for the forms.
"""
import time
import urllib.parse

import psycopg
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse
from fastapi.routing import APIRoute
from pydantic import BaseModel, ConfigDict, Field

from server import help_data as data, help_pages as pages
from server.help_pages import Html, join, number, page_number, put, read_form, same, token_for

SAID = {"state": "The state is changed.", "deleted": "Deleted.", "answered": "Your answer is public now.",
        "cleared": "The reports are cleared.", "blocked": "This account can't write any more.",
        "unblocked": "This account can write again."}


class StateIn(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    state: str = Field(max_length=20)


class AnswerIn(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    text: str = Field(max_length=20_000)
    state: str | None = Field(None, max_length=20)


def router(who=None, pool=None, *, url="", secret="", at="/help", public="", clock=time.time):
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
                response.headers.update(pages.HEADERS)
                return response
            return handler

        def no(self, status, detail):
            if self.path.startswith(f"{at}/api/"):
                return JSONResponse({"detail": detail}, status)
            return HTMLResponse(pages.refusal(status, detail, home=at, name="Day: help desk"), status)

    def admin(request: Request):
        """The name of who asks. On every request, before anything else."""
        name = who(request) if who else None
        if not isinstance(name, str) or not name:
            raise HTTPException(403, "This is only for the maker of Day.")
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
    def show(title, body, status=200, told=""):
        links = [(f"{at}?reported=1", "Reported"), (f"{at}/blocked", "Blocked"), (f"{at}/log", "Log")]
        return HTMLResponse(pages.frame(title, join([pages.said(SAID.get(told, "")), body]), links, home=at,
                                        name="Day: help desk", foot=Html("Only you see this page.")), status)

    def go(where, told=""):
        return RedirectResponse(pages.address(where, said=told), 303)

    @routes.get("")
    def index(kind: str = "", state: str = "", words: str = "", reported: str = "", page: str = "", said: str = "",
              c=Depends(con)):
        kind, state = kind if kind in data.KINDS else "", state if state in data.STATES else ""
        words, here = words.replace("\0", "")[:80].strip(), page_number(page)
        rows, more = data.posts(c, here, kind=kind, state=state, words=words, reported=bool(reported))
        n = data.counts(c)
        return show("Help desk", join([
            put("<h1>{title}</h1>", title="Reported posts" if reported else "Posts"),
            put('<p class="soft">{open} open · {answered} answered · {done} done · {reported} reported · {blocked} blocked</p>',
                **{k: n[k] for k in ("open", "answered", "done", "reported", "blocked")}),
            put('<p><a href="{at}">All posts</a></p>', at=at) if reported else pages.filters(at, kind, state, words),
            pages.post_list(rows, f"{at}/posts/", reported=True),
            pages.turn(at, here, more, kind=kind, state=state, words=words, reported=reported)]), told=said)

    @routes.get("/posts/{post}")
    def show_post(post: str, page: str = "", said: str = "", name=Depends(admin), c=Depends(con)):
        return post_page(c, name, number(post), page_number(page), said)

    def post_page(c, name, post, page=1, told="", message="", text="", status=200):
        p, key = data.post(c, post), csrf(name)
        here, last = f"{at}/posts/{post}", data.pages_of(p["replies"])
        page = min(page, last)
        about = data.reports(c, post)
        choices = join(put('<option value="{s}"{on}>{t}</option>', s=s, t=t, on=Html(" selected") if s == (
            "answered" if p["state"] == "open" and p["kind"] == "question" else p["state"]) else Html(""))
            for s, t in pages.STATE.items())
        return show(p["title"], join([
            pages.wrong(message),
            put('<article><h1 dir="auto">{title}</h1><p>{tags}</p><p class="soft">{name} · {when} · {votes} me too{link}</p>'
                '{text}<div class="row">{state}{block}{delete}</div></article>', title=p["title"], tags=pages.tags(p),
                name=pages.person(p["name"]), when=pages.written(p), votes=p["votes"], text=pages.text(p["body"]),
                link=put(' · <a href="{to}">public page</a>', to=f"{public}/help/{post}") if public else Html(""),
                state=join(pages.form(f"{here}/state", key, pages.hidden("state", s), f"Set to {t.lower()}", "quiet")
                           for s, t in pages.STATE.items() if s != p["state"]), block=block_form(p, key, here),
                delete=sure(f"{here}/delete", key, "Delete the post", "Yes, delete it with all its replies")),
            put('<section class="say wrong"><h3>Reported</h3><ul>{rows}</ul>{form}</section>', rows=join(put(
                "<li>{what}: {reason} <span class=\"soft\">{when}</span></li>",
                what=put('<a href="#r{id}">a reply</a>', id=r["reply"]) if r["reply"] else "this post",
                reason=put('<bdi>{r}</bdi>', r=r["reason"] or "no reason given"), when=pages.day(r["created"])) for r in about),
                form=pages.form(f"{here}/reports", key, Html(""), "It is fine, clear the reports", "quiet"))
            if about else "",
            put("<h2>{n}</h2>", n=pages.many(p["replies"], "reply", "replies")),
            join(put('<section class="card{maker}" id="r{id}"><p class="soft">{name} · {when}</p>{text}'
                     '<div class="row">{block}{delete}</div></section>', maker=" maker" if r["maker"] else "", id=r["id"],
                     name=pages.MAKER if r["maker"] else pages.person(r["name"]), when=pages.written(r),
                     text=pages.text(r["body"]), block=Html("") if r["maker"] else block_form(r, key, here),
                     delete=sure(f"{at}/replies/{r['id']}/delete", key, "Delete this reply", "Yes, delete it"))
                 for r in data.replies(c, post, page)),
            pages.turn(here, page, page < last, "Earlier replies", "Later replies"),
            pages.form(f"{here}/answer", key, join([
                pages.field_text("body", "Answer as the maker of Day", text, short=True),
                put('<label for="state">And set the post to</label><select id="state" name="state">{c}</select><br>',
                    c=choices)]),
                "Answer", long=True)]), status, told)

    def sure(to, key, what, yes):
        return put("<details><summary>{what}</summary>{form}</details>", what=what,
                   form=pages.form(to, key, Html(""), yes, "danger"))

    def block_form(row, key, back):
        """For who wrote this. back: the post to return to."""
        to, is_blocked = f"{at}/blocked/{urllib.parse.quote(row['user_id'], safe='')}", row["blocked"] is not None
        fields = join([pages.hidden("on", "" if is_blocked else "1"), pages.hidden("post", back.rsplit("/", 1)[1])])
        if is_blocked:
            return pages.form(to, key, fields, "Unblock this account", "quiet")
        return put("<details><summary>Block this account</summary>{form}</details>",
                   form=pages.form(to, key, fields, "Yes, it can't write any more", "danger"))

    @routes.post("/posts/{post}/state")
    def set_state(post: str, fields=Depends(sent), name=Depends(writer), c=Depends(con)):
        data.set_state(c, name, number(post), fields.get("state", ""), now())
        return go(f"{at}/posts/{number(post)}", "state")

    @routes.post("/posts/{post}/delete")
    def drop(post: str, name=Depends(writer), c=Depends(con)):
        data.delete_post(c, name, number(post), now())
        return go(at, "deleted")

    @routes.post("/posts/{post}/reports")
    def clear_them(post: str, name=Depends(writer), c=Depends(con)):
        data.clear_reports(c, name, number(post), now())
        return go(f"{at}/posts/{number(post)}", "cleared")

    @routes.post("/posts/{post}/answer")
    def add(post: str, fields=Depends(sent), name=Depends(writer), c=Depends(con)):
        text = fields.get("body", "")
        try:
            data.answer(c, name, number(post), text, now(), fields.get("state"))
        except HTTPException as e:
            if e.status_code == 404:
                raise
            return post_page(c, name, number(post), message=e.detail, text=text, status=e.status_code)
        last = data.pages_of(data.post(c, number(post))["replies"])
        return go(pages.address(f"{at}/posts/{number(post)}", page=last if last > 1 else "", said="answered"))

    @routes.post("/replies/{reply}/delete")
    def drop_reply(reply: str, name=Depends(writer), c=Depends(con)):
        return go(f"{at}/posts/{data.delete_reply(c, name, number(reply, 'reply'), now())}", "deleted")

    @routes.get("/blocked")
    def blocked_page(said: str = "", name=Depends(admin), c=Depends(con)):
        rows = data.blocked(c)
        return show("Blocked accounts", join([Html("<h1>Blocked accounts</h1>"), put(
            "<table><tr><th>Name</th><th>Since</th><th></th></tr>{rows}</table>", rows=join(put(
                "<tr><td>{name}</td><td>{since}</td><td>{form}</td></tr>", name=pages.person(r["name"]),
                since=pages.day(r["blocked"]), form=pages.form(
                    f"{at}/blocked/{urllib.parse.quote(r['user_id'], safe='')}", csrf(name),
                    pages.hidden("on", ""), "Unblock", "quiet"))
                for r in rows)) if rows else Html('<p class="soft">Nobody is blocked.</p>')]), told=said)

    @routes.post("/blocked/{account}")
    def set_blocked(account: str, fields=Depends(sent), name=Depends(writer), c=Depends(con)):
        on = bool(fields.get("on"))
        data.block(c, name, account, on, now())
        back = f"{at}/posts/{number(fields['post'])}" if fields.get("post") else f"{at}/blocked"
        return go(back, "blocked" if on else "unblocked")

    @routes.get("/log")
    def log_page(page: str = "", c=Depends(con)):
        here = page_number(page)
        rows = data.log(c, here, 101)
        return show("Log", join([Html("<h1>What was done here</h1>"), put(
            "<table><tr><th>When</th><th>Who</th><th>What</th><th>Where</th></tr>{rows}</table>", rows=join(put(
                "<tr><td>{when}</td><td>{who}</td><td>{what}</td><td>{where}</td></tr>", when=pages.day(r["created"]),
                who=r["who"], what=r["what"], where=where(r)) for r in rows[:100])) if rows else
            Html('<p class="soft">Nothing yet.</p>'), pages.turn(f"{at}/log", here, len(rows) > 100)]))

    def where(r):
        if r["post"]:
            return f"post {r['post']}" + (f", reply {r['reply']}" if r["reply"] else "")
        return pages.person(r["name"]) if r["name"] else "an account that is deleted"

    return routes
