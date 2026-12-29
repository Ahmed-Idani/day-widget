# Day's server

Optional. Day works without it, and sends it nothing until you sign in.

It does three things: sign in with Google, sync your tasks and time between your computers, and private groups with a weekly ranking.

**What it knows.** Google tells it only an id (the `openid` scope: no email, no name), and it keeps a keyed hash of that. It stores your synced tasks and entries in plain text, readable by you and by whoever runs the server. A group sees nicknames, minutes and the number of finished tasks, never what the tasks are. `GET /me/export` gives you everything, `DELETE /me` removes it at once; it stays in the backups for up to 14 more days with a backup.

| File | What's in it |
|---|---|
| `app.py` | Every address of the API, and who may use it |
| `db.py` | The tables. SQLite, one file |
| `google.py` | OpenID Connect |
| `metrics.py` | Numbers for the dashboard, on a port of its own |
| `backup.py` | A consistent copy of the running database |
| `deploy/` | How it runs: containers, environments, dashboard |

```bash
.venv/bin/pip install -r server/requirements.txt pytest httpx
.venv/bin/python -m pytest -q server/tests
```

## Running it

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
