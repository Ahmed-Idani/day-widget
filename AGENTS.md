# AGENTS.md: read this before changing anything

Context for AI coding agents (Claude Code, Codex, Cursor, Copilot…) and the humans driving them. Day welcomes AI-written pull requests; this file is how to make one that gets merged.

**Read next:** [docs/architecture.md](docs/architecture.md) (modules, interfaces, the dependency rule). Users have their own [guide](docs/guide.md).

## What Day is

A desktop widget for today's tasks, on Linux, Windows and macOS. Tasks are stacked by priority (`!!!` `!!` `!`), unfinished ones roll over to tomorrow, and there's a streak, a progress ring and a history of every day. Every theme is animated pixel art. The default is **Deep Desert**. Its sandworm is going away: the new themes follow the journeys of Ibn Battuta (`docs/design/story.md`). **Night Shift** has a small robot minding a server room.

Python 3.10+ and **Qt** (PySide6), one UI on every OS. Everything except the UI is plain Python with no toolkit. User data: one JSON file (`~/.local/share/day-widget/data.json` on Linux).

**Status (December 2026):** Day becomes **Parasang**, a focus timer. The GTK interface is gone. People see the new name; folders, `day_widget.py`, the desktop ids and the `DAY_*` variables keep the old one. Some files are still at their old place (`src/parasang/timer/store.py`, `themes.py`, `src/parasang/art/pixel.py`, `src/parasang/scenes/nightshift.py`, `src/parasang/system/updates.py` at the top level).

## Map

| Path | What's in it | Rule |
|---|---|---|
| `day_widget.py` | Entry point only | No logic. Existing installs call this file, keep its name. |
| `day/core.py` | `Store`: days, tasks, carry-over, streak, history, settings, window position, saving | Standard library only. Fully unit-tested. |
| `day/themes.py`, `src/parasang/art/look.py` | Palettes; the current look (theme, sizes, animations) | No UI imports. |
| `day/canvas.py`, `day/pixel.py` | The 8 drawing calls scenes may use; 5×7 font and shapes | No UI imports. |
<<<<<<< HEAD
| `src/parasang/scenes/` | Deep Desert, Night Shift, the `Scene` protocol and the `SCENES` registry | No UI imports, no timers. |
| `day/viewmodels.py` | What each page shows | No UI imports. Rules about *what* to show live here. |
=======
| `src/parasang/scenes/` | The six themes and the list of them, `THEMES` in `__init__.py` | No UI imports, no timers. |
| `src/parasang/timer/focus.py`, `src/parasang/pages/desk.py` | The timer, and what the timer page shows and does | No UI imports. Rules about *what* to show live here. |
| `src/parasang/pages/` | Where things are on each page, what a click does | No UI imports. One main thing on each page. |
>>>>>>> focus/app
| `src/parasang/system/updates.py`, `src/parasang/system/install.py` | Is there a new release, download, verify; put it in place | Standard library only. Read "An update never leaves…" in `docs/architecture.md` first. |
| `src/parasang/system/platform.py` | Per-OS paths and facts | Standard library only. |
| `src/parasang/system/tray.py` | The icon in the top bar or the taskbar: its menu, its states, when a hidden Day comes back | Standard library only. |
| `assets/logo/` | The pictures of that icon, `tray-STATE-INK-SIZE.png` | Another logo replaces the files and keeps the names. |
| `src/parasang/qt/` | The UI: app, window, the card with its buttons, the QPainter canvas | **The only place that imports PySide6.** Thin: it paints what the pages say. |
| `MANIFEST.txt` | The files that make up an installed app | The installer and the updater both read it. |
| `src/parasang/system/onlyone.py` | One program at a time on a data file | Standard library only. |
| `requirements.txt` | PySide6, pinned with checksums (how to regenerate: in the file) | Change only on purpose, in its own PR. |
| `install.sh` | Gets a release and lets it install itself; `--uninstall`, `--purge` | Everybody runs the one on `main`, so merging it makes it live. Must pass `shellcheck`. Never run as root. |
| `start.sh` | Becomes `~/.local/bin/day-widget`; goes back if an update does not start | Plain `sh`, must pass `shellcheck`. |
| `site/` | Install page, built by `site/build.sh` | Nothing loaded from other sites. Commands must match the README (a test checks). |
| `server/` | The optional server: sign-in, groups, sync, the public help site, and how it is deployed | Own dependencies, never imported by the app. See `server/README.md`. |
| `docs/` | `architecture.md` (contributors), `guide.md` (users), screenshots | Keep both up to date with what you change. |
| `tests/` | Unit, scene contract, architecture, UI smoke, golden images | See "Run and test". |

