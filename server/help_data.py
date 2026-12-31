"""The help site's posts, replies and names: plain functions on a connection.

Used by the public pages (help.py) and by the control panel (help_admin.py). What the
panel calls is at the end; its database role (panel/access.sql) can do that and no more.
What is not allowed ends as an HTTPException with a sentence people can read.
"""
import re
import unicodedata

import psycopg
from fastapi import HTTPException

from server import NAME

KINDS = ("question", "idea", "bug")
STATES = ("open", "answered", "done")
TITLE, BODY, REASON = 100, 4000, 300        # characters at most
PAGE, REPLIES = 20, 50                      # on one page
POSTS_A_DAY, REPLIES_A_DAY, REPORTS_A_DAY = 10, 60, 20
DAY, DOUBLE = 86400, 600                    # sent twice within ten minutes: a double click
# Nobody may pass for the creator of the app, also not under its old name, Day: not anywhere in a name, ...
RESERVED = (NAME, "creator", "admin", "moderator", "official", "makerofday", "daysupport", "dayteam", "ahmedidani")
# ... and not as a whole one
RESERVED_WHOLE = ("day", "support", "maker", "themaker", "ahmed", "help", "daywidget")

# Letters that draw nothing, although Unicode calls them letters or symbols
BLANK = "\u115f\u1160\u17b4\u17b5\u2800\u3164\uffa0"
# For these names, more things look alike than between two people
ALSO_ALIKE = str.maketrans("@4$5q69\u0261\u0251", "aassgggga")
JOINERS = "\u200c\u200d"                    # emoji, Persian and Indian scripts need them inside words


def clean_text(text, longest, lines=False, least=1, what="text"):
    """Plain text without characters that hide something or turn the direction around, or 422."""
    text = unicodedata.normalize("NFC", text)
    text = re.sub("\r\n?|[\u2028\u2029\x85]", "\n", text).replace("\t", "    ")
    out = []
    for ch in text:
        if ch == "\n" or ch in JOINERS or not (
                unicodedata.category(ch) in ("Cc", "Cf", "Cs", "Co") or ch in BLANK
                or "\U000e0100" <= ch <= "\U000e01ef" or "\u180b" <= ch <= "\u180f"):
            out.append(ch)
    text = "".join(out)
    text = re.sub(rf"(?<!\S)[{JOINERS}]+|[{JOINERS}]+(?!\S)|(?<=[{JOINERS}])[{JOINERS}]+", "", text)
    text = few_marks(text)
    if lines:
        text = re.sub(r"\n{3,}", "\n\n", re.sub(r"[^\S\n]+(?=\n|$)", "", text)).strip()
    else:
        text = " ".join(text.split())
    if len(text) < least or not any(ch.isalnum() for ch in text):
        raise HTTPException(422, f"The {what} is too short." if text else f"Write a {what} first.")
    if len(text) > longest:
        raise HTTPException(422, f"The {what} is too long: {len(text)} characters, {longest} at most.")
    return text


def few_marks(text):
    """At most four accents on one letter: more of them climb over the lines above and below."""
    out, marks = [], 0
    for ch in text:
        marks = marks + 1 if unicodedata.category(ch) in ("Mn", "Me") else 0
        if marks <= 4:
            out.append(ch)
    return "".join(out)


def one_of(value, allowed):
    if value not in allowed:
        raise HTTPException(422, f"Choose one: {', '.join(allowed)}.")
    return value


def gone(what="post"):
    return HTTPException(404, f"There is no such {what}. The wind took it, or somebody deleted it.")


# ── reading ──

def _where(kind=None, state=None, words="", reported=False, writer=None):
    parts, values = ["true"], []
    for column, value in (("p.kind", kind), ("p.state", state), ("p.user_id", writer)):
        if value:
            parts.append(f"{column} = %s")
            values.append(value)
    for word in words.split()[:6]:
        parts.append("strpos(lower(p.title || ' ' || p.body), lower(%s)) > 0")
        values.append(word)
    if reported:
        parts.append("EXISTS (SELECT 1 FROM help_reports x WHERE x.post = p.id)")
    return " AND ".join(parts), values


