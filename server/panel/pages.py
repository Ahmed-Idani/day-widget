"""The panel's pages. Everything that comes from a person or a program goes through e()."""
import datetime as dt
import html

from server.panel.database import levels
from server.panel.numbers import one

SOFT = "unknown"
KINDS = {"entry": "tracked time"}
WAY = (("/", "Home"), ("/people", "People"), ("/database", "Database"), ("/help", "Help"))


def e(text):
    return html.escape(str(text), quote=True)


def page(title, body, here="", env="production"):
    example = "" if env == "production" else f'<p class="example">This is {e(env)}, not production.</p>'
    way = "".join(f'<a href="{to}"{" aria-current=page" if to == here else ""}>{name}</a>'
                  for to, name in WAY)
    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="robots" content="noindex"><meta name="theme-color" content="#070820"><title>{e(title)}: Day</title>
<link rel="icon" href="/static/art/icon.svg" type="image/svg+xml"><link rel="stylesheet" href="/static/panel.css">
<script src="/static/panel.js" defer></script></head>
<body class="panel"><a class="skip" href="#main">Skip to the page</a>{example}
<header class="top"><div class="bar"><a class="name" href="/">Day</a><nav class="way" aria-label="Main">{way}</nav></div></header>
<main id="main" class="page">{body}</main>
<footer class="foot"><p>Only you see this page.</p></footer></body></html>"""


# ── small things ──

def many(n, word):
    return f"{n:,.0f} {word}{'' if round(n) == 1 else 's'}"


def ago(seconds):
    if seconds < 60:
        return "just now"
    for size, word in ((86400, "day"), (3600, "hour"), (60, "minute")):
        if seconds >= size:
            return f"{many(seconds // size, word)} ago"


def size(n):
    for unit in ("B", "KB", "MB", "GB"):
        if n < 1024 or unit == "GB":
            return f"{n:.0f} {unit}" if unit in ("B", "KB") else f"{n:.1f} {unit}"
        n /= 1024


def spent(minutes):
    hours, rest = divmod(int(minutes), 60)
    return f"{hours} h {rest:02d}" if hours else f"{rest} min"


def date(seconds):
    d = dt.datetime.fromtimestamp(seconds, dt.timezone.utc)
    return f"{d.day} {d:%b %Y}"


def bars(rows, about, color=""):
    """rows: [(label, value, text)]. Each bar says its number when pointed at."""
    top, w = max([v for _l, v, _t in rows] + [1]), 10
    out = "".join(
        f'<g><title>{e(label)}: {e(text)}</title><rect class="hit" x="{i * w}" width="{w}" height="100"/>'
        f'<rect class="bar1" x="{i * w + 1}" y="{100 - round(99 * v / top)}" width="{w - 2}" height="{round(99 * v / top)}"/></g>'
        for i, (label, v, text) in enumerate(rows))
    return (f'<svg class="chart {color}" viewBox="0 0 {len(rows) * w} 100" preserveAspectRatio="none" '
            f'shape-rendering="crispEdges" role="img" aria-label="{e(about)}">{out}'
            f'<rect class="axis" y="99" width="{len(rows) * w}" height="1"/></svg>')


def table(head, rows, right=()):
    ths = "".join(f'<th{" class=right" if i in right else ""}>{e(h)}</th>' for i, h in enumerate(head))
    return (f'<div class="scroll" tabindex="0" role="region" aria-label="Table"><table><thead><tr>{ths}</tr></thead>'
            f'<tbody>{"".join(rows)}</tbody></table></div>')


# ── home ──

def online(people):
    faces = "".join(f'<li><a href="/people/{e(p["id"])}" title="{e(p["nickname"])}"><span class="unseen">{e(p["nickname"])}</span></a></li>'
                    for p in people[:60])
    return (f'<p class="number">{len(people)}</p><p class="soft small">have Day running (seen in the last 12 minutes)</p>'
            f'<ul class="online">{faces}</ul>')


def checks(n, now, version):
    """[(name, what it says, fine)]. fine is None when it can't be known."""
    out = []

    def add(name, value, say, fine):
        out.append((name, SOFT, None) if value is None else (name, say(value), fine(value)))
    up, wanted = one(n["up"]), one(n["wanted"])
    add("Day", up, lambda v: "1 copy running" if v == 1 else f"{v:.0f} copies running", lambda v: v >= (wanted or 1))
    add("Database", one(n["db"]), lambda v: "answers" if v else "does not answer", bool)
    add("Answers", one(n["slow"]), lambda v: f"95% in under {v * 1000:.0f} ms", lambda v: v < 1)
    add("Failed requests", one(n["failed"]), lambda v: f"{v:.0f} in the last hour", lambda v: v < 1)
    add("Processor", one(n["cpu"]), lambda v: f"{v:.0%} used", lambda v: v < 0.85)
    free, memory = one(n["free"]), one(n["memory"])
    add("Memory", free and memory and (free, memory), lambda v: f"{size(v[0])} of {size(v[1])} free", lambda v: v[0] > 2 ** 30)
    left, disk = one(n["disk_free"]), one(n["disk"])
    add("Disk", left and disk and (left, disk), lambda v: f"{size(v[0])} of {size(v[1])} free", lambda v: v[0] / v[1] > 0.15)
    parts = n["parts"]
    differ = None if not parts else [m.get("name", "?") for m, _v in parts
                                     if m.get("sync_status") != "Synced" or m.get("health_status") != "Healthy"]
    add("Same as in git", differ, lambda v: ", ".join(v) if v else f"all {len(parts)} parts", lambda v: not v)
    since = one(n["since"])
    out.append(("Version", (version or SOFT) + (f", since {ago(now - since)}" if since else ""), True if version else None))
    backup = one(n["backup"])
    out.append(("Backup", ago(now - backup) if backup else "none yet", bool(backup) and now - backup < 30 * 3600))
    return out


