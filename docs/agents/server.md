# The server is moving (December 2026)

For AI agents. Everything about how it works is in [server/README.md](../../server/README.md). What is happening:

- **Real users are still on the old setup**: SQLite in Docker Compose, run by `server/deploy/`. `main` already needs Postgres, so **don't deploy `main` with `server/deploy/push.sh`** until the move is done.
- **The new setup** is a small Kubernetes cluster (k3s) on one server, built from a second, private repo: `Ahmed-Idani/day-deploy`. Only the owner has it, usually in the folder next to this one. If you can open it, **read its `AGENTS.md` first**: it says what runs, what was decided and what went wrong before. If you can't, you don't need it for the app.

  | What | Where |
  |---|---|
  | The desktop app, the server's code, its tables, its image | this repo |
  | Terraform, Ansible, the cluster, encrypted secrets, dashboards and alerts | `day-deploy` |

  How a change travels: merge here → signed image → Argo CD puts it on staging, then production. Traefik lets the visitors in, Kyverno only lets images run that `main` of this repo signed. Nobody changes the server by hand.
- **The settings the server reads** (`DAY_*`, ports 8000 and 9000, `/health`) are used by `day-deploy` too. If you rename or add one, say so in the pull request.
- A merge to `main` that touches `server/` builds, scans and signs an image. Soon that will also deploy it, so treat such a merge as a release.
- **A change to the tables** is a new numbered file in `server/migrations/`, and it only adds things: the version before keeps running next to the new one.
- **Never** log or store an IP address, a nickname, a token or the name of a task, and never put one in a metric. The privacy page promises it.
- Nothing private goes in this repo: no addresses, no emails, no secrets, not even encrypted.
