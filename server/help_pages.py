"""What the help site looks like, for the public pages and for the control panel.

The look is in one place: STYLE and frame(). Everything that goes into a page goes
through put(), which escapes it. Only Html, which put() made, passes as it is.
No JavaScript, no pictures, nothing from elsewhere: POLICY makes the browser hold us to that.
"""
import base64
import datetime as dt
import email.parser
import email.policy
import hashlib
import hmac
import html
import re
import urllib.parse

from fastapi import HTTPException

from server import help_data as data

STYLE = """
:root{--back:#1b1210;--card:#271a15;--line:#5a4030;--text:#f0dfc0;--soft:#c9ad86;--sun:#f08a24;--link:#ffb347;
--green:#9ccf7a;--blue:#8fc3e8;--red:#ff9d8a}
*{box-sizing:border-box}
body{background:var(--back);color:var(--text);font:16px/1.6 ui-monospace,Menlo,Consolas,monospace;margin:0}
header,main,footer{max-width:48rem;margin:0 auto;padding:1rem 1.2rem}
header{display:flex;flex-wrap:wrap;gap:.4rem 1.4rem;align-items:baseline;border-bottom:4px solid var(--line)}
header strong{font-size:1.2rem;margin-right:auto}header strong a{color:var(--sun);text-decoration:none}
footer{color:var(--soft);border-top:4px solid var(--line);margin-top:3rem;font-size:.9rem}
h1,h2,h3{color:var(--sun);line-height:1.3;overflow-wrap:anywhere}h1{font-size:1.6rem}h2{font-size:1.2rem;margin-top:2.2rem}
h3{font-size:1rem}
a{color:var(--link)}a:hover{color:var(--text)}
:focus-visible{outline:3px solid var(--link);outline-offset:3px}
.skip{position:absolute;left:-99rem}.skip:focus{left:1rem;top:.5rem;background:var(--back);padding:.4rem .8rem}
.soft{color:var(--soft);font-size:.9rem}
.text{white-space:pre-wrap;overflow-wrap:anywhere;margin:.6rem 0}
.card{background:var(--card);border:2px solid var(--line);padding:.8rem 1rem;margin:1rem 0}
.maker{border-color:var(--sun)}
.tag{display:inline-block;border:2px solid;padding:0 .45rem;font-size:.8rem;line-height:1.5;margin-right:.4rem}
.question{color:var(--blue)}.idea{color:var(--link)}.bug,.reported{color:var(--red)}
.open{color:var(--soft)}.answered,.done{color:var(--green)}
.tag.by{background:var(--sun);border-color:var(--sun);color:var(--back);font-weight:bold}
ul.posts{list-style:none;padding:0;margin:1rem 0}
ul.posts li{border-bottom:2px solid var(--line);padding:.9rem 0}
ul.posts a{font-weight:bold;overflow-wrap:anywhere}ul.posts .title{margin:.3rem 0}
.choose{margin:.5rem 0;display:flex;flex-wrap:wrap;gap:.2rem .5rem}
.choose a{padding:.25rem .6rem;border:2px solid var(--line);text-decoration:none}
.choose a[aria-current]{background:var(--line);color:var(--text)}
details{border-bottom:2px solid var(--line);padding:.35rem 0}summary{cursor:pointer;color:var(--link);padding:.2rem 0}
.row details{border:0;padding:0}.row summary,.row>a{padding:.3rem 0}
article .row summary,article .row>a{padding-top:1.15rem}.card>:first-child{margin-top:0}
::placeholder{color:var(--soft);opacity:1}
label,legend{display:block;margin:1.1rem 0 .3rem;font-weight:bold}label .soft,legend .soft{font-weight:normal}
fieldset{border:0;padding:0;margin:0}fieldset label,label.check{display:inline-block;font-weight:normal;margin:.2rem 1.2rem .2rem 0}
input[type=text],input[type=search],textarea,select{width:100%;background:#120b09;color:var(--text);
border:2px solid var(--soft);padding:.55rem .7rem;font:inherit;border-radius:0}
select{width:auto}
input[type=radio],input[type=checkbox]{accent-color:var(--sun);width:1.1rem;height:1.1rem;vertical-align:-.15rem}
textarea{min-height:11rem;resize:vertical}textarea.short{min-height:6rem}
button{font:inherit;font-weight:bold;background:var(--sun);color:var(--back);border:0;padding:.55rem 1.1rem;cursor:pointer;
margin:.6rem .4rem .2rem 0}
button:hover{background:var(--link)}button.quiet{background:none;color:var(--link);border:2px solid var(--line)}
button.danger{background:var(--red)}
.row{display:flex;flex-wrap:wrap;gap:.2rem 1.4rem;align-items:flex-start}
.search{display:flex;gap:.6rem;align-items:center}.search button{margin:0}
.say{border:2px solid var(--link);padding:.7rem 1rem;margin:1rem 0}.wrong{border-color:var(--red)}
table{border-collapse:collapse;width:100%}td,th{text-align:left;padding:.35rem .6rem .35rem 0;border-bottom:2px solid var(--line);
vertical-align:baseline}td:last-child{overflow-wrap:anywhere}
@media(max-width:30rem){header strong{flex-basis:100%}}
"""
_SHA = base64.b64encode(hashlib.sha256(STYLE.encode()).digest()).decode()
HEADERS = {
    "Content-Security-Policy": f"default-src 'none'; style-src 'sha256-{_SHA}'; form-action 'self'; "
                               "base-uri 'none'; frame-ancestors 'none'",
    # not "no-referrer": with that, browsers send forms with "Origin: null"
    "Referrer-Policy": "same-origin", "X-Content-Type-Options": "nosniff", "Cache-Control": "no-store"}
