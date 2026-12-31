"""What the help site looks like, for the public pages and for the control panel.

The look is in one place: frame() and the folder look/. Everything that goes into a page goes
through put(), which escapes it. Only Html, which put() made, passes as it is.
No JavaScript, nothing from elsewhere: HEADERS makes the browser hold us to that.
"""
import datetime as dt
import email.parser
import email.policy
import hashlib
import hmac
import html
import pathlib
import re
import urllib.parse

from fastapi import HTTPException
from fastapi.responses import Response

from server import NAME, help_data as data

LOOK = pathlib.Path(__file__).with_name("look")
LOGO = "logo.svg"                           # in look/. How large it is shown: .logo in day.css
HEADERS = {
    "Content-Security-Policy": "default-src 'none'; style-src 'self'; img-src 'self'; font-src 'self'; "
                               "form-action 'self'; base-uri 'none'; frame-ancestors 'none'",
    # not "no-referrer": with that, browsers send forms with "Origin: null"
    "Referrer-Policy": "same-origin", "X-Content-Type-Options": "nosniff", "Cache-Control": "no-store"}
FOR_EVER = {**HEADERS, "Cache-Control": "public, max-age=31536000, immutable"}     # for what is in look/
TYPE = "text/html; charset=utf-8"

KIND = {"question": "Question", "idea": "Idea", "bug": "Bug"}
STATE = {"open": "Open", "answered": "Answered", "done": "Done"}
GUIDE = "https://github.com/Ahmed-Idani/parasang/blob/main/docs/guide.md"


class Html(str):
    """Text that is HTML already."""


def put(template, **values):
    """The template with the values in it, escaped. Attributes have to be in double quotes."""
    return Html(template.format(**{k: v if isinstance(v, Html) else html.escape(str(v), quote=True)
                                   for k, v in values.items()}))


def join(parts):
    return Html("".join(p if isinstance(p, Html) else html.escape(str(p), quote=True) for p in parts))


# ── the folder look/ ──

TYPES = {".css": "text/css; charset=utf-8", ".png": "image/png", ".svg": "image/svg+xml", ".woff": "font/woff"}


def _gather():
    """{file: served name}, {served name: content}. A name changes with what is in the file, so a
    browser can keep it for ever. The stylesheet comes last, because it names the others."""
    names, contents = {}, {}
    for file in sorted(LOOK.iterdir(), key=lambda f: (f.suffix == ".css", f.name)):
        if file.suffix in TYPES:
            raw = file.read_bytes()
            if file.suffix == ".css":
                raw = re.sub(rb"url\(([\w.-]+)\)", lambda m: b"url(%s)" % names[m[1].decode()].encode(), raw)
            names[file.name] = f"{file.stem}.{hashlib.sha256(raw).hexdigest()[:12]}{file.suffix}"
            contents[names[file.name]] = raw
    return names, contents


NAMES, CONTENTS = _gather()


def look(file, at="/help"):
    """The address of a file in look/, for the pages that live at `at`."""
    return f"{at}/look/{NAMES[file]}"


def look_file(name):
    """The answer to GET {at}/look/{name}."""
    if name not in CONTENTS:
        raise HTTPException(404, "There is no such file.")
    return Response(CONTENTS[name], headers=FOR_EVER, media_type=TYPES[pathlib.PurePath(name).suffix])


# ── the page around everything ──

def frame(title, body, links=(), at="/help", home="", name=f"{NAME}: help", foot=Html(""), top="", panel=False, styles=()):
    """links: [(address, text)] for the top; the one that starts with "*" is where we are. at: where these
    pages live. home: where the logo goes, if not there. top: another picture there, a class in day.css.
    panel: for the control panel. styles: addresses of more stylesheets."""
    return put("""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title}</title><meta name="theme-color" content="#070820"><link rel="icon" href="{icon}" type="image/svg+xml">
{styles}</head><body{panel}>
<a class="skip" href="#main">Skip to the page</a>
<header class="top {top}"><div class="bar"><a class="logo" href="{home}"><img src="{logo}" height="24" alt="{name}"></a>
<nav class="way" aria-label="Main">{links}</nav></div></header>
<main id="main" class="page">{body}</main>
{foot}</body></html>""", title=title, icon=look("icon.svg", at), logo=look(LOGO, at), home=home or at, name=name, top=top,
               body=body, panel=Html(' class="panel"') if panel else Html(""),
               styles=join(put('<link rel="stylesheet" href="{to}">', to=to) for to in (look("day.css", at), *styles)),
               foot=put('<footer class="foot"><p>{foot}</p></footer>', foot=foot) if foot else Html(""),
               links=join(put('<a href="{to}"{here}>{text}</a> ', to=to, text=text.removeprefix("*"), here=Html(
                   ' aria-current="page"') if text.startswith("*") else Html("")) for to, text in links))


