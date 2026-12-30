# The server

For AI agents. Everything about how it works is in [server/README.md](../../server/README.md). What else to know:

- **Real users are on the cluster** since 31 December 2026. A merge to `main` that touches `server/` or `site/` reaches them by itself in about 20 minutes: signed image, staging, then production. **Treat such a merge as a release.**
- **Never run `server/deploy/push.sh` against the real server.** That old setup (SQLite in Docker Compose) is stopped.
- **The cluster** is a small Kubernetes cluster (k3s) on one server, built from a second, private repo: `Ahmed-Idani/day-deploy`. Only the owner has it, usually in the folder next to this one. If you can open it, **read its `AGENTS.md` first**: it says what runs, what was decided and what went wrong before. If you can't, you don't need it for the app.

  | What | Where |
  |---|---|
  | The desktop app, the server's code, its tables, its image | this repo |
  | Terraform, Ansible, the cluster, encrypted secrets, dashboards and alerts | `day-deploy` |

  How a change travels: merge here → signed image → Argo CD puts it on staging, then production. Traefik lets the visitors in, Kyverno only lets images run that `main` of this repo signed. Nobody changes the server by hand.
- **The settings the server reads** (`DAY_*`, ports 8000 and 9000, `/health`) are used by `day-deploy` too. If you rename or add one, say so in the pull request.
- **A change to the tables** is a new numbered file in `server/migrations/`, and it only adds things: the version before keeps running next to the new one.
- **Never** log or store an IP address, a nickname, a token or the name of a task, and never put one in a metric. The privacy page promises it.
- Nothing private goes in this repo: no addresses, no emails, no secrets, not even encrypted.