TYPE = "text/html; charset=utf-8"

KIND = {"question": "Question", "idea": "Idea", "bug": "Bug"}
STATE = {"open": "Open", "answered": "Answered", "done": "Done"}
GUIDE = "https://github.com/Ahmed-Idani/day-widget/blob/main/docs/guide.md"


class Html(str):
    """Text that is HTML already."""


def put(template, **values):
    """The template with the values in it, escaped. Attributes have to be in double quotes."""
    return Html(template.format(**{k: v if isinstance(v, Html) else html.escape(str(v), quote=True)
                                   for k, v in values.items()}))


def join(parts):
    return Html("".join(p if isinstance(p, Html) else html.escape(str(p), quote=True) for p in parts))


def frame(title, body, links=(), home="/help", name="Day: help", foot=Html("")):
    """The page around everything. links: [(address, text)] for the top."""
    return put("""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title}</title><style>{style}</style></head><body>
<a class="skip" href="#main">Skip to the page</a>
<header><strong><a href="{home}">{name}</a></strong>{links}</header>
<main id="main">{body}</main>
{foot}</body></html>""", title=title, style=Html(STYLE), home=home, name=name, body=body,
               foot=put("<footer>{foot}</footer>", foot=foot) if foot else Html(""),
               links=join(put('<a href="{to}">{text}</a>', to=to, text=text) for to, text in links))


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


MAKER = Html('<span class="tag by">the maker of Day</span>')


def day(seconds):
    when = dt.datetime.fromtimestamp(seconds, dt.timezone.utc)
    return put('<time datetime="{iso}">{text}</time>', iso=when.strftime("%Y-%m-%dT%H:%MZ"),
               text=f"{when.day} {when:%b %Y}")


def many(n, one, more=None):
    return f"{n} {one if n == 1 else more or one + 's'}"


def tags(p):
    return put('<span class="tag {k}">{kind}</span><span class="tag {s}">{state}</span>',
               k=p["kind"], kind=KIND[p["kind"]], s=p["state"], state=STATE[p["state"]])


def written(row):
    return join([day(row["created"]), ", edited" if row["changed"] else ""])


def post_list(rows, at, reported=False):
    if not rows:
        return Html('<p class="soft">Nothing here.</p>')
    return put('<ul class="posts">{rows}</ul>', rows=join(put(
        '<li>{tags}{reported}<div class="title"><a href="{at}{id}" dir="auto">{title}</a></div>'
        '<div class="soft">{name} · {when} · {replies} · {votes} me too</div></li>',
        tags=tags(p), at=at, id=p["id"], title=p["title"], name=person(p["name"]), when=written(p),
        replies=many(p["replies"], "reply", "replies"), votes=p["votes"],
        reported=put('<span class="tag reported">Reported</span>') if reported and p["reports"] else Html(""))
        for p in rows))


def address(at, **query):
    query = urllib.parse.urlencode({k: v for k, v in query.items() if v})
    return f"{at}?{query}" if query else at


def filters(at, kind, state, words, more=()):
    """Links to filter by, and the search. more: [(name, value, text)], other things to choose."""
    now = {"kind": kind, "state": state, "words": words}

    def line(what, label, choices):
        return put('<nav class="choose" aria-label="{label}">{links}</nav>', label=label, links=join(
            put('<a href="{to}"{current}>{text}</a>', to=address(at, **{**now, what: value}), text=shown,
                current=Html(' aria-current="true"') if now[what] == value else Html("")) for value, shown in choices))
    keep = join(put('<input type="hidden" name="{k}" value="{v}">', k=k, v=now[k]) for k in ("kind", "state") if now[k])
    return put('{kinds}{states}{more}<form class="search" action="{at}" role="search">{keep}'
               '<input type="search" name="words" value="{words}" maxlength="80" aria-label="Words to search for" '
               'placeholder="Search"><button>Search</button></form>',
               kinds=line("kind", "What", [("", "Everything"), ("question", "Questions"), ("idea", "Ideas"), ("bug", "Bugs")]),
               states=line("state", "State", [("", "Any state"), *STATE.items()]),
               more=join(put('<nav class="choose" aria-label="More"><a href="{to}">{text}</a></nav>', to=to, text=shown)
                         for to, shown in more), at=at, keep=keep, words=words)