def one(heading, message, button=None, more=Html(""), title="h1"):
    """A page, or a part of one, with one sentence and one way on. button: (address, text), or google()."""
    return put('<div class="one"><{t}>{heading}</{t}><p>{m}</p>{button}{more}</div>', t=title, heading=heading, m=message, more=more,
               button=button if isinstance(button, Html) else put(
                   '<p><a class="button" href="{to}">{text}</a></p>', to=button[0], text=button[1]) if button else Html(""))


def google(to):
    """The button to sign in with. The pictures are Google's (developers.google.com/identity/branding-guidelines),
    unchanged: their rules don't allow to redraw, recolour or resize it. Nothing is loaded from Google."""
    return put('<p><a class="google" href="{to}"><img src="{x1}" srcset="{x2} 2x, {x4} 4x" width="180" height="40" '
               'alt="Sign in with Google"></a></p>', to=to, **{f"x{n}": look(f"google-{n}x.png") for n in (1, 2, 4)})


# ── what people wrote ──

LINK = re.compile(r"https?://[\x21-\x7e]+")


def text(raw):
    """Plain text with its line breaks. http(s) addresses can be clicked, and show where they go."""
    out, at = [], 0
    for found in LINK.finditer(raw):
        address = re.split(r"[<>\"'`\\]", found[0])[0].rstrip(".,;:!?")
        if address.endswith(")") and "(" not in address:
            address = address.rstrip(").,;:!?")
        if not _honest(address):
            continue
        out += [raw[at:found.start()],
                put('<a href="{a}" rel="nofollow ugc noopener">{a}</a>', a=address)]
        at = found.start() + len(address)
    return put('<div class="text" dir="auto">{body}</div>', body=join([*out, raw[at:]]))


def _honest(address):
    """Not https://bank.example@evil.example, and not something that is no address at all."""
    try:
        parts = urllib.parse.urlsplit(address)
        return bool(parts.hostname) and "@" not in parts.netloc
    except ValueError:
        return False


def person(name):
    return put("<bdi>{name}</bdi>", name=name)


# Over an answer from the control panel. Nobody can choose a name like it (RESERVED in help_data.py).
CREATOR = put('<bdi>Ahmed</bdi> <span class="tag by">creator of {app}</span>', app=NAME)


def day(seconds):
    when = dt.datetime.fromtimestamp(seconds, dt.timezone.utc)
    return put('<time datetime="{iso}">{text}</time>', iso=when.strftime("%Y-%m-%dT%H:%MZ"),
               text=f"{when.day} {when:%b %Y}")


def many(n, one, more=None):
    return f"{n} {one if n == 1 else more or one + 's'}"


def tags(p):
    return put('<span class="tag {k}">{kind}</span> <span class="tag {s}">{state}</span>',
               k=p["kind"], kind=KIND[p["kind"]], s=p["state"], state=STATE[p["state"]])


def written(row):
    return join([day(row["created"]), ", edited" if row["changed"] else ""])


def told(p, more=Html("")):
    """The line under a title: who, when, how much."""
    return put("{name} · {when}{votes}{more}", name=person(p["name"]), when=written(p), more=more,
               votes=f" · {p['votes']} me too" if p["votes"] else "")


def post_list(rows, to, reported=False, here=None):
    """to: what makes the address of a post out of its number. here: the number of the open one."""
    return put('<ul class="posts">{rows}</ul>', rows=join(put(
        '<li{here}>{tags}{reported}<div class="title"><a href="{to}" dir="auto">{title}</a></div>'
        '<div class="soft">{name} · {when} · {replies}{votes}</div></li>',
        here=Html(' aria-current="true"') if p["id"] == here else Html(""), tags=tags(p), to=to(p["id"]), title=p["title"],
        name=person(p["name"]), when=written(p), replies=many(p["replies"], "reply", "replies"),
        votes=f" · {p['votes']} me too" if p["votes"] else "",
        reported=put('<span class="tag reported">Reported</span>') if reported and p["reports"] else Html(""))
        for p in rows))