def version_of(n):
    """The first letters of the commit that runs. Two versions while one replaces the other."""
    tags = {m.get("image", "").split("@")[0].rpartition(":")[2][:7] for m, _v in n["image"] or []}
    return " and ".join(sorted(t for t in tags if t))


def helping(posts):
    """What waits for the creator on the help pages. posts: help_data.counts(), or None."""
    if posts is None:
        return '<p class="number">?</p><p class="soft small">The database does not let me see them yet.</p>'
    more = f'. <b class="look-at">{many(posts["reported"], "post")} reported</b>' if posts["reported"] else ""
    return (f'<p class="number"><a href="/help">{posts["open"]}</a></p>'
            f'<p class="soft small">{"post waits" if posts["open"] == 1 else "posts wait"} for an answer{more}</p>')


def home(people, n, now, links, env, posts=None):
    version, blind = version_of(n), n["alerts"] is None
    rows = checks(n, now, version)
    alerts = sorted({m.get("alertname", "?") for m, _v in n["alerts"] or []})
    if blind:
        icon, say, more = "warn", "I can't see how the server is doing", "Prometheus does not answer."
    elif alerts:
        icon, say, more = "warn", many(len(alerts), "thing") + (" needs" if len(alerts) == 1 else " need") + " a look", ". ".join(alerts)
    elif any(fine is False for name, _s, fine in rows if name != "Backup"):
        icon, say, more = "warn", "Something needs a look", ", ".join(name for name, _s, fine in rows if fine is False)
    elif any(fine is None for _n, _s, fine in rows):
        icon, say, more = "warn", "Not everything can be seen", ", ".join(name for name, _s, fine in rows if fine is None)
    else:
        icon, say, more = "ok", "All is well", ""
    health = "".join(
        f'<li><span class="icon {"ok" if fine else "warn"}"></span><span>{e(name)}</span>'
        f'<span class="{"soft" if fine else "look-at"}">{e(text)}<span class="unseen">, {"fine" if fine else "look at this"}</span></span></li>'
        for name, text, fine in rows)
    if n["hours"] is None:
        requests = '<p class="number">?</p><p class="soft small">Prometheus does not answer.</p>'
    else:
        hours = [(f"{dt.datetime.fromtimestamp(t - 3600, dt.timezone.utc):%H:%M} UTC", v, many(v, "request")) for t, v in n["hours"]]
        requests = (f'<p class="number">{sum(v for _t, v in n["hours"]):,.0f}</p>' + bars(hours, "Requests in each of the last 24 hours")
                    + '<p class="ends soft small"><span>24 hours ago</span><span>now</span></p>')
    groups = {}
    for link in links:
        groups.setdefault(link["group"], []).append(link)
    doors = "".join(
        f'<section class="wide"><h2>{e(group)}</h2><ul class="doors">' + "".join(
            f'<li><a href="{e(x["url"])}"{"" if x["url"].startswith("/") else " target=_blank rel=noreferrer"}><b>{e(x["name"])}</b>'
            f'<span class="soft small">{e(x.get("about", ""))}</span></a></li>' for x in some) + "</ul></section>"
        for group, some in groups.items())
    return page("Home", f"""<div class="look"><span class="icon big {icon}"></span><div><h1>{e(say)}</h1><p class="soft">{e(more)}</p></div></div>
<div class="tiles"><section><h2>Online now</h2><div data-live="/live/online">{online(people)}</div>
<h2>Help pages</h2>{helping(posts)}</section>
<section><h2>Requests in 24 hours</h2>{requests}</section>
<section class="wide"><h2>Health</h2><ul class="health">{health}</ul></section>{doors}</div>""", "/", env)