def turn(at, page, more, newer="Newer", older="Older", **query):
    """Links to the pages before and after."""
    links = []
    if page > 1:
        links.append(put('<a href="{to}">{text}</a>', to=address(at, **query, page=page - 1 if page > 2 else ""), text=newer))
    if more:
        links.append(put('<a href="{to}">{text}</a>', to=address(at, **query, page=page + 1), text=older))
    return put('<nav class="choose" aria-label="Pages">{links}</nav>', links=join(links)) if links else Html("")


# ── forms ──

def form(to, csrf, fields, button, kind="", long=False):
    """long: for texts. It is sent as it is, not with three letters for every foreign one."""
    return put('<form method="post" action="{to}"{enc}><input type="hidden" name="csrf" value="{csrf}">{fields}'
               '<button{kind}>{button}</button></form>', to=to, csrf=csrf, fields=fields, button=button,
               enc=Html(' enctype="multipart/form-data"') if long else Html(""),
               kind=put(' class="{k}"', k=kind) if kind else Html(""))


def hidden(name, value):
    return put('<input type="hidden" name="{n}" value="{v}">', n=name, v=value)


def field_text(name, label, value="", longest=data.BODY, short=False):
    return put('<label for="{n}">{label} <span class="soft">up to {longest} characters</span></label>'
               '<textarea id="{n}" name="{n}" maxlength="{longest}" dir="auto" required{short}>\n{value}</textarea>',
               n=name, label=label, value=value, longest=longest, short=Html(' class="short"') if short else Html(""))


def field_line(name, label, value="", longest=data.TITLE, hint="", least=1, must=True):
    return put('<label for="{n}">{label} <span class="soft">{hint}</span></label><input type="text" id="{n}" name="{n}" '
               'value="{value}" minlength="{least}" maxlength="{longest}" dir="auto" autocomplete="off"{must}>',
               n=name, label=label, value=value, longest=longest, hint=hint, least=least,
               must=Html(" required") if must else Html(""))


def field_kind(chosen):
    return put('<fieldset><legend>What is it?</legend>{radios}</fieldset>', radios=join(put(
        '<label><input type="radio" name="kind" value="{k}" required{on}> {text}</label>', k=k, text=shown,
        on=Html(" checked") if k == chosen else Html("")) for k, shown in KIND.items()))


def wrong(message):
    return put('<p class="say wrong" role="alert">{m}</p>', m=message) if message else Html("")


def said(message):
    return put('<p class="say" role="status">{m}</p>', m=message) if message else Html("")


def refusal(status, message, home="/help", signin=False, **more):
    """An honest page for what does not work."""
    title = {401: "Sign in first", 403: "Not allowed", 404: "Not here", 413: "Too large", 429: "Too fast",
             503: "Try again soon"}.get(status, "That did not work")
    return frame(title, put('<h1>{title}</h1><p>{m}</p><p>{links}</p>', title=title, m=message, links=join([
        put('<a href="{home}/signin">Sign in with Google</a> · ', home=home) if signin else "",
        put('<a href="{home}">All posts</a>', home=home)])), home=home, **more)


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

ANSWERS = put("""<h2 id="answers">Quick answers</h2>
<details><summary>How do I get Day?</summary><p>Day is a small widget for your desktop: today's tasks, a timer, and your
week. It is free and open source. It runs on Linux (Ubuntu 22.04 and 24.04, and other GNOME desktops). The
<a href="https://ahmed-idani.github.io/day-widget/">install page</a> has the one command you need. Windows and macOS are on
the way.</p></details>
<details><summary>I can't see it</summary><p>It is behind your windows on purpose. Press Super+D, or open Day from your
apps to bring it forward.</p></details>
<details><summary>It covers my desktop icons</summary><p>Drag it somewhere empty. It opens there from now on.</p></details>
<details><summary>How do I track my time?</summary><p>With the new interface. The guide says
<a href="{guide}#trying-the-new-interface">how to try it</a>. Press the ▶ on a task, or type what you are doing on the TIME
page and click START. Forgot to stop? Click the entry and correct its times.</p></details>
<details><summary>Do I need an account?</summary><p>Only for groups, for sync between your computers, and for writing
here. You sign in with Google. Day gets neither your email nor your name.</p></details>
<details><summary>What do my groups see?</summary><p>Your nickname and how many minutes you worked. Never your
tasks.</p></details>
<details><summary>Where are my tasks?</summary><p>On your computer, in ~/.local/share/day-widget/data.json. They leave it only
if you turn on sync. Then a copy is on Day's server, and whoever runs it can read that copy.</p></details>
<details><summary>How do I delete my account?</summary><p>In Day: open the settings and choose "delete account". Here: open
"Your account". Both delete everything at once. The nightly backups forget it within 14 days.</p></details>
<details><summary>The update failed</summary><p>Nothing changed: the old version keeps running. Try again later, or run
the install command again.</p></details>
<details><summary>How do I remove Day?</summary><p>The guide has <a href="{guide}#uninstall">the command</a>. Your tasks stay,
unless you ask to delete them too.</p></details>
<p class="soft">More in the <a href="{guide}">guide</a>.</p>""", guide=GUIDE)