def address(at, **query):
    query = urllib.parse.urlencode({k: v for k, v in query.items() if v})
    return at + "?" + query if query else at


def choose(label, links):
    """Links that choose what a list shows. links: [(address, text, is it this one)]"""
    return put('<nav class="choose" aria-label="{label}">{links}</nav>', label=label, links=join(
        put('<a href="{to}"{here}>{text}</a> ', to=to, text=shown, here=Html(' aria-current="true"') if on else Html(""))
        for to, shown, on in links))


def search(at, words, **keep):
    """The box to search with. keep: what else the list was asked for."""
    return put('<form class="search" action="{at}" role="search">{keep}<input type="search" name="words" value="{words}" '
               'maxlength="80" aria-label="Words to search for" placeholder="Search"><button class="quiet">Search</button>'
               '</form>', at=at, words=words, keep=join(hidden(k, v) for k, v in keep.items() if v))


def turn(at, page, more, newer="Newer", older="Older", **query):
    """Links to the pages before and after."""
    links = []
    if page > 1:
        links.append(put('<a href="{to}">{text}</a>', to=address(at, **query, page=page - 1 if page > 2 else ""), text=newer))
    if more:
        links.append(put('<a href="{to}">{text}</a>', to=address(at, **query, page=page + 1), text=older))
    return put('<nav class="choose" aria-label="Pages">{links}</nav>', links=join(links)) if links else Html("")


# ── forms ──

def form(to, csrf, fields, button, kind="", long=False, end=Html("")):
    """long: for texts. It is sent as it is, not with three letters for every foreign one.
    end: what comes after the button."""
    return put('<form method="post" action="{to}"{enc}><input type="hidden" name="csrf" value="{csrf}">{fields}'
               '<button{kind}>{button}</button>{end}</form>', to=to, csrf=csrf, fields=fields, button=button, end=end,
               enc=Html(' enctype="multipart/form-data"') if long else Html(""),
               kind=put(' class="{k}"', k=kind) if kind else Html(""))


def hidden(name, value):
    return put('<input type="hidden" name="{n}" value="{v}">', n=name, v=value)


def field_text(name, label, value="", longest=data.BODY, short=False):
    return put('<label for="{n}">{label} <span class="soft">up to {longest} characters</span></label>'
               '<textarea id="{n}" name="{n}" maxlength="{longest}" dir="auto" required{short}>\n{value}</textarea>',
               n=name, label=label, value=value, longest=longest, short=Html(' class="short"') if short else Html(""))


def field_line(name, label, value="", longest=data.TITLE, hint="", least=1, must=True, spot=""):
    """spot: for the second field of this name on a page."""
    return put('<label for="{n}{s}">{label} <span class="soft">{hint}</span></label><input type="text" id="{n}{s}" name="{n}" '
               'value="{value}" minlength="{least}" maxlength="{longest}" dir="auto" autocomplete="off"{must}>',
               n=name, s=spot, label=label, value=value, longest=longest, hint=hint, least=least,
               must=Html(" required") if must else Html(""))


def field_kind(chosen):
    chosen = chosen if chosen in KIND else "question"
    return put('<fieldset><legend>What is it?</legend>{radios}</fieldset>', radios=join(put(
        '<label><input type="radio" name="kind" value="{k}" required{on}> {text}</label>', k=k, text=shown,
        on=Html(" checked") if k == chosen else Html("")) for k, shown in KIND.items()))


def wrong(message):
    return put('<p class="say wrong" role="alert">{m}</p>', m=message) if message else Html("")


def said(message):
    return put('<p class="say" role="status">{m}</p>', m=message) if message else Html("")


def refusal(status, message, at="/help", signin=False, **more):
    """An honest page for what does not work."""
    title = {401: "Sign in first", 403: "Not allowed", 404: "Not here", 413: "Too large", 429: "Too fast",
             503: "Try again soon"}.get(status, "That did not work")
    posts = put('<a href="{at}">All posts</a>', at=at)
    return frame(title, one(title, message, google(f"{at}/signin") if signin else (at, "All posts"),
                            put("<p>{posts}</p>", posts=posts) if signin else Html("")), at=at, top="lost", **more)