# ── people ──

def people(rows, total, looked, now, env, online_for):
    def row(p):
        on = p["used"] and p["used"] >= now - online_for
        return (f'<tr data-name="{e(p["nickname"].lower())}"><td><span class="dot{" on" if on else ""}"></span>'
                f'<a href="/people/{e(p["id"])}">{e(p["nickname"])}</a></td><td>{e(p["plan"])}</td><td>{date(p["created"])}</td>'
                f'<td>{"running" if on else ago(now - p["used"]) if p["used"] else "signed out"}</td><td class="right">{p["computers"]}</td>'
                f'<td class="right">{p["groups"]}</td><td class="right">{spent(p["minutes"])}</td><td class="right">{p["tasks"]}</td>'
                f'<td class="right">{size(p["bytes"])}</td></tr>')
    head = ("Nickname", "Plan", "Joined", "Last seen", "Computers", "Groups", "7 days", "Tasks done", "Synced")
    log = "".join(f'<tr><td>{r["at"]:%d %b %Y, %H:%M} UTC</td><td>{e(r["nickname"] or "an account that is gone")}</td><td>{e(r["who"])}</td></tr>'
                  for r in looked)
    return page("People", f"""<div class="head"><div><h1>{many(total, "account")}</h1>
<p class="soft">People without an account can't be counted: Day tells nobody about them.</p></div>
<div><label class="unseen" for="find">Find a nickname</label><input type="search" id="find" placeholder="Find a nickname" autocomplete="off"></div></div>
<div id="everybody">{table(head, map(row, rows), (4, 5, 6, 7, 8))}</div>
<details><summary>When somebody's tasks were opened here ({len(looked)})</summary>{table(("When", "Whose", "By"), [log]) if log else "<p>Never.</p>"}</details>""",
                "/people", env)