_POST = ("SELECT p.id, p.kind, p.title, p.body, p.state, p.created, p.changed, p.user_id, w.name, w.blocked, "
         "(SELECT count(*) FROM help_replies r WHERE r.post = p.id) replies, "
         "(SELECT count(*) FROM help_votes v WHERE v.post = p.id) votes, "
         "(SELECT count(*) FROM help_reports x WHERE x.post = p.id) reports "
         "FROM help_posts p JOIN help_people w ON w.user_id = p.user_id WHERE ")


def posts(con, page=1, size=PAGE, **filters):
    """(posts, are there older ones), newest first. filters: kind, state, words, reported, writer."""
    where, values = _where(**filters)
    rows = con.execute(f"{_POST}{where} ORDER BY p.id DESC LIMIT %s OFFSET %s",
                       (*values, size + 1, (page - 1) * size)).fetchall()
    return rows[:size], len(rows) > size


def post(con, number):
    row = con.execute(f"{_POST}p.id = %s", (number,)).fetchone()
    if row is None:
        raise gone()
    return row


def replies(con, number, page=1):
    """The replies to a post, oldest first."""
    return con.execute(
        "SELECT r.id, r.post, r.body, r.maker, r.created, r.changed, r.user_id, w.name, w.blocked, "
        "(SELECT count(*) FROM help_reports x WHERE x.reply = r.id) reports "
        "FROM help_replies r LEFT JOIN help_people w ON w.user_id = r.user_id "
        "WHERE r.post = %s ORDER BY r.id LIMIT %s OFFSET %s", (number, REPLIES, (page - 1) * REPLIES)).fetchall()


def reply(con, number):
    row = con.execute("SELECT * FROM help_replies WHERE id = %s", (number,)).fetchone()
    if row is None:
        raise gone("reply")
    return row