# ── what comes back from a page ──

async def read_form(request, origin):
    """{name: text} of a form, if it was sent from our own page."""
    if request.headers.get("origin") != origin:
        raise HTTPException(403, "This form was not sent from this page, so nothing was changed.")
    kind, body = request.headers.get("content-type", ""), await request.body()
    try:
        if kind.startswith("application/x-www-form-urlencoded"):
            return dict(urllib.parse.parse_qsl(body.decode("ascii"), keep_blank_values=True, errors="strict",
                                               max_num_fields=20))
        if kind.startswith("multipart/form-data"):
            whole = email.parser.BytesParser(policy=email.policy.HTTP).parsebytes(
                b"Content-Type: " + kind.encode("ascii") + b"\r\n\r\n" + body)
            return {str(part.get_param("name", header="content-disposition")): part.get_payload(decode=True).decode()
                    for part in whole.iter_parts()}
    except (ValueError, AttributeError, KeyError, TypeError, LookupError):
        pass
    raise HTTPException(422, "This form can't be read.")


def token_for(secret, session):
    """What every form of this session has to carry."""
    return hmac.new(secret.encode(), f"help form:{session}".encode(), "sha256").hexdigest()


def same(a, b):
    return hmac.compare_digest(a.encode(), b.encode())


def number(text, what="post"):
    """The number in an address, or 404."""
    if not re.fullmatch(r"[1-9][0-9]{0,17}", text):
        raise data.gone(what)
    return int(text)


def page_number(text):
    return int(text) if re.fullmatch(r"[1-9][0-9]{0,3}", text) else 1


# ── the answers to the usual questions. The facts are from docs/guide.md: change both ──

ANSWERS = put("""<section class="answers" aria-labelledby="answers"><h2 id="answers">Quick answers</h2>
<details><summary>How do I get {app}?</summary><p>{app} is a focus timer for your desktop, on Linux and Windows. It is
free, and its code is open to read. <a href="https://parasang.ahmedbuilds.dev/#install">The website</a> has the one command
you need. A Mac version is not there yet.</p></details>
<details><summary>It was called Day before. What now?</summary><p>{app} is the new name. Run the install command once: your history comes
along, and the old app is removed. Your old tasks are not shown any more, but they stay saved, and you can export them in the
settings. <a href="{guide}#if-you-had-day">More about it</a></p></details>
<details><summary>I can't see it</summary><p>It is behind your windows on purpose. Press Super+D (Windows+D), or open {app}
from your apps to bring it forward.</p></details>
<details><summary>It covers my desktop icons</summary><p>Drag it somewhere empty. It opens there from now on.</p></details>
<details><summary>How do I start?</summary><p>Click the name at the top, type what you'll do, and press Enter. Or just click
START. It counts up until you stop it. For 25, 50 or 90 minutes, click the hourglass first.</p></details>
<details><summary>I forgot to stop it</summary><p>Open MY TIME, click the entry, and correct its times.</p></details>
<details><summary>Do I need an account?</summary><p>Only for groups, for sync between your computers, and for writing
here. You sign in with Google. {app} gets neither your email nor your name.</p></details>
<details><summary>What do my groups see?</summary><p>Your nickname and how many minutes you focused. Never what you worked
on.</p></details>
<details><summary>Where is my data?</summary><p>On your computer: ~/.local/share/parasang on Linux, %APPDATA%\\parasang on
Windows. It leaves it only if you turn on sync. Then a copy is on the server of {app}, and whoever runs it can read that
copy.</p></details>
<details><summary>How do I delete my account?</summary><p>In {app}: open the settings, then "Account". Here: open "Account".
Both delete everything at once. The backups forget it within 14 days.</p></details>
<details><summary>The update failed</summary><p>Nothing changed: the old version keeps running. Try again later, or run
the install command again.</p></details>
<details><summary>How do I remove {app}?</summary><p>On Windows: Settings, Apps. On Linux: the guide has
<a href="{guide}#uninstall">the command</a>. It asks whether your history should go too.</p></details>
<p><a href="{guide}">More in the guide</a></p></section>""", guide=GUIDE, app=NAME)
