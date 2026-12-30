# AGENTS.md: read this before changing anything

Context for AI coding agents (Claude Code, Codex, Cursor, Copilot…) and the humans driving them. Day welcomes AI-written pull requests; this file is how to make one that gets merged.

**Read next:** [docs/architecture.md](docs/architecture.md) (modules, interfaces, the dependency rule). Users have their own [guide](docs/guide.md).

## What Day is

A desktop widget for today's tasks, on Linux, Windows and macOS. Tasks are stacked by priority (`!!!` `!!` `!`), unfinished ones roll over to tomorrow, and there's a streak, a progress ring and a history of every day. Every theme is animated pixel art. The default, **Deep Desert**, is Dune-inspired: a sandworm breaches when you finish a task. **Night Shift** has a small robot minding a server room.

Python 3.10+ and **Qt** (PySide6), one UI on every OS. Everything except the UI is plain Python with no toolkit. User data: one JSON file (`~/.local/share/day-widget/data.json` on Linux).

**Status (December 2026): moving from GTK to Qt.** The GTK UI is being removed and the Qt UI built to the plan in `docs/architecture.md`. Until that lands, some files below are still at their old place (`day_core.py`, `themes.py`, `pixel.py`, `nightshift.py` at the top level). Build new code in the new layout.

## Map

| Path | What's in it | Rule |
|---|---|---|
| `day_widget.py` | Entry point only | No logic. Existing installs call this file, keep its name. |
| `day/core.py` | `Store`: days, tasks, carry-over, streak, history, settings, window position, saving | Standard library only. Fully unit-tested. |
| `day/themes.py`, `day/look.py` | Palettes; the current look (theme, sizes, animations) | No UI imports. |
| `day/canvas.py`, `day/pixel.py` | The 8 drawing calls scenes may use; 5×7 font and shapes | No UI imports. |
| `day/scenes/` | Deep Desert, Night Shift, the `Scene` protocol and the `SCENES` registry | No UI imports, no timers. |
| `day/viewmodels.py` | What each page shows | No UI imports. Rules about *what* to show live here. |
| `day/updates.py`, `day/platform.py` | Updating; per-OS paths and start-at-login | Standard library only. |
| `day/qt/` | The UI: app, window, one module per page, widgets, the QPainter canvas | **The only place that imports PySide6.** Thin: turns view models into widgets. |
| `MANIFEST.txt` | The files that make up an installed app | The installer and the updater both read it. |
| `day/onlyone.py`, `day/preview.py` | One Day at a time on a data file; `day-widget --new` | Standard library only. |
| `requirements.txt` | PySide6, pinned with checksums (how to regenerate: in the file) | Change only on purpose, in its own PR. |
| `install.sh` | Linux installer: app, launcher, autostart; `--new` (venv, "Day (new)"), `--uninstall`, `--purge` | Must pass `shellcheck`. Never run as root. |
| `site/` | Install page, built by `site/build.sh` | Nothing loaded from other sites. Commands must match the README (a test checks). |
| `server/` | The optional server: sign-in, groups, sync, and how it is deployed | Own dependencies, never imported by the app. See `server/README.md`. |
| `docs/` | `architecture.md` (contributors), `guide.md` (users), screenshots | Keep both up to date with what you change. |
| `tests/` | Unit, scene contract, architecture, UI smoke, golden images | See "Run and test". |

## Run and test

```bash
python3 -m venv .venv && .venv/bin/pip install --require-hashes -r requirements.txt
.venv/bin/pip install pytest pyflakes                       # apart: requirements.txt has checksums
.venv/bin/python day_widget.py                              # run from the clone
.venv/bin/python -m day.qt.app                              # the Qt UI (today page so far)
QT_QPA_PLATFORM=offscreen .venv/bin/python -m pytest -q     # everything, no screen needed
.venv/bin/python -m pytest -q tests/test_core.py            # data model only, instant
.venv/bin/python -m pyflakes day_widget.py day tests        # lint, as CI does
DAY_WIDGET_DATA=/tmp/x.json DAY_WIDGET_THEME=desert QT_QPA_PLATFORM=offscreen \
  .venv/bin/python day_widget.py --snapshot /tmp/x.png today          # render to PNG
```

`--snapshot` views: `today`, `history`, `settings`; the Qt UI (`python -m day.qt.app --snapshot`) has `today`, `time`, `groups`, `settings` and no `DAY_WIDGET_PIXEL`. Env overrides (snapshots only): `DAY_WIDGET_THEME`, `DAY_WIDGET_SIZE=s|m|l`, `DAY_WIDGET_PIXEL=2|3|4`, `DAY_WIDGET_EVENT=worm|done`, `DAY_WIDGET_TODAY=YYYY-MM-DD`. **Look at the PNG** after any visual change; a passing test doesn't mean it looks right.

Golden images (`tests/golden/`) are compared on the reference system only: Ubuntu 24.04 with the PySide6 from `requirements.txt`. If your PR changes the look on purpose, regenerate them there with `DAY_WIDGET_UPDATE_GOLDEN=1` and show before/after.

Always set `DAY_WIDGET_DATA` to a temp file when experimenting: never touch the user's real data.