## Run and test

```bash
python3 -m venv .venv && .venv/bin/pip install --require-hashes -r requirements.txt
.venv/bin/pip install pytest pyflakes                       # apart: requirements.txt has checksums
.venv/bin/python day_widget.py                              # run from the clone
.venv/bin/python -m parasang.qt.app                              # the same
QT_QPA_PLATFORM=offscreen .venv/bin/python -m pytest -q     # everything, no screen needed
.venv/bin/python -m pytest -q tests/test_core.py            # data model only, instant
.venv/bin/python -m pyflakes day_widget.py day tests        # lint, as CI does
DAY_WIDGET_DATA=/tmp/x.json DAY_WIDGET_THEME=desert QT_QPA_PLATFORM=offscreen \
  .venv/bin/python day_widget.py --snapshot /tmp/x.png timer          # render to PNG
.venv/bin/python docs/design/app/make.py /tmp/pictures      # every screen, with example data
```

<<<<<<< HEAD
`--snapshot` views: `today`, `time`, `groups`, `settings`. The journey scene, not in the app yet: `PYTHONPATH=. python tests/scene_pictures.py OUT [name ...]`. Env overrides (snapshots only): `DAY_WIDGET_THEME`, `DAY_WIDGET_SIZE=s|m|l`, `DAY_WIDGET_EVENT=worm|done`, `DAY_WIDGET_TODAY=YYYY-MM-DD`. **Look at the PNG** after any visual change; a passing test doesn't mean it looks right.
=======
`--snapshot` views: `timer`, `mini`, `time`, `groups`, `settings`. One scene alone: `PYTHONPATH=. python tests/scene_pictures.py OUT [theme] [name ...]`. Env overrides (snapshots only): `DAY_WIDGET_THEME`, `DAY_WIDGET_SIZE=s|m|l`, `DAY_WIDGET_EVENT=goal|rare|choose`, `DAY_WIDGET_NOW=2026-12-30T18:30`. **Look at the PNG** after any visual change; a passing test doesn't mean it looks right.
>>>>>>> focus/app

Changed the installer or the updater? `tests/clean_system.sh` tries it on clean systems in containers, from every old version.

Always set `DAY_WIDGET_DATA` to a temp file when experimenting: never touch the user's real data.

## Rules for a mergeable PR

