# AGENTS.md: read this before changing anything

Context for AI coding agents (Claude Code, Codex, Cursor, Copilot…) and the humans driving them. Parasang welcomes AI-written pull requests; this file is how to make one that gets merged.

**Read next:** [docs/architecture.md](docs/architecture.md) (modules, interfaces, the dependency rule). Users have their own [guide](docs/guide.md).

## What Parasang is

A focus timer that lives on the desktop, on Linux and Windows. One big time and one START button; the hours you focus become a journey through 20 places. Every theme is animated pixel art. The default is **Desert**, which follows the journeys of Ibn Battuta (`docs/design/story.md`).

Python 3.10+ and **Qt** (PySide6), one UI on every OS. Everything except the UI is plain Python with no toolkit.

**It was called Day up to 0.4.1**, and was a list of tasks. People see the new name. The old one stays wherever installed versions or their installers look for it, so don't tidy it up: the folder `parasang`, `src/parasang/__main__.py`, the desktop ids, the `DAY_*` variables, the server's addresses, and `parasang-vX.Y.Z.tar.gz` in a release. The old tasks stay in the file, untouched.

## Map

| Path | What's in it | Rule |
|---|---|---|
| `src/parasang/__main__.py` | Entry point only | No logic. Existing installs call this file, keep its name. |
| `src/parasang/timer/store.py` | `Store`: settings, window position, saving, and the tasks of older versions | Standard library only. Fully unit-tested. |
| `src/parasang/timer/` | The time entries, the timer, the week, the daily goal, the stories, the CSV | Standard library only. |
| `src/parasang/art/` | The look (theme, sizes, animations), the 5×7 font, the 8 drawing calls a scene may use (`repaint.py`) | No UI imports. |
| `src/parasang/scenes/` | The six themes and the list of them, `THEMES` in `__init__.py` | No UI imports, no timers. |
| `src/parasang/timer/focus.py`, `src/parasang/pages/desk.py` | The timer, and what the timer page shows and does | No UI imports. Rules about *what* to show live here. |
| `src/parasang/pages/` | Where things are on each page, what a click does | No UI imports. One main thing on each page. |
| `src/parasang/system/updates.py`, `src/parasang/system/install.py` | Is there a new release, download, verify; put it in place | Standard library only. Read "An update never leaves…" in `docs/architecture.md` first. |
| `src/parasang/system/platform.py` | Per-OS paths and facts | Standard library only. |
| `src/parasang/system/tray.py` | The icon in the top bar or the taskbar: its menu, its states, when a hidden window comes back | Standard library only. |
| `assets/logo/` | The pictures of that icon, `tray-STATE-INK-SIZE.png` | Another logo replaces the files and keeps the names. |
| `src/parasang/qt/` | The UI: app, window, the card with its buttons, the QPainter canvas | **The only place that imports PySide6.** Thin: it paints what the pages say. |
| `MANIFEST.txt` | The files that make up an installed app | The installer and the updater both read it. |
| `src/parasang/system/windows.py`, `install.ps1` | Everything that only Windows needs: start, Start menu, login, uninstall; the install command | Standard library and Windows itself. Try it on a real Windows. Never tell people to switch a protection off. |
| `src/parasang/system/onlyone.py` | One program at a time on a data file | Standard library only. |
| `requirements.txt` | PySide6, pinned with checksums (how to regenerate: in the file) | Change only on purpose, in its own PR. |
| `install.sh` | Gets a release and lets it install itself; `--uninstall`, `--purge` | Everybody runs the one on `main`, so merging it makes it live. Must pass `shellcheck`. Never run as root. |
| `start.sh` | Becomes `~/.local/bin/parasang`; goes back if an update does not start | Plain `sh`, must pass `shellcheck`. |
| `site/` | Install page, built by `site/build.sh` | Nothing loaded from other sites. Commands must match the README (a test checks). |
| `server/` | The optional server: sign-in, groups, sync, the public help site, and how it is deployed | Own dependencies, never imported by the app. See `server/README.md`. |
| `docs/` | `architecture.md` (contributors), `guide.md` (users), screenshots | Keep both up to date with what you change. |
| `tests/` | Unit, scene contract, architecture, UI smoke, golden images | See "Run and test". |

