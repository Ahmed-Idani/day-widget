-- What the control panel may do with the database: the help site, and nothing else.
-- Run it as the owner of the tables, after server.migrate. Safe to run again:
--     psql "$DAY_DB" -v ON_ERROR_STOP=1 -f server/help_panel_role.sql
-- It sets no password. Do that once, by hand: \password day_panel
DO $$ BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'day_panel') THEN
        CREATE ROLE day_panel LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS;
    END IF;
END $$;
GRANT USAGE ON SCHEMA public TO day_panel;
-- An earlier version of this file may have given more. This also takes back rights on columns.
REVOKE ALL ON help_posts, help_replies, help_people, help_votes, help_reports, help_log FROM day_panel;

GRANT SELECT, DELETE ON help_posts TO day_panel;
GRANT UPDATE (state) ON help_posts TO day_panel;                        -- not what somebody wrote
GRANT SELECT, DELETE ON help_replies TO day_panel;
GRANT INSERT (post, maker, body, created) ON help_replies TO day_panel; -- no user_id: only as the maker of Day
GRANT SELECT (user_id, name, blocked, created) ON help_people TO day_panel;
GRANT UPDATE (blocked) ON help_people TO day_panel;
GRANT SELECT (post) ON help_votes TO day_panel;                         -- how many, not who
GRANT SELECT (id, post, reply, reason, created), DELETE ON help_reports TO day_panel;       -- not who
GRANT SELECT, INSERT (who, what, post, reply, person, created) ON help_log TO day_panel;    -- never changed
