"""What the panel knows about people. It has its own login (access.sql) that can't see more than this."""
import json

ONLINE = 12 * 60        # Day asks for something every few minutes: seen in the last 12 means it runs
WEEKS = 8

LIST = """
SELECT u.id, u.nickname, u.plan, u.created, s.used, coalesce(s.computers, 0) AS computers,
       coalesce(m.groups, 0) AS groups, coalesce(t.minutes, 0) AS minutes, coalesce(t.tasks, 0) AS tasks,
       coalesce(i.bytes, 0)::bigint AS bytes
FROM users u
LEFT JOIN (SELECT user_id, max(used) AS used, count(*) AS computers FROM sessions GROUP BY user_id) s ON s.user_id = u.id
LEFT JOIN (SELECT user_id, count(*) AS groups FROM members GROUP BY user_id) m ON m.user_id = u.id
LEFT JOIN (SELECT user_id, sum(minutes) AS minutes, sum(tasks) AS tasks FROM totals
           WHERE day > to_timestamp(%(now)s)::date - 7 GROUP BY user_id) t ON t.user_id = u.id
LEFT JOIN (SELECT user_id, sum(bytes) AS bytes FROM panel.stored GROUP BY user_id) i ON i.user_id = u.id
"""


def online(con, now):
    """Who has Day running, the longest there first."""
    return con.execute(
        "SELECT u.id, u.nickname, max(s.used) AS used FROM users u JOIN sessions s ON s.user_id = u.id "
        "WHERE s.used >= %s GROUP BY u.id, u.nickname, u.created ORDER BY u.created, u.id", (now - ONLINE,)).fetchall()


def everybody(con, now):
    return con.execute(LIST + "ORDER BY s.used DESC NULLS LAST, u.created DESC LIMIT 2000", {"now": now}).fetchall()


def count(con):
    return con.execute("SELECT count(*) AS n FROM users").fetchone()["n"]


def person(con, who, now):
    """Everything about one person except the tasks, or None."""
    row = con.execute(LIST + "WHERE u.id = %(who)s", {"now": now, "who": who}).fetchone()
    if row is None:
        return None
    row["computers"] = con.execute("SELECT used FROM sessions WHERE user_id = %s ORDER BY used DESC", (who,)).fetchall()
    row["groups"] = con.execute(
        "SELECT t.name, t.owner = m.user_id AS owns, m.joined, (SELECT count(*) FROM members x WHERE x.team = t.id) AS people "
        "FROM members m JOIN teams t ON t.id = m.team WHERE m.user_id = %s ORDER BY m.joined, m.n", (who,)).fetchall()
    row["days"] = con.execute(
        "SELECT d::date AS day, coalesce(t.minutes, 0) AS minutes, coalesce(t.tasks, 0) AS tasks "
        "FROM generate_series(to_timestamp(%s)::date - %s, to_timestamp(%s)::date, interval '1 day') d "
        "LEFT JOIN totals t ON t.day = d::date AND t.user_id = %s ORDER BY d", (now, WEEKS * 7 - 1, now, who)).fetchall()
    row["stored"] = con.execute("SELECT kind, items, bytes::bigint AS bytes FROM panel.stored WHERE user_id = %s ORDER BY kind",
                                (who,)).fetchall()
    row["looked"] = con.execute("SELECT at, who FROM panel.looked WHERE person = %s ORDER BY n DESC LIMIT 20", (who,)).fetchall()
    return row


def show(con, asks, whose):
    """The tasks and time entries of one person. The database writes down that somebody looked."""
    tasks, entries = [], []
    for r in con.execute("SELECT * FROM panel.show(%s, %s)", (asks, whose)).fetchall():
        try:
            body = json.loads(r["body"])
            if r["kind"] == "task":
                end = body["end"][0]
                tasks.append({"title": str(body["title"][0]), "changed": r["changed"] // 1000,
                              "state": "open" if not end else "done" if end[1] else "dropped"})
            elif r["kind"] == "entry":
                what, (start, seconds) = body["what"][0], body["when"][0]
                entries.append({"title": str(what[0]), "start": str(start), "seconds": int(seconds)})
        except (ValueError, KeyError, TypeError, IndexError):
            continue                    # from another version of the app: leave it out
    entries.sort(key=lambda e: e["start"], reverse=True)
    return tasks, entries


def looked(con):
    return con.execute("SELECT l.at, l.who, l.person, u.nickname FROM panel.looked l LEFT JOIN users u ON u.id = l.person "
                       "ORDER BY l.n DESC LIMIT 50").fetchall()