## Run and test

```bash
python3 -m venv .venv && .venv/bin/pip install --require-hashes -r requirements.txt
.venv/bin/pip install pytest pyflakes                       # apart: requirements.txt has checksums
.venv/bin/python src/parasang/__main__.py                              # run from the clone
QT_QPA_PLATFORM=offscreen .venv/bin/python -m pytest -q     # everything, no screen needed
.venv/bin/python -m pytest -q tests/test_core.py            # data model only, instant
.venv/bin/python -m pyflakes src/parasang/__main__.py day tests        # lint, as CI does
PARASANG_DATA=/tmp/x.json PARASANG_THEME=desert QT_QPA_PLATFORM=offscreen \
  .venv/bin/python src/parasang/__main__.py --snapshot /tmp/x.png timer          # render to PNG
.venv/bin/python docs/design/app/make.py /tmp/pictures      # every screen, with example data
```

`--snapshot` views: `timer`, `mini`, `time`, `groups`, `settings`. One scene alone: `PYTHONPATH=. python tests/scene_pictures.py OUT [theme] [name ...]`. Env overrides (snapshots only): `PARASANG_THEME`, `PARASANG_SIZE=s|m|l`, `PARASANG_EVENT=goal|rare|choose`, `PARASANG_NOW=2026-12-30T18:30`. **Look at the PNG** after any visual change; a passing test doesn't mean it looks right.

Changed the installer or the updater? `tests/clean_system.sh` tries it on clean systems in containers, from every old version.

Always set `PARASANG_DATA` to a temp file when experimenting: never touch the user's real data.

## Rules for a mergeable PR

