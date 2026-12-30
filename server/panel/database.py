"""What the panel knows about the database: how it is built and how it is doing, never what is in it.

Everything comes from Postgres itself when the page is opened, so after a release that changes the
tables the drawing is right by itself.
"""

TABLES = """
SELECT c.oid::bigint AS oid, c.relname AS name, coalesce(obj_description(c.oid, 'pg_class'), '') AS about,
       pg_total_relation_size(c.oid) AS bytes, coalesce(s.n_live_tup, 0) AS rows
FROM pg_class c LEFT JOIN pg_stat_all_tables s ON s.relid = c.oid
WHERE c.relnamespace = 'public'::regnamespace AND c.relkind IN ('r', 'p') ORDER BY c.relname
"""
COLUMNS = """
SELECT a.attrelid::bigint AS oid, a.attname AS name, format_type(a.atttypid, a.atttypmod) AS type, a.attnotnull AS needed,
       coalesce(col_description(a.attrelid, a.attnum), '') AS about,
       EXISTS (SELECT 1 FROM pg_constraint k WHERE k.conrelid = a.attrelid AND k.contype = 'p' AND a.attnum = ANY (k.conkey)) AS key,
       (SELECT f.relname FROM pg_constraint k JOIN pg_class f ON f.oid = k.confrelid
        WHERE k.conrelid = a.attrelid AND k.contype = 'f' AND a.attnum = ANY (k.conkey) ORDER BY k.oid LIMIT 1) AS points
FROM pg_attribute a JOIN pg_class c ON c.oid = a.attrelid
WHERE c.relnamespace = 'public'::regnamespace AND c.relkind IN ('r', 'p') AND a.attnum > 0 AND NOT a.attisdropped
ORDER BY a.attrelid, a.attnum
"""
NOW = """
SELECT pg_database_size(current_database()) AS bytes, current_setting('server_version') AS version,
       (SELECT count(*) FROM pg_stat_activity WHERE backend_type = 'client backend') AS connections,
       current_setting('max_connections')::int AS most,
       (SELECT count(*) FROM pg_locks WHERE NOT granted) AS waiting,
       d.deadlocks, d.blks_hit::float8 / nullif(d.blks_hit + d.blks_read, 0) AS memory
FROM pg_stat_database d WHERE d.datname = current_database()
"""


def tables(con):
    """[{name, about, bytes, rows, columns: [{name, type, needed, about, key, points}]}]"""
    out = [dict(t, columns=[]) for t in con.execute(TABLES).fetchall()]
    by = {t["oid"]: t["columns"] for t in out}
    for c in con.execute(COLUMNS).fetchall():
        if c["oid"] in by:
            by[c["oid"]].append(c)
    return out


def now(con):
    return con.execute(NOW).fetchone()


def steps(con):
    return con.execute("SELECT name, ran FROM schema_migrations ORDER BY version DESC").fetchall()


def slow(con):
    """What Day asked and how long it took, without the values. None: this database doesn't keep that."""
    if con.execute("SELECT to_regprocedure('watch.slow()') IS NOT NULL AS there").fetchone()["there"]:
        return con.execute("SELECT * FROM watch.slow()").fetchall()     # made by day-deploy
    return None


def levels(found):
    """{table: how many steps it is away from one that points at nothing}, and None if nothing points at all."""
    points = {t["name"]: {c["points"] for c in t["columns"] if c["points"]} - {t["name"]} for t in found}
    linked = {name for name, to in points.items() if to} | {x for to in points.values() for x in to}

    def level(name, seen=()):
        return 1 + max((level(x, (*seen, name)) for x in points.get(name, ()) if x not in seen), default=-1)
    return {name: level(name) if name in linked else None for name in points}