1. **One thing per PR.** A bug fix, or a feature, or a theme. Not all three.
2. **Tests.** Every bug fix comes with a test that fails without it. Every new `Store` method or view-model rule gets unit tests, including edge cases (empty day, missing fields, clock going backwards, new year, time zone change).
3. **Never break existing data.** Old `data.json` files must keep loading. New fields are optional with defaults; `Store._load` cleans and validates whatever it reads. No migrations that drop information.
4. **Visual changes:** put a before/after screenshot in the PR description (use `--snapshot`).
5. **Dependencies.** At run time: Python 3.10+ and PySide6 (pinned in `requirements.txt`, installed into a folder of its own). Nothing else. A new runtime dependency needs a very good reason, explained in the PR. Tests may use pytest and pyflakes.
<<<<<<< HEAD
6. **Stay small and calm, and private.** The Qt UI has four pages with one main action each. A new page, button or setting has to replace something or earn its place. No telemetry, no notification spam, and Day is complete without an account. Without one, the only network traffic is the update check (one request a day to GitHub, on by default, off in Settings) and the download when the user updates, with nothing about the user in it: no ids, no data, only a generic `User-Agent: Day-widget/<version>`. Someone who signs in for groups sends their nickname, and minutes and finished tasks per day, never the name of a task. **Sync** (`src/parasang/online/sync.py`) does send tasks and time entries with their names, so it is a separate choice: off until the user turns it on after reading what is sent and that whoever runs the server can read it. A group never sees any of it. Sending anything more needs a new, clear choice by the user. Tests and `--snapshot` never touch the network.
=======
6. **Stay small and calm, and private.** The Qt UI has four pages with one main action each. A new page, button or setting has to replace something or earn its place. No telemetry, no notification spam, and Day is complete without an account. Without one, the only network traffic is the update check (one request a day to GitHub, on by default, off in Settings) and the download when the user updates, with nothing about the user in it: no ids, no data, only a generic `User-Agent: Day-widget/<version>`. Someone who signs in for groups sends their nickname and minutes per day, never what they did. **Sync** (`src/parasang/online/sync.py`) does send tasks and time entries with their names, so it is a separate choice: off until the user turns it on after reading what is sent and that whoever runs the server can read it. A group never sees any of it. Sending anything more needs a new, clear choice by the user. Tests and `--snapshot` never touch the network.
>>>>>>> focus/app
7. **Respect the architecture.** Dependencies point down (see `docs/architecture.md`; a test checks). Logic goes in the plain-Python layers, never in `src/parasang/qt/`. A PR that changes a layer or an interface updates `docs/architecture.md`.
8. **Update the docs you affect.** A change users can see updates `docs/guide.md` (and the README if it's there). A change to how the code is organised updates this file or `docs/architecture.md`.
9. **Say what you didn't test**, e.g. "not tried on a real desktop", "only Linux", "only X11". Honesty gets PRs merged faster.

## Design rules

- **All art, names and stories are our own or from real history.** Nothing from films, books, games or other franchises: no names, characters, quotes, logos or music. The themes follow the journeys of Ibn Battuta (14th century). Check every fact against a source, write "he tells" where historians doubt it, and write the lines in our own words, never copied from a translation.
- Every theme is pixel art: the 5×7 font from `day/pixel.py` and integer pixel steps; no anti-aliased curves.
- Animations respect **Animations off**, and idle CPU stays near zero: a scene asks for frames only while something moves.
- English only for now.

## Known pitfalls (learned the hard way)

- **Don't show/hide widgets under the pointer on hover.** On X11 it loops enter/leave events and the cursor twitches. Change opacity instead (the × on a task row).
- **Don't keep the window below others with a toolkit flag** (GTK's `keep_below`, Qt's `WindowStaysOnBottomHint`) on Linux. GNOME's desktop-icons window then swallows every click. Lower the window when it loses focus instead. On Windows and macOS the Qt UI does use the flag (see `window_flags()` in `src/parasang/qt/window.py`); on Windows that is being tried on a real machine, on macOS not yet.
- **A second window must be a dialog on X11** (`WA_X11NetWmWindowTypeDialog`). GNOME keeps a Tool window, which the widget is, in front of the program's normal windows, even after `lower()`.
- **Qt counts a `Qt.Tool` window as no window** when deciding to quit: without `WA_QuitOnClose`, closing the widget (Alt+F4) leaves the program running unseen. A test checks it.
- **Under X11 Qt looks for the bar's D-Bus service once,** when a `QSystemTrayIcon` is made. If the desktop is not ready yet, as at login, the icon never comes. `src/parasang/qt/tray.py` waits for the service first.
- **`QApplication.quit()` does not close hidden windows,** so `closeEvent` may never run. What must be saved is in `DayWindow.leave()`, which `aboutToQuit` calls, too.
- **Unsetting `DBUS_SESSION_BUS_ADDRESS` does not keep a test off your real session bus:** the D-Bus library then takes `$XDG_RUNTIME_DIR/bus`. Set both, as `tests/test_qt_tray_bus.py` does.
- **Cairo and Qt round translucent colours differently** (cairo down, Qt to the nearest), so colours drawn both ways may differ by up to 2; coverage and alpha may not. `tests/test_qt_painter.py` allows exactly that. Keep Qt's antialiasing off.
- **Linux + Wayland:** a window can't place itself there, so Day runs through XWayland (`QT_QPA_PLATFORM=xcb`) to remember where you put it. Keep it.
- **The tasks of the versions before 1.0 are only kept.** The UI never calls `Store.tasks`, `ensure_today()` or `tracking.follow()`: they roll tasks over. Only sync does.
- **`QTimer.singleShot` always gets a receiver object.** Without one it fires after its widget was deleted, and Python crashes. A test checks it.
- `Store.set` checks types strictly: `True` is not `1`.
- **Changing carry-over, ids, `was`, `moved` or deleting?** Sync reads all of them. Read the top of `src/parasang/online/sync.py`, then run the storm for a while: `PYTHONPATH=.:tests python tests/sync_world.py 0 100 300` (three computers, random changes, random time offline; it says which seed fails).
- **Launchers up to 0.4.1 call `app/day_widget.py`**, and every version since 1.0.0 runs `day_widget.py --install --from-app` of a newer release. Both must keep working.
- **An X11 program ends with an error when the desktop goes away.** `start.sh` tells a logout from a crash.

## Wanted

Open issues: Windows support (#2) and macOS support (#3). Look for `good first issue` and `theme` labels. Ask to be assigned before starting (see CONTRIBUTING.md) so two agents don't build the same thing. New themes are always welcome: a scene and a small one in `src/parasang/scenes/`, one line in `THEMES`, a story with its sources if it has one, and pictures of every state.