1. **One thing per PR.** A bug fix, or a feature, or a theme. Not all three.
2. **Tests.** Every bug fix comes with a test that fails without it. Every new `Store` method or view-model rule gets unit tests, including edge cases (empty day, missing fields, clock going backwards, new year, time zone change).
3. **Never break existing data.** Old `data.json` files must keep loading. New fields are optional with defaults; `Store._load` cleans and validates whatever it reads. No migrations that drop information.
4. **Visual changes:** put a before/after screenshot in the PR description (use `--snapshot`).
5. **Dependencies.** At run time: Python 3.10+ and PySide6 (pinned in `requirements.txt`, installed into a folder of its own). Nothing else. A new runtime dependency needs a very good reason, explained in the PR. Tests may use pytest and pyflakes.
6. **Stay small and calm, and private.** The Qt UI has four pages with one main action each. A new page, button or setting has to replace something or earn its place. No telemetry, no notification spam, and Parasang is complete without an account. Without one, the only network traffic is the update check (one request a day to GitHub, on by default, off in Settings) and the download when the user updates, with nothing about the user in it: no ids, no data, only a generic `User-Agent: Parasang/<version>`. Someone who signs in for groups sends their nickname and minutes per day, never what they did. **Sync** (`src/parasang/online/sync.py`) does send tasks and time entries with their names, so it is a separate choice: off until the user turns it on after reading what is sent and that whoever runs the server can read it. A group never sees any of it. Sending anything more needs a new, clear choice by the user. Tests and `--snapshot` never touch the network.
7. **Respect the architecture.** Dependencies point down (see `docs/architecture.md`; a test checks). Logic goes in the plain-Python layers, never in `src/parasang/qt/`. A PR that changes a layer or an interface updates `docs/architecture.md`.
8. **Update the docs you affect.** A change users can see updates `docs/guide.md` (and the README if it's there). A change to how the code is organised updates this file or `docs/architecture.md`.
9. **Say what you didn't test**, e.g. "not tried on a real desktop", "only Linux", "only X11". Honesty gets PRs merged faster.

## The server is moving (December 2026)

Everything about how it works is in [server/README.md](server/README.md). What is happening:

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

## Design rules

- **All art, names and stories are our own or from real history.** Nothing from films, books, games or other franchises: no names, characters, quotes, logos or music. The themes follow the journeys of Ibn Battuta (14th century). Check every fact against a source, write "he tells" where historians doubt it, and write the lines in our own words, never copied from a translation.
- Every theme is pixel art: the 5×7 font from `src/parasang/art/pixel.py` and integer pixel steps; no anti-aliased curves.
- Animations respect **Animations off**, and idle CPU stays near zero: a scene asks for frames only while something moves.
- English only for now.

## Known pitfalls (learned the hard way)

- **Don't show/hide widgets under the pointer on hover.** On X11 it loops enter/leave events and the cursor twitches. Change opacity instead (the × on a task row).
- **Don't keep the window below others with a toolkit flag** (GTK's `keep_below`, Qt's `WindowStaysOnBottomHint`) on Linux. GNOME's desktop-icons window then swallows every click. Lower the window when it loses focus instead. On Windows and macOS the Qt UI does use the flag (see `window_flags()` in `src/parasang/qt/window.py`); on Windows that is being tried on a real machine, on macOS not yet.
- **A second window must be a dialog on X11** (`WA_X11NetWmWindowTypeDialog`). GNOME keeps a Tool window, which the widget is, in front of the program's normal windows, even after `lower()`.
- **Qt counts a `Qt.Tool` window as no window** when deciding to quit: without `WA_QuitOnClose`, closing the widget (Alt+F4) leaves the program running unseen. A test checks it.
- **Under X11 Qt looks for the bar's D-Bus service once,** when a `QSystemTrayIcon` is made. If the desktop is not ready yet, as at login, the icon never comes. `src/parasang/qt/tray.py` waits for the service first.
- **`QApplication.quit()` does not close hidden windows,** so `closeEvent` may never run. What must be saved is in `Window.leave()`, which `aboutToQuit` calls, too.
- **Unsetting `DBUS_SESSION_BUS_ADDRESS` does not keep a test off your real session bus:** the D-Bus library then takes `$XDG_RUNTIME_DIR/bus`. Set both, as `tests/test_qt_tray_bus.py` does.
- **Cairo and Qt round translucent colours differently** (cairo down, Qt to the nearest), so colours drawn both ways may differ by up to 2; coverage and alpha may not. `tests/test_qt_painter.py` allows exactly that. Keep Qt's antialiasing off.
- **Linux + Wayland:** a window can't place itself there, so it runs through XWayland (`QT_QPA_PLATFORM=xcb`) to remember where you put it. Keep it.
- **The tasks of the versions before 1.0 are only kept.** The UI never calls `Store.tasks`, `ensure_today()` or `tracking.follow()`: they roll tasks over. Only sync does.
- **`QTimer.singleShot` always gets a receiver object.** Without one it fires after its widget was deleted, and Python crashes. A test checks it.
- `Store.set` checks types strictly: `True` is not `1`.
- **Changing carry-over, ids, `was`, `moved` or deleting?** Sync reads all of them. Read the top of `src/parasang/online/sync.py`, then run the storm for a while: `PYTHONPATH=.:tests python tests/sync_world.py 0 100 300` (three computers, random changes, random time offline; it says which seed fails).
- **Launchers up to 0.4.1 call `app/src/parasang/__main__.py`**, and every version since 1.0.0 runs `src/parasang/__main__.py --install --from-app` of a newer release. Both must keep working.
- **An X11 program ends with an error when the desktop goes away.** `start.sh` tells a logout from a crash.

## Wanted

Open issues: Windows support (#2) and macOS support (#3). Look for `good first issue` and `theme` labels. Ask to be assigned before starting (see CONTRIBUTING.md) so two agents don't build the same thing. New themes are always welcome: a scene and a small one in `src/parasang/scenes/`, one line in `THEMES`, a story with its sources if it has one, and pictures of every state.
