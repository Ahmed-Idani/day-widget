-- The public help site. Nothing here changes a table of before.
CREATE TABLE web_logins (
    state TEXT PRIMARY KEY, nonce TEXT NOT NULL, next TEXT NOT NULL, created BIGINT NOT NULL);
COMMENT ON TABLE web_logins IS 'Sign-ins under way in the browser, for ten minutes at most. The app has its own table, logins';
COMMENT ON COLUMN web_logins.state IS 'SHA-256 of the state sent to Google';
COMMENT ON COLUMN web_logins.nonce IS 'Has to come back in the id token';
COMMENT ON COLUMN web_logins.next IS 'The help page to go to afterwards';
COMMENT ON COLUMN web_logins.created IS 'When it started';

CREATE TABLE web_sessions (
    token TEXT PRIMARY KEY,
    user_id TEXT NOT NULL REFERENCES users ON DELETE CASCADE,
    created BIGINT NOT NULL);
CREATE INDEX web_sessions_user ON web_sessions (user_id);
COMMENT ON TABLE web_sessions IS 'One row per browser signed in to the help pages. Good for nothing else: no sync, no groups';
COMMENT ON COLUMN web_sessions.token IS 'SHA-256 of the cookie';
COMMENT ON COLUMN web_sessions.user_id IS 'Whose browser';
COMMENT ON COLUMN web_sessions.created IS 'When it signed in. Ends 30 days later';

CREATE TABLE help_people (
    user_id TEXT PRIMARY KEY REFERENCES users ON DELETE CASCADE,
    name TEXT NOT NULL, looks TEXT UNIQUE NOT NULL,
    blocked BIGINT, created BIGINT NOT NULL);
COMMENT ON TABLE help_people IS 'Who chose a public name, which has to happen before the first post';
COMMENT ON COLUMN help_people.user_id IS 'The account';
COMMENT ON COLUMN help_people.name IS 'Public. Never taken from the group nickname';
COMMENT ON COLUMN help_people.looks IS 'The name without what looks alike, so nobody passes for somebody else';
COMMENT ON COLUMN help_people.blocked IS 'When the maker of Day blocked them from writing. NULL: not blocked';
COMMENT ON COLUMN help_people.created IS 'When they first chose a name';

CREATE TABLE help_posts (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    user_id TEXT NOT NULL REFERENCES help_people ON DELETE CASCADE,
    kind TEXT NOT NULL CHECK (kind IN ('question', 'idea', 'bug')),
    title TEXT NOT NULL, body TEXT NOT NULL,
    state TEXT NOT NULL DEFAULT 'open' CHECK (state IN ('open', 'answered', 'done')),
    created BIGINT NOT NULL, changed BIGINT);
CREATE INDEX help_posts_user ON help_posts (user_id);
COMMENT ON TABLE help_posts IS 'What people ask, wish for or report. Public';
COMMENT ON COLUMN help_posts.id IS 'The number in the address';
COMMENT ON COLUMN help_posts.user_id IS 'Who wrote it. Never shown, only their public name';
COMMENT ON COLUMN help_posts.kind IS 'question, idea or bug';
COMMENT ON COLUMN help_posts.title IS 'One line of plain text';
COMMENT ON COLUMN help_posts.body IS 'Plain text';
COMMENT ON COLUMN help_posts.state IS 'open, answered or done. Set in the control panel';
COMMENT ON COLUMN help_posts.created IS 'When it was posted';
COMMENT ON COLUMN help_posts.changed IS 'When its writer last changed it. NULL: never';

CREATE TABLE help_replies (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    post BIGINT NOT NULL REFERENCES help_posts ON DELETE CASCADE,
    user_id TEXT REFERENCES help_people ON DELETE CASCADE,
    maker BOOLEAN NOT NULL DEFAULT false,
    body TEXT NOT NULL,
    created BIGINT NOT NULL, changed BIGINT,
    CONSTRAINT help_replies_writer CHECK (maker = (user_id IS NULL)));
CREATE INDEX help_replies_post ON help_replies (post, id);
CREATE INDEX help_replies_user ON help_replies (user_id);
COMMENT ON TABLE help_replies IS 'Answers to posts. Public';
COMMENT ON COLUMN help_replies.id IS 'Order of writing';
COMMENT ON COLUMN help_replies.post IS 'What it answers';
COMMENT ON COLUMN help_replies.user_id IS 'Who wrote it. NULL: the maker of Day, from the control panel';
COMMENT ON COLUMN help_replies.maker IS 'Shown as "the maker of Day". Never true for an account';
COMMENT ON COLUMN help_replies.body IS 'Plain text';
COMMENT ON COLUMN help_replies.created IS 'When it was written';
COMMENT ON COLUMN help_replies.changed IS 'When its writer last changed it. NULL: never';

CREATE TABLE help_votes (
    post BIGINT NOT NULL REFERENCES help_posts ON DELETE CASCADE,
    user_id TEXT NOT NULL REFERENCES users ON DELETE CASCADE,
    PRIMARY KEY (post, user_id));
CREATE INDEX help_votes_user ON help_votes (user_id);
COMMENT ON TABLE help_votes IS '"Me too", once per person and post. Only the number is shown';
COMMENT ON COLUMN help_votes.post IS 'The post';
COMMENT ON COLUMN help_votes.user_id IS 'The person';

CREATE TABLE help_reports (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    post BIGINT NOT NULL REFERENCES help_posts ON DELETE CASCADE,
    reply BIGINT REFERENCES help_replies ON DELETE CASCADE,
    user_id TEXT NOT NULL REFERENCES users ON DELETE CASCADE,
    reason TEXT NOT NULL, created BIGINT NOT NULL,
    UNIQUE NULLS NOT DISTINCT (post, reply, user_id));
CREATE INDEX help_reports_reply ON help_reports (reply);
CREATE INDEX help_reports_user ON help_reports (user_id);
COMMENT ON TABLE help_reports IS 'What people reported to the maker of Day. Only the control panel shows it';
COMMENT ON COLUMN help_reports.id IS 'Order of reporting';
COMMENT ON COLUMN help_reports.post IS 'The post, also when it is about a reply to it';
COMMENT ON COLUMN help_reports.reply IS 'The reply. NULL: it is about the post itself';
COMMENT ON COLUMN help_reports.user_id IS 'Who reported it. The control panel cannot read this';
COMMENT ON COLUMN help_reports.reason IS 'In their words. May be empty';
COMMENT ON COLUMN help_reports.created IS 'When';

CREATE TABLE help_log (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    who TEXT NOT NULL, what TEXT NOT NULL,
    post BIGINT, reply BIGINT,
    person TEXT REFERENCES help_people ON DELETE SET NULL,
    created BIGINT NOT NULL);
CREATE INDEX help_log_person ON help_log (person);
COMMENT ON TABLE help_log IS 'What was done in the control panel. Never the text that was deleted';
COMMENT ON COLUMN help_log.id IS 'Order of doing';
COMMENT ON COLUMN help_log.who IS 'The name the control panel has for who did it. No email';
COMMENT ON COLUMN help_log.what IS 'deleted post, deleted reply, set to done, answered, blocked and so on';
COMMENT ON COLUMN help_log.post IS 'Number of the post. It may be gone';
COMMENT ON COLUMN help_log.reply IS 'Number of the reply. It may be gone';
COMMENT ON COLUMN help_log.person IS 'Who was blocked or unblocked. NULL once their account is deleted';
COMMENT ON COLUMN help_log.created IS 'When';