def pages_of(count):
    return max(1, -(-count // REPLIES))


# ── writing, as somebody with an account. Call these with the lock of that person (db.writing) ──

def set_name(con, user, name, looks, now):
    """Choose or change the public name. name is clean already; looks(name) is what it looks like."""
    like = looks(name)

    def rough(text):
        return re.sub(r"(.)\1+", r"\1", looks(text.casefold().translate(ALSO_ALIKE)))
    if rough(name) in map(rough, RESERVED_WHOLE) or any(rough(r) in rough(name) for r in RESERVED):
        raise HTTPException(422, f"This name could be taken for the creator of {NAME}. Pick another one.")
    not_blocked(con, user)
    try:
        con.execute("INSERT INTO help_people (user_id, name, looks, created) VALUES (%s, %s, %s, %s) "
                    "ON CONFLICT (user_id) DO UPDATE SET name = excluded.name, looks = excluded.looks",
                    (user, name, like, now))
    except psycopg.errors.UniqueViolation:
        raise HTTPException(409, "Somebody has a name like this. Pick another one.") from None


def not_blocked(con, user):
    """The row, or None before the first name. Held, so that blocking and writing take turns."""
    row = con.execute("SELECT name, blocked FROM help_people WHERE user_id = %s FOR SHARE", (user,)).fetchone()
    if row and row["blocked"] is not None:
        raise HTTPException(403, "This account can't write here any more. You can still read, "
                                 "and delete what you wrote.")
    return row


def may_write(con, user):
    if not_blocked(con, user) is None:
        raise HTTPException(422, "Choose a public name first.")


def _few(con, table, user, most, now, what):
    n = con.execute(f"SELECT count(*) n FROM {table} WHERE user_id = %s AND created > %s",
                    (user, now - DAY)).fetchone()["n"]
    if n >= most:
        raise HTTPException(429, f"That is enough for one day: {most} {what}. Go on tomorrow.")


def add_post(con, user, kind, title, body, now):
    """The number of the new post."""
    kind = one_of(kind, KINDS)
    title = clean_text(title, TITLE, least=3, what="title")
    body = clean_text(body, BODY, lines=True)
    may_write(con, user)
    twice = con.execute("SELECT id FROM help_posts WHERE user_id = %s AND created > %s AND title = %s AND body = %s",
                        (user, now - DOUBLE, title, body)).fetchone()
    if twice:
        return twice["id"]
    _few(con, "help_posts", user, POSTS_A_DAY, now, "posts")
    return con.execute("INSERT INTO help_posts (user_id, kind, title, body, created) VALUES (%s, %s, %s, %s, %s) "
                       "RETURNING id", (user, kind, title, body, now)).fetchone()["id"]


def add_reply(con, user, number, body, now):
    body = clean_text(body, BODY, lines=True)
    may_write(con, user)
    twice = con.execute("SELECT id FROM help_replies WHERE user_id = %s AND created > %s AND post = %s AND body = %s",
                        (user, now - DOUBLE, number, body)).fetchone()
    if twice:
        return twice["id"]
    _few(con, "help_replies", user, REPLIES_A_DAY, now, "replies")
    try:
        return con.execute("INSERT INTO help_replies (post, user_id, body, created) VALUES (%s, %s, %s, %s) "
                           "RETURNING id", (number, user, body, now)).fetchone()["id"]
    except psycopg.errors.ForeignKeyViolation:
        raise gone() from None


def mine(row, user):
    """row, if this person wrote it. Everybody may know that it exists, so: 403."""
    if row["user_id"] != user:
        raise HTTPException(403, "Only who wrote this can do that.")
    return row


def change_post(con, user, number, kind, title, body, now):
    mine(post(con, number), user)
    kind = one_of(kind, KINDS)
    title = clean_text(title, TITLE, least=3, what="title")
    body = clean_text(body, BODY, lines=True)
    may_write(con, user)
    con.execute("UPDATE help_posts SET kind = %s, title = %s, body = %s, changed = %s WHERE id = %s AND user_id = %s",
                (kind, title, body, now, number, user))


def change_reply(con, user, number, body, now):
    mine(reply(con, number), user)
    body = clean_text(body, BODY, lines=True)
    may_write(con, user)
    con.execute("UPDATE help_replies SET body = %s, changed = %s WHERE id = %s AND user_id = %s",
                (body, now, number, user))


def drop_post(con, user, number):
    """With all its replies. Somebody who is blocked can still do this."""
    mine(post(con, number), user)
    con.execute("DELETE FROM help_posts WHERE id = %s AND user_id = %s", (number, user))


def drop_reply(con, user, number):
    mine(reply(con, number), user)
    con.execute("DELETE FROM help_replies WHERE id = %s AND user_id = %s", (number, user))


def voted(con, user, number):
    return con.execute("SELECT 1 FROM help_votes WHERE post = %s AND user_id = %s", (number, user)).fetchone() is not None


def vote(con, user, number, on=True):
    """"Me too", or not any more. Twice counts once."""
    not_blocked(con, user)
    if post(con, number)["user_id"] == user:
        raise HTTPException(422, "This is your own post.")
    if not on:
        con.execute("DELETE FROM help_votes WHERE post = %s AND user_id = %s", (number, user))
        return
    try:
        con.execute("INSERT INTO help_votes (post, user_id) VALUES (%s, %s) ON CONFLICT DO NOTHING", (number, user))
    except psycopg.errors.ForeignKeyViolation:
        raise gone() from None


def report(con, user, number, answer, reason, now):
    """Tell the creator of the app about a post, or about a reply to it (answer)."""
    not_blocked(con, user)
    reason = clean_text(reason, REASON, what="reason") if reason.strip() else ""
    _few(con, "help_reports", user, REPORTS_A_DAY, now, "reports")
    try:
        con.execute("INSERT INTO help_reports (post, reply, user_id, reason, created) VALUES (%s, %s, %s, %s, %s) "
                    "ON CONFLICT DO NOTHING", (number, answer, user, reason, now))
    except psycopg.errors.ForeignKeyViolation:
        raise gone() from None


def everything(con, user):
    """All the help site knows about one person, for the export."""
    def all_of(sql):
        return [dict(r) for r in con.execute(sql, (user,))]
    return {"person": next(iter(all_of("SELECT name, blocked, created FROM help_people WHERE user_id = %s")), None),
            "posts": all_of("SELECT id, kind, title, body, state, created, changed FROM help_posts "
                            "WHERE user_id = %s ORDER BY id"),
            "replies": all_of("SELECT id, post, body, created, changed FROM help_replies WHERE user_id = %s ORDER BY id"),
            "me_too": all_of("SELECT post FROM help_votes WHERE user_id = %s ORDER BY post"),
            "reports": all_of("SELECT post, reply, reason, created FROM help_reports WHERE user_id = %s ORDER BY id"),
            "browsers": all_of("SELECT created FROM web_sessions WHERE user_id = %s ORDER BY created")}


# ── the control panel. `who` is the panel's name for the person, for the log ──

def _log(con, who, what, now, post=None, reply=None, person=None):
    con.execute("INSERT INTO help_log (who, what, post, reply, person, created) VALUES (%s, %s, %s, %s, %s, %s)",
                (who, what, post, reply, person, now))


def counts(con):
    return con.execute(
        "SELECT count(*) posts, count(*) FILTER (WHERE state = 'open') open, "
        "count(*) FILTER (WHERE state = 'answered') answered, count(*) FILTER (WHERE state = 'done') done, "
        "count(*) FILTER (WHERE kind = 'question') question, count(*) FILTER (WHERE kind = 'idea') idea, "
        "count(*) FILTER (WHERE kind = 'bug') bug, (SELECT count(*) FROM help_replies) replies, "
        "(SELECT count(DISTINCT post) FROM help_reports) reported, "
        "(SELECT count(*) FROM help_people WHERE blocked IS NOT NULL) blocked FROM help_posts").fetchone()


def reports(con, number):
    return con.execute("SELECT reply, reason, created FROM help_reports WHERE post = %s ORDER BY id LIMIT 100",
                       (number,)).fetchall()


def blocked(con):
    return con.execute("SELECT user_id, name, blocked FROM help_people WHERE blocked IS NOT NULL "
                       "ORDER BY blocked DESC LIMIT 500").fetchall()


def log(con, page=1, size=100):
    return con.execute("SELECT l.id, l.who, l.what, l.post, l.reply, l.person, w.name, l.created FROM help_log l "
                       "LEFT JOIN help_people w ON w.user_id = l.person ORDER BY l.id DESC LIMIT %s OFFSET %s",
                       (size, (page - 1) * size)).fetchall()


def set_state(con, who, number, state, now):
    one_of(state, STATES)
    with con.transaction():
        if not con.execute("UPDATE help_posts SET state = %s WHERE id = %s", (state, number)).rowcount:
            raise gone()
        _log(con, who, f"set to {state}", now, post=number)


def delete_post(con, who, number, now):
    with con.transaction():
        if not con.execute("DELETE FROM help_posts WHERE id = %s", (number,)).rowcount:
            raise gone()
        _log(con, who, "deleted post", now, post=number)


def delete_reply(con, who, number, now):
    """The number of the post it was under."""
    with con.transaction():
        row = con.execute("DELETE FROM help_replies WHERE id = %s RETURNING post", (number,)).fetchone()
        if row is None:
            raise gone("reply")
        _log(con, who, "deleted reply", now, post=row["post"], reply=number)
    return row["post"]


def clear_reports(con, who, number, now):
    """It is fine: forget what was reported about a post and its replies."""
    with con.transaction():
        if not con.execute("DELETE FROM help_reports WHERE post = %s", (number,)).rowcount:
            raise HTTPException(404, "Nothing is reported here.")
        _log(con, who, "cleared reports", now, post=number)


def answer(con, who, number, body, now, state=None):
    """A reply from the creator of the app. It belongs to no account. state: also change that."""
    body = clean_text(body, BODY, lines=True)
    with con.transaction():
        try:
            made = con.execute("INSERT INTO help_replies (post, maker, body, created) VALUES (%s, true, %s, %s) "
                               "RETURNING id", (number, body, now)).fetchone()["id"]
        except psycopg.errors.ForeignKeyViolation:
            raise gone() from None
        _log(con, who, "answered", now, post=number, reply=made)
        if state and post(con, number)["state"] != state:
            set_state(con, who, number, state, now)
    return made


def block(con, who, account, on, now):
    """Stop an account from writing, or let it write again."""
    with con.transaction():
        if not con.execute("UPDATE help_people SET blocked = %s WHERE user_id = %s",
                           (now if on else None, account)).rowcount:
            raise gone("person")
        _log(con, who, "blocked" if on else "unblocked", now, person=account)
