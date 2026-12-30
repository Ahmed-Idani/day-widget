# Day's server

Optional. Day works without it, and sends it nothing until you sign in.

It does three things: sign in with Google, sync your tasks and time between your computers, and private groups with a weekly ranking.

**What it knows.** Google tells it only an id (the `openid` scope: no email, no name), and it keeps a keyed hash of that. It stores your synced tasks and entries in plain text, readable by you and by whoever runs the server. A group sees nicknames, minutes and the number of finished tasks, never what the tasks are. `GET /me/export` gives you everything, `DELETE /me` removes it at once; it stays in the backups for up to 14 more days with a backup.

**Sync.** `POST /sync` takes changed items and returns what changed elsewhere, 500 at a time. The latest change of an item wins, and the server never looks inside one: how two versions become one is the app's job (`day/sync.py`). The answer carries the server's time (`now`), so a computer with a wrong clock does no harm, and the number of the copy (`copy`). `DELETE /sync` erases the copy and raises that number. The other computers see it and stop syncing, instead of deleting their tasks or sending everything again.

| File | What's in it |
|---|---|
| `app.py` | Every address of the API, and who may use it |
| `db.py` | Postgres: connections, and who waits for whom |
| `migrations/`, `migrate.py` | The tables, as numbered steps |
| `from_sqlite.py` | The move from the SQLite file of before |
| `google.py` | OpenID Connect |
| `metrics.py` | Numbers for the dashboard, on a port of its own |
| `deploy/` | How it runs: containers, environments, dashboard |

```bash
.venv/bin/pip install -r server/requirements.txt pytest httpx
.venv/bin/python -m pytest -q server/tests tests/test_sync.py
```

The tests need a real Postgres. They start one with Docker by themselves; or set `DAY_TEST_PG=postgresql://…`.

**Database.** `DAY_DB` is the address (`postgresql://…`), or empty for the usual `PGHOST`, `PGUSER` and so on. `python -m server.migrate` makes or updates the tables, and the server doesn't start before that. To change a table, add `migrations/0002_what.sql`; a step that ran is never edited. The version before keeps running while a new one goes out, so a step only adds things.

**More than one copy.** Everything the copies have to agree on is in Postgres, with a lock where they count or compare first (`db.writing`). The limits per minute are the exception: each copy counts in memory, because that way nobody's address is ever written down.

**The image.** `.github/workflows/image.yml` builds it for amd64 and arm64 on each merge to main that touches `server/`, and puts it on GHCR as `day-server:<commit>`. It is scanned first and signed last, so an image with a known hole stays unsigned. To check one yourself:

```bash
cosign verify ghcr.io/ahmed-idani/day-server:COMMIT \
  --certificate-oidc-issuer https://token.actions.githubusercontent.com \
  --certificate-identity https://github.com/Ahmed-Idani/day-widget/.github/workflows/image.yml@refs/heads/main
```

## The control panel

`server/panel/` is a small site for the person who runs the server: is all well, and who uses it. It only shows things. It ships in the same image (`uvicorn --factory server.panel.app:create_app`).

- **Who gets in:** one address (`PANEL_EMAIL`). It checks Google's signature on the login itself, on every request, also behind a gate that did so already.
- **Its own database login,** `day_panel`. `server/panel/access.sql` says what it may see, and `server.migrate` runs that after the migrations. Not the Google hashes, session tokens, sign-in codes or invite codes: Postgres refuses, and `server/tests/test_panel.py` checks.
- **Synced tasks** only come out through the function `panel.show`, which first writes down who asks and whose they are (`panel.looked`).
- **"Online"** means seen in the last 12 minutes. For that the server notes when a computer last asked for something, at most once a minute.
- Try it with made-up people only. Never put a real nickname or task in a screenshot, a log or an issue.

## Running it

**Moving.** What follows is how the SQLite versions run. `./day build` refuses newer ones: they run on the cluster, and the old containers stay as they are until everybody has moved.

Three environments on one machine, each with its own database, secret and network. The image that passed on testing is the one that goes to staging, then to production; nothing is built twice.

```bash
DAY_SSH=user@host server/deploy/push.sh     # from your computer: testing gets your last commit
./day promote staging                       # on the server, in ~/day: runs the smoke test first
./day promote production                    # backs up first; goes back by itself if it doesn't start
```

`./day` alone lists the other commands: `status`, `domain`, `google`, `monitoring`, `backup`, `nightly`, `restore`, `logs`. `deploy/harden.sh` closes the firewall and tightens SSH, and undoes itself unless you confirm from a second connection.

Not done yet: copies of the backups on another machine. `./day newest-backup > file` gives you one.

Keep `env/production.env` somewhere safe too. Without its `DAY_SECRET` a restored database can't recognise anybody: every person would get a new, empty account.

A restore brings back everything as it was that night, also accounts deleted and computers signed out since then. Delete those accounts again.