## Rules for a mergeable PR

1. **One thing per PR.** A bug fix, or a feature, or a theme. Not all three.
2. **Tests.** Every bug fix comes with a test that fails without it. Every new `Store` method or view-model rule gets unit tests, including edge cases (empty day, missing fields, clock going backwards, new year, time zone change).
3. **Never break existing data.** Old `data.json` files must keep loading. New fields are optional with defaults; `Store._load` cleans and validates whatever it reads. No migrations that drop information.
4. **Visual changes:** put a before/after screenshot in the PR description (use `--snapshot`).
5. **Dependencies.** At run time: Python 3.10+ and PySide6 (pinned in `requirements.txt`, installed into Day's own venv). Nothing else. A new runtime dependency needs a very good reason, explained in the PR. Tests may use pytest and pyflakes.
6. **Stay small and calm, and private.** The Qt UI has four pages with one main action each. A new page, button or setting has to replace something or earn its place. No telemetry, no notification spam, and Day is complete without an account. Without one, the only network traffic is the update check (one request a day to GitHub, on by default, off in Settings) and the download when the user updates, with nothing about the user in it: no ids, no data, only a generic `User-Agent: Day-widget/<version>`. Someone who signs in for groups sends their nickname, and minutes and finished tasks per day, never the name of a task. **Sync** (`day/sync.py`) does send tasks and time entries with their names, so it is a separate choice: off until the user turns it on after reading what is sent and that whoever runs the server can read it. A group never sees any of it. Sending anything more needs a new, clear choice by the user. Tests and `--snapshot` never touch the network.
7. **Respect the architecture.** Dependencies point down (see `docs/architecture.md`; a test checks). Logic goes in the plain-Python layers, never in `day/qt/`. A PR that changes a layer or an interface updates `docs/architecture.md`.
8. **Update the docs you affect.** A change users can see updates `docs/guide.md` (and the README if it's there). A change to how the code is organised updates this file or `docs/architecture.md`.
9. **Say what you didn't test**, e.g. "not tried on a real desktop", "only Linux", "only X11". Honesty gets PRs merged faster.

## The server is moving (December 2026)

Everything about how it works is in [server/README.md](server/README.md). What is happening:

- **Real users are still on the old setup**: SQLite in Docker Compose, run by `server/deploy/`. `main` already needs Postgres, so **don't deploy `main` with `push.sh`** until the move is done.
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

## Design rules

- **Deep Desert is original, Dune-*inspired* art.** Never add Dune names (characters, houses, places, the franchise's terms in UI text), quotes, logos, film stills or music. Generic desert things (dunes, moons, sandworms, spice-coloured light) are fine.
- Every theme is pixel art: the 5×7 font from `day/pixel.py` and integer pixel steps; no anti-aliased curves.
- Animations respect **Animations off**, and idle CPU stays near zero: a scene asks for frames only while something moves.
- English only for now.

## Known pitfalls (learned the hard way)

- **Don't show/hide widgets under the pointer on hover.** On X11 it loops enter/leave events and the cursor twitches. Change opacity instead (the × on a task row).
- **Don't keep the window below others with a toolkit flag** (GTK's `keep_below`, Qt's `WindowStaysOnBottomHint`) on Linux. GNOME's desktop-icons window then swallows every click. Lower the window when it loses focus instead. On Windows and macOS the Qt UI does use the flag (see `window_flags()` in `day/qt/window.py`); on Windows that is being tried on a real machine, on macOS not yet.
- **A second window must be a dialog on X11** (`WA_X11NetWmWindowTypeDialog`). GNOME keeps a Tool window, which the widget is, in front of the program's normal windows, even after `lower()`.
- **Qt counts a `Qt.Tool` window as no window** when deciding to quit: without `WA_QuitOnClose`, closing the widget (Alt+F4) leaves the program running unseen. A test checks it.
- **Cairo and Qt round translucent colours differently** (cairo down, Qt to the nearest), so colours drawn both ways may differ by up to 2; coverage and alpha may not. `tests/test_qt_painter.py` allows exactly that. Keep Qt's antialiasing off.
- **Linux + Wayland:** a window can't place itself there, so Day runs through XWayland (`QT_QPA_PLATFORM=xcb`) to remember where you put it. Keep it.
- Anything that reads today's list goes through `Store.tasks` / `ensure_today()` so carry-over runs first (see PR #1).
- `Store.set` checks types strictly: `True` is not `1`.
- **Changing carry-over, ids, `was`, `moved` or deleting?** Sync reads all of them. Read the top of `day/sync.py`, then run the storm for a while: `PYTHONPATH=.:tests python tests/sync_world.py 0 100 300` (three computers, random changes, random time offline; it says which seed fails).
- **Existing installs call `day_widget.py`** with the system Python. It must find Day's venv and restart itself in it, or every update to a new layout breaks people's widgets.

## Wanted

Open issues: Windows support (#2) and macOS support (#3). Look for `good first issue` and `theme` labels. Ask to be assigned before starting (see CONTRIBUTING.md) so two agents don't build the same thing. New themes are always welcome: a palette in `day/themes.py`, a scene in `day/scenes/` if it needs one, and screenshots of all three views.