def person(p, now, env, online_for, shown=None):
    on = p["used"] and p["used"] >= now - online_for
    facts = (("Plan", p["plan"]), ("Joined", date(p["created"])),
             ("Last seen", "Day is running" if on else ago(now - p["used"]) if p["used"] else "signed out"),
             ("Computers", ", ".join(ago(now - c["used"]) for c in p["computers"]) or "none"),
             ("Synced", ", ".join(many(r["items"], KINDS.get(r["kind"], r["kind"])) for r in p["stored"]) + f' ({size(p["bytes"])})' if p["stored"] else "nothing"))
    days = p["days"]
    label = [f"{d['day'].day} {d['day']:%b}" for d in days]
    ends = f'<p class="ends soft small"><span>{label[0]}</span><span>{label[-1]}</span></p>'
    groups = [f'<tr><td>{e(g["name"])}</td><td>{"owner" if g["owns"] else "member"}</td><td class="right">{g["people"]}</td>'
              f'<td>{date(g["joined"])}</td></tr>' for g in p["groups"]]
    if shown is None:
        looked = f'Last opened {ago(now - p["looked"][0]["at"].timestamp())} by {e(p["looked"][0]["who"])}.' if p["looked"] else "Never opened so far."
        private = (f'<section class="private"><h2>Synced tasks and time</h2><p>These are private. Opening them is written down: who, when, and whose. '
                   f'{looked}</p><form method="post" action="/people/{e(p["id"])}/tasks"><button>Show them</button></form></section>')
    else:
        tasks, entries = shown
        private = ('<section class="private"><h2>Synced tasks and time</h2><p>This was written down.</p>'
                   + table(("Task", "", "Changed"), [f'<tr><td>{e(t["title"])}</td><td>{t["state"]}</td><td>{ago(now - t["changed"])}</td></tr>' for t in tasks])
                   + table(("Time spent on", "Started", "For"), [f'<tr><td>{e(x["title"])}</td><td>{e(x["start"][:16].replace("T", " "))}</td>'
                                                                f'<td>{spent(x["seconds"] / 60)}</td></tr>' for x in entries]) + "</section>")
    return page(p["nickname"], f"""<p><a href="/people">All people</a></p><h1><span class="dot{" on" if on else ""}"></span>{e(p["nickname"])}</h1>
<dl class="facts">{"".join(f"<div><dt>{name}</dt><dd>{e(value)}</dd></div>" for name, value in facts)}</dl>
<div class="tiles half"><section><h2>Tracked time</h2><p class="number">{spent(sum(d["minutes"] for d in days))}</p>
{bars([(x, d["minutes"], spent(d["minutes"])) for x, d in zip(label, days)], "Tracked time on each day")}{ends}</section>
<section><h2>Finished tasks</h2><p class="number">{sum(d["tasks"] for d in days)}</p>
{bars([(x, d["tasks"], many(d["tasks"], "task")) for x, d in zip(label, days)], "Finished tasks on each day", "teal")}{ends}</section>
<section class="wide"><h2>Groups</h2>{table(("Name", "", "People", "Since"), groups, (2,)) if groups else "<p>In no group.</p>"}</section>
<div class="wide">{private}</div></div>""", "/people", env)


# ── the database ──

BOX, GAP, LINE, HEAD = 250, 90, 22, 34


def drawing(tables):
    """The tables and what points at what: the ones that others belong to stand on the left, with the lonely ones under them."""
    where, level, heights = {}, levels(tables), {}
    for t in sorted(tables, key=lambda t: (level[t["name"]] is None, t["name"])):
        n = level[t["name"]] or 0
        y = heights.get(n, 30)
        where[t["name"]] = (n * (BOX + GAP) + 10, y, n)
        heights[n] = y + HEAD + LINE * len(t["columns"]) + 26
    lines, boxes = [], []
    for t in tables:
        x, y, n = where[t["name"]]
        rows = []
        for i, c in enumerate(t["columns"]):
            at = y + HEAD + LINE * i + 11
            rows.append(f'<text class="{"key" if c["key"] else ""}" x="{x + 12}" y="{at + 5}">{e(c["name"])}</text>'
                        f'<text class="type" x="{x + BOX - 12}" y="{at + 5}">{e(SHORT.get(c["type"], c["type"]))}</text>')
            if c["points"] in where and c["points"] != t["name"]:
                px, py, pn = where[c["points"]]
                to, turn = py + HEAD + 11, x - 14 - 7 * (len(lines) % 9)
                if pn == n - 1:
                    way = f"M{x} {at}H{turn}V{to}H{px + BOX}"
                else:                                               # over the tables in between
                    way = f"M{x} {at}H{turn}V{10 + 5 * (len(lines) % 3)}H{px + BOX + 12}V{to}H{px + BOX}"
                lines.append(f'<path d="{way}"><title>{e(t["name"])}.{e(c["name"])} belongs to {e(c["points"])}</title></path>')
        boxes.append(f'<g><title>{e(t["about"])}</title><rect class="box" x="{x}" y="{y}" width="{BOX}" height="{HEAD + LINE * len(t["columns"]) + 6}"/>'
                     f'<rect class="title" x="{x}" y="{y}" width="{BOX}" height="{HEAD - 6}"/>'
                     f'<text class="table" x="{x + 12}" y="{y + 19}">{e(t["name"])}</text>{"".join(rows)}</g>')
    wide, high = max((x for x, _y, _n in where.values()), default=0) + BOX + 10, max(heights.values(), default=0)
    return (f'<div class="scroll" tabindex="0" role="region" aria-label="Drawing of the tables"><svg class="map" width="{wide}" height="{high}" '
            f'viewBox="0 0 {wide} {high}" shape-rendering="crispEdges" role="img" aria-label="{len(tables)} tables and how they belong together. '
            f'The same is written below.">{"".join(lines)}{"".join(boxes)}</svg></div>')


