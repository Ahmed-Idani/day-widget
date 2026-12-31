-- What the panel may do with the database: look, and look after the help pages. server.migrate runs this after
-- the migrations, as the owner of the tables, if there is a login day_panel. Safe to run again.
GRANT USAGE ON SCHEMA public TO day_panel;
REVOKE ALL ON users, sessions, logins, codes, teams, members, totals, items, erased, schema_migrations FROM day_panel;
GRANT SELECT (id, nickname, plan, created) ON users TO day_panel;             -- not the Google hash
GRANT SELECT (user_id, used, n) ON sessions TO day_panel;                     -- not the tokens
GRANT SELECT (id, name, owner, goal, created) ON teams TO day_panel;          -- not the invite codes
GRANT SELECT ON members, totals, schema_migrations TO day_panel;
-- nothing on logins and codes, and nothing on items: only the two ways below

-- The help pages: the creator answers, deletes and blocks. Nobody's words can be changed.
REVOKE ALL ON help_posts, help_replies, help_people, help_votes, help_reports, help_log FROM day_panel;
GRANT SELECT, DELETE ON help_posts TO day_panel;
GRANT UPDATE (state) ON help_posts TO day_panel;
GRANT SELECT, DELETE ON help_replies TO day_panel;
GRANT INSERT (post, maker, body, created) ON help_replies TO day_panel; -- no user_id: only as the creator
GRANT SELECT (user_id, name, blocked, created) ON help_people TO day_panel;
GRANT UPDATE (blocked) ON help_people TO day_panel;
GRANT SELECT (post) ON help_votes TO day_panel;                         -- how many, not who
GRANT SELECT (id, post, reply, reason, created), DELETE ON help_reports TO day_panel;       -- not who
GRANT SELECT, INSERT (who, what, post, reply, person, created) ON help_log TO day_panel;    -- never changed

CREATE SCHEMA IF NOT EXISTS panel;
REVOKE ALL ON SCHEMA panel FROM PUBLIC;
GRANT USAGE ON SCHEMA panel TO day_panel;

CREATE TABLE IF NOT EXISTS panel.looked (
    n BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    at TIMESTAMPTZ NOT NULL DEFAULT now(),
    who TEXT NOT NULL,
    person TEXT REFERENCES public.users ON DELETE SET NULL);
CREATE INDEX IF NOT EXISTS looked_person ON panel.looked (person);
COMMENT ON TABLE panel.looked IS 'Every time somebody opened the synced tasks of a person in the panel';
COMMENT ON COLUMN panel.looked.n IS 'Order';
COMMENT ON COLUMN panel.looked.at IS 'When';
COMMENT ON COLUMN panel.looked.who IS 'Who looked: the address they signed in with';
COMMENT ON COLUMN panel.looked.person IS 'Whose tasks. Empty when that account was deleted since';
REVOKE ALL ON panel.looked FROM day_panel;
GRANT SELECT ON panel.looked TO day_panel;

-- How much is synced, without what.
CREATE OR REPLACE VIEW panel.stored AS
    SELECT user_id, kind, count(*) AS items, sum(octet_length(body)) AS bytes, max(changed) AS changed
    FROM public.items WHERE body IS NOT NULL GROUP BY user_id, kind;
COMMENT ON VIEW panel.stored IS 'How much each person syncs, never what';
REVOKE ALL ON panel.stored FROM day_panel;
GRANT SELECT ON panel.stored TO day_panel;

-- The only way to the tasks themselves. It writes down who asked before it gives anything.
CREATE OR REPLACE FUNCTION panel.show(asks TEXT, whose TEXT)
    RETURNS TABLE (kind TEXT, changed BIGINT, body TEXT)
    LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, pg_temp AS $$
BEGIN
    IF coalesce(asks, '') = '' THEN RAISE EXCEPTION 'who is asking?'; END IF;
    INSERT INTO panel.looked (who, person) VALUES (asks, whose);
    RETURN QUERY SELECT i.kind, i.changed, i.body FROM public.items i
        WHERE i.user_id = whose AND i.body IS NOT NULL ORDER BY i.changed DESC LIMIT 1000;
END $$;
COMMENT ON FUNCTION panel.show IS 'The synced items of one person, and a line in panel.looked';
REVOKE ALL ON FUNCTION panel.show FROM PUBLIC;
GRANT EXECUTE ON FUNCTION panel.show TO day_panel;
