-- Times are seconds since 1970. `n` keeps the order in which rows came in.
CREATE TABLE users (
    id TEXT PRIMARY KEY,
    google TEXT UNIQUE NOT NULL,
    nickname TEXT NOT NULL,
    plan TEXT NOT NULL DEFAULT 'free',
    seq BIGINT NOT NULL DEFAULT 0,
    created BIGINT NOT NULL);
COMMENT ON TABLE users IS 'One row per account. No email and no name: Day never gets them.';
COMMENT ON COLUMN users.id IS 'Random id';
COMMENT ON COLUMN users.google IS 'HMAC of the Google id with DAY_SECRET, never the id itself';
COMMENT ON COLUMN users.nickname IS 'What the groups see. "Nomad 1234" until the person picks one';
COMMENT ON COLUMN users.plan IS 'free or plus: how many groups, members and bytes';
COMMENT ON COLUMN users.seq IS 'Counts the synced changes of this person';
COMMENT ON COLUMN users.created IS 'When the account was made';

CREATE TABLE sessions (
    token TEXT PRIMARY KEY,
    user_id TEXT NOT NULL REFERENCES users ON DELETE CASCADE,
    used BIGINT NOT NULL,
    n BIGINT GENERATED ALWAYS AS IDENTITY);
CREATE INDEX sessions_user ON sessions (user_id);
COMMENT ON TABLE sessions IS 'One row per signed-in computer, ten at most per person';
COMMENT ON COLUMN sessions.token IS 'SHA-256 of the token the computer holds';
COMMENT ON COLUMN sessions.user_id IS 'Whose computer';
COMMENT ON COLUMN sessions.used IS 'When it last asked for something, to the hour';
COMMENT ON COLUMN sessions.n IS 'Order of signing in';

CREATE TABLE logins (
    state TEXT PRIMARY KEY, challenge TEXT NOT NULL, app_state TEXT NOT NULL,
    port INTEGER NOT NULL, nonce TEXT NOT NULL, created BIGINT NOT NULL);
COMMENT ON TABLE logins IS 'Sign-ins under way, for ten minutes at most';
COMMENT ON COLUMN logins.state IS 'SHA-256 of the state sent to Google';
COMMENT ON COLUMN logins.challenge IS 'PKCE challenge of the app';
COMMENT ON COLUMN logins.app_state IS 'State of the app, handed back to it';
COMMENT ON COLUMN logins.port IS 'Where the app listens on 127.0.0.1';
COMMENT ON COLUMN logins.nonce IS 'Has to come back in the id token';
COMMENT ON COLUMN logins.created IS 'When it started';

CREATE TABLE codes (
    code TEXT PRIMARY KEY, user_id TEXT NOT NULL REFERENCES users ON DELETE CASCADE,
    challenge TEXT NOT NULL, created BIGINT NOT NULL);
CREATE INDEX codes_user ON codes (user_id);
COMMENT ON TABLE codes IS 'One-time codes on their way to the app, for a minute at most';
COMMENT ON COLUMN codes.code IS 'SHA-256 of the code';
COMMENT ON COLUMN codes.user_id IS 'Who signed in';
COMMENT ON COLUMN codes.challenge IS 'PKCE challenge: only the app that started can use the code';
COMMENT ON COLUMN codes.created IS 'When it was made';

CREATE TABLE teams (
    id TEXT PRIMARY KEY, name TEXT NOT NULL, invite TEXT UNIQUE NOT NULL,
    owner TEXT NOT NULL REFERENCES users ON DELETE CASCADE,
    goal INTEGER NOT NULL DEFAULT 0,
    created BIGINT NOT NULL);
CREATE INDEX teams_owner ON teams (owner);
COMMENT ON TABLE teams IS 'Groups';
COMMENT ON COLUMN teams.id IS 'Random id';
COMMENT ON COLUMN teams.name IS 'Name of the group';
COMMENT ON COLUMN teams.invite IS 'The code that lets people in';
COMMENT ON COLUMN teams.owner IS 'Who may change it. Goes to the oldest other member when the owner leaves';
COMMENT ON COLUMN teams.goal IS 'Minutes a week, together. 0: none';
COMMENT ON COLUMN teams.created IS 'When it was made';

CREATE TABLE members (
    team TEXT NOT NULL REFERENCES teams ON DELETE CASCADE,
    user_id TEXT NOT NULL REFERENCES users ON DELETE CASCADE,
    joined BIGINT NOT NULL,
    n BIGINT GENERATED ALWAYS AS IDENTITY,
    PRIMARY KEY (team, user_id));
CREATE INDEX members_user ON members (user_id);
COMMENT ON TABLE members IS 'Who is in which group';
COMMENT ON COLUMN members.team IS 'The group';
COMMENT ON COLUMN members.user_id IS 'The person';
COMMENT ON COLUMN members.joined IS 'Since when. The group sees the days from the one before on';
COMMENT ON COLUMN members.n IS 'Order of joining';

CREATE TABLE totals (
    user_id TEXT NOT NULL REFERENCES users ON DELETE CASCADE,
    day DATE NOT NULL, minutes INTEGER NOT NULL, tasks INTEGER NOT NULL,
    PRIMARY KEY (user_id, day));
COMMENT ON TABLE totals IS 'Per person and day. The only thing a group sees';
COMMENT ON COLUMN totals.user_id IS 'The person';
COMMENT ON COLUMN totals.day IS 'The day, where the person is';
COMMENT ON COLUMN totals.minutes IS 'Tracked minutes';
COMMENT ON COLUMN totals.tasks IS 'Finished tasks: how many, never which';

CREATE TABLE items (
    user_id TEXT NOT NULL REFERENCES users ON DELETE CASCADE,
    kind TEXT NOT NULL, id TEXT NOT NULL, seq BIGINT NOT NULL,
    changed BIGINT NOT NULL, body TEXT,
    PRIMARY KEY (user_id, kind, id));
CREATE INDEX items_seq ON items (user_id, seq);
COMMENT ON TABLE items IS 'Synced tasks and time entries, only for their owner';
COMMENT ON COLUMN items.user_id IS 'The owner';
COMMENT ON COLUMN items.kind IS 'task, entry or estimate';
COMMENT ON COLUMN items.id IS 'Id made by the app';
COMMENT ON COLUMN items.seq IS 'users.seq when it was stored: computers ask for what came after';
COMMENT ON COLUMN items.changed IS 'Milliseconds since 1970. The latest change wins';
COMMENT ON COLUMN items.body IS 'JSON the server never looks into. NULL: deleted';

CREATE TABLE erased (
    user_id TEXT PRIMARY KEY REFERENCES users ON DELETE CASCADE, times INTEGER NOT NULL);
COMMENT ON TABLE erased IS 'How often somebody erased their synced copy';
COMMENT ON COLUMN erased.user_id IS 'The person';
COMMENT ON COLUMN erased.times IS 'Computers that know another number stop syncing';
