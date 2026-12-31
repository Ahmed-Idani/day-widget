# Day's server

Optional. Day works without it, and sends it nothing until you sign in. On its pages the app has its new name, Parasang (`NAME` in `__init__.py`); settings, tables, addresses and cookies keep the old one.

It does four things: sign in with Google, sync your tasks and time between your computers, private groups with a weekly ranking, and a public help site.

**What it knows.** Google tells it only an id (the `openid` scope: no email, no name), and it keeps a keyed hash of that. It stores your synced tasks and entries in plain text, readable by you and by whoever runs the server. A group sees nicknames, minutes and the number of finished tasks, never what the tasks are. What you write on the help site is **public**, with a name you choose for it. `GET /me/export` gives you everything, `DELETE /me` removes it at once; it stays in the backups for up to 14 more days with a backup.

**Sync.** `POST /sync` takes changed items and returns what changed elsewhere, 500 at a time. The latest change of an item wins, and the server never looks inside one: how two versions become one is the app's job (`src/parasang/online/sync.py`). The answer carries the server's time (`now`), so a computer with a wrong clock does no harm, and the number of the copy (`copy`). `DELETE /sync` erases the copy and raises that number. The other computers see it and stop syncing, instead of deleting their tasks or sending everything again.

**The help site.** `/help`: questions, ideas and bugs. Everybody can read, writing needs an account. No JavaScript, plain text only. The browser signs in through the same Google client and the same `/auth/callback` as the app, and gets a cookie that works for `/help` and nowhere else (`web_sessions`, 30 days). A public name is chosen before the first post; the group nickname never shows up there. Limits: 10 posts, 60 replies and 20 reports a day per account, 15 forms a minute per account and 40 per address.

**The look.** `look/` has the stylesheet, our own pixel font (drawn from the letters of the app, same licence as the rest), the pictures, the logo and Google's button. `help_pages.py` serves it under names that change with the content, so browsers keep it for a year, and the policy allows our own address only. To change a file, just replace it. The logo is `look/logo.svg`; its height is `.logo` in `day.css`. The three `google-*.png` belong to Google and are exactly as in the `signin-assets.zip` of its [branding rules](https://developers.google.com/identity/branding-guidelines): never edit or resize them.

**The help desk.** This server has no admin. Deleting others' posts, changing states, answering as the maker of the app and blocking accounts happen in the control panel, an app of its own at an address of its own. It adds `help_admin.py` with one line:

```python
panel.include_router(help_admin.router(who, pool, url="https://panel.example", secret=..., public="https://day.example", overview="/"))
```

`who(request)` returns a short name for the log (no email), or None: then every address refuses. Checking who it is, with a signed token, is the panel's job. `pool` connects as the role `day_panel`, which can touch the help tables and nothing else: `psql "$DAY_DB" -v ON_ERROR_STOP=1 -f server/help_panel_role.sql`, after the migration, as the owner of the tables. Then give it a password with `\password day_panel`. The panel needs these files of `server/`: `__init__.py`, `help_admin.py`, `help_data.py`, `help_pages.py`, `db.py` and the folder `look/`. Its own pages can use the same look: `help_pages.frame(..., at="/help", panel=True, styles=[...])`, with the headers in `help_pages.HEADERS`.

| File | What's in it |
|---|---|
| `app.py` | Every address of the API, and who may use it |
| `db.py` | Postgres: connections, and who waits for whom |
| `migrations/`, `migrate.py` | The tables, as numbered steps |
| `from_sqlite.py` | The move from the SQLite file of before |
| `help.py` | The public help pages, and signing in to them |
| `help_data.py` | Posts, replies, names, limits: plain functions, for the pages and the panel |
| `help_pages.py`, `look/` | How the help pages look: one frame, one stylesheet, everything escaped |
| `help_admin.py`, `help_panel_role.sql` | The help desk for the control panel, and what its database role may do |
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
  --certificate-identity https://github.com/Ahmed-Idani/parasang/.github/workflows/image.yml@refs/heads/main
```

## The control panel

`server/panel/` is a small site for the person who runs the server: is all well, and who uses it. It only shows things. It ships in the same image (`uvicorn --factory server.panel.app:create_app`).

- **Who gets in:** one address (`PANEL_EMAIL`). It checks Google's signature on the login itself, on every request, also behind a gate that did so already.
- **Its own database login,** `day_panel`. `server/panel/access.sql` says what it may see, and `server.migrate` runs that after the migrations. Not the Google hashes, session tokens, sign-in codes or invite codes: Postgres refuses, and `server/tests/test_panel.py` checks.
- **Synced tasks** only come out through the function `panel.show`, which first writes down who asks and whose they are (`panel.looked`).
- **"Online"** means seen in the last 12 minutes. For that the server notes when a computer last asked for something, at most once a minute.
- Try it with made-up people only. Never put a real nickname or task in a screenshot, a log or an issue.

## Running it

This version needs Postgres and runs from the image that `Dockerfile` builds, for Parasang itself on a small Kubernetes cluster. The image has the website in it too (`server.site`).

**The old way.** What follows only runs the SQLite versions, up to 0.4.1. `./day build` refuses newer ones.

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