SHORT = {"timestamp with time zone": "time", "bigint": "big number", "integer": "number", "double precision": "number"}


def database(tables, now, steps, slow, env):
    numbers = (("Size", size(now["bytes"])), ("Connections", f'{now["connections"]} of {now["most"]}'),
               ("Waiting for a lock", now["waiting"]), ("Deadlocks", now["deadlocks"]),
               ("Read from memory", SOFT if now["memory"] is None else f'{now["memory"]:.0%}'), ("Postgres", now["version"].split(" ")[0]))
    sizes = [f'<tr><td><a href="#{e(t["name"])}">{e(t["name"])}</a></td><td class="right">{t["rows"]:,}</td><td class="right">{size(t["bytes"])}</td></tr>'
             for t in sorted(tables, key=lambda t: -t["bytes"])]
    if slow is None:
        asked = "<p>This database doesn't keep that.</p>"
    elif not slow:
        asked = "<p>Nothing was asked yet.</p>"
    else:
        asked = table(("Question", "Times", "Each"), [f'<tr><td><code>{e(" ".join(q["query"].split())[:300])}</code></td><td class="right">{q["calls"]:,}</td>'
                                                       f'<td class="right">{q["ms"]:.1f} ms</td></tr>' for q in slow], (1, 2))
    words = "".join(
        f'<section id="{e(t["name"])}"><h3>{e(t["name"])}</h3><p>{e(t["about"])}</p>' + table(("Column", "Kind", "What it is"), [
            f'<tr><td>{e(c["name"])}</td><td>{e(SHORT.get(c["type"], c["type"]))}</td><td class="long">{e(c["about"])}'
            + (f' <a href="#{e(c["points"])}">{e(c["points"])}</a>' if c["points"] else "") + "</td></tr>" for c in t["columns"]]) + "</section>"
        for t in tables)
    ran = [f'<tr><td>{e(s["name"])}</td><td>{s["ran"]:%d %b %Y, %H:%M} UTC</td></tr>' for s in steps]
    return page("Database", f"""<h1>{many(len(tables), "table")}</h1><p class="soft">Drawn from the database just now. It shows how it is built, not what is in it.</p>
<dl class="facts">{"".join(f"<div><dt>{name}</dt><dd>{e(value)}</dd></div>" for name, value in numbers)}</dl>
<div class="tiles"><section class="wide"><h2>How it belongs together</h2>{drawing(tables)}</section>
<section><h2>Size of each</h2>{table(("Table", "Rows, about", "Size"), sizes, (1, 2))}</section>
<section><h2>What takes longest</h2>{asked}</section>
<section class="wide"><h2>Changes to the tables</h2>{table(("Step", "Ran"), ran)}</section>
<section class="wide words"><h2>What everything is</h2>{words}</section></div>""", "/database", env)


def sentence(title, text, env="production"):
    return page(title, f"<h1>{e(title)}</h1><p>{e(text)}</p>", env=env)
