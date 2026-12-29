# Architecture

How Day is built, and the rules that keep it easy to change. For contributors and AI agents. If you only want to use Day, read the [user guide](guide.md) instead.

## The big picture

Day is a small desktop widget written in Python. One UI toolkit, **Qt** (through PySide6), runs it on Linux, Windows and macOS. Everything that isn't drawing a window is plain Python with no toolkit at all, so it can be tested in milliseconds and never has to be written twice.

```
            ┌─────────────────────────── day/qt/ ───────────────────────────┐
            │  app · window · today · history · settings · widgets · painter │   the only code that imports PySide6
            └───────────────┬───────────────────────────────┬────────────────┘
                            │ uses                          │ draws scenes through
            ┌───────────────▼──────────────┐   ┌────────────▼─────────────┐
            │ viewmodels  updates  platform │   │ scenes/ (desert, night-  │
            │ (what to show, updating,      │   │ shift) → canvas protocol │
            │  per-OS paths)                │   │ pixel (font, shapes)     │
            └───────────────┬──────────────┘   └────────────┬─────────────┘
                            │                               │
            ┌───────────────▼───────────────────────────────▼──────────────┐
            │  core (Store: days, tasks, carry-over, streak, settings)      │
            │  look + themes (colours, sizes)                               │
            └───────────────────────────────────────────────────────────────┘
                                  standard library only
```

**The one rule that matters most: dependencies point down.** A module may import the layers below it, never the ones above. `core` knows nothing about Qt, scenes know nothing about Qt, and only `day/qt/` imports PySide6. A test (`tests/test_architecture.py`) reads every import and fails if this is broken.

## Modules

**Where the move stands (December 2026).** In `day/` already: `viewmodels.py` (the today page), `platform.py` (where data lives) and `day/qt/` with the today page, the window, the widgets and the painter. Still at the top level, to move later: `day_core.py`, `themes.py`, `look.py`, `pixel.py`, `scenes.py` with `desert.py` and `nightshift.py`, `updates.py`. Until `day/canvas.py` exists, the drawing calls are `scenes.DRAW_CALLS`. Run the Qt UI from the repository root with `python -m day.qt.app`.

| Module | Responsibility (one each) | May import |
|---|---|---|
| `day_widget.py` | Entry point only: finds the app's Python environment, reads the command line, starts `day.qt.app`. Kept at this name because launchers and autostart files of existing installs call it. | `day`, stdlib |
| `day/__init__.py` | `__version__`, the one version number. | nothing |
| `day/core.py` | `Store`: days, tasks, carry-over, streak, history, settings, window position, atomic saving. | stdlib |
| `day/themes.py` | `THEMES`: palettes and scene choice per theme. Data, not code. | stdlib |
| `day/look.py` | `Look`: the current theme, pixel size, scale, card width, animations on/off, built from the settings. | `themes` |
| `day/pixel.py` | The 5×7 pixel font, stepped shapes, dunes, the worm path. | `canvas` |
| `day/canvas.py` | The `Canvas` protocol: the only drawing calls scenes and pixel helpers may use. | stdlib |
| `day/scenes/` | One module per scene (`desert.py`, `nightshift.py`) plus the `Scene` protocol and the `SCENES` registry in `__init__.py`. | `canvas`, `pixel`, `look` |
| `day/viewmodels.py` | What each page shows: titles, the empty message, ring value, task rows in order, history blocks, setting choices. Pure functions of `Store` + `Look` + today. | `core`, `look` |
| `day/timelog.py` | `TimeLog`: time entries, the running one, estimates, in `time.json`. | stdlib |
| `day/analytics.py` | Counting: sums, heatmap, estimates against reality, findings. Pure functions. | `timelog` |
| `day/tracking.py` | View models of the TRACK page and the statistics window, and what the user can do there. | `core`, `timelog`, `analytics` |
| `day/charts.py` | The charts, drawn with the `Canvas` calls only. | `pixel` |
| `day/account.py` | The optional account: signing in through the browser, calls to Day's server. Blocking; the UI runs it on a thread. | stdlib |
| `day/teams.py` | What a group gets to know, and the view model of the GROUPS page. | `analytics`, `timelog`, `tracking` |
| `day/sync.py` | `Sync`: the same tasks and time entries on all of a user's computers. Turns the lists into items and back, merges, keeps its own state in `sync.json`. The rules are at the top of the file. Off until the user turns it on. | `core`, `timelog`, `tracking`, `account` |
| `day/updates.py` | Checking for a new release, downloading, verifying the checksum, installing, rollback. | stdlib |
| `day/platform.py` | Per-OS facts: where data lives, how start-at-login works, whether self-update is possible. | stdlib |
| `day/qt/` | The UI: `app.py` (start, single instance, snapshot mode), `window.py` (frameless card, placement, sinking behind windows), `today.py`, `history.py`, `settings.py` (one page each), `widgets.py` (ring, checkbox, pixel text, task row), `painter.py` (QPainter as a `Canvas`). | everything above, PySide6 |

## Interfaces

These are the seams. Change them on purpose, in their own PR.

**`Canvas`** (`day/canvas.py`): the drawing calls a scene may use: `rectangle(x, y, w, h)`, `fill()`, `set_source_rgb(r, g, b)`, `set_source_rgba(r, g, b, a)`, `save()`, `restore()`, `paint()`, `clip()`. Coordinates are in device pixels; colours are 0..1 floats. `day/qt/painter.py` implements it with `QPainter`. A test draws every scene through a strict fake canvas that fails on any other call, so a scene can't quietly depend on more.

**`Scene`** (`day/scenes/__init__.py`): `draw(canvas, size, now)`, `tick(now) -> bool` (advance; returns whether another frame is wanted), `task_done()`, `day_done()`, `arrive()` and `progress = (done, total)`. A scene never owns a timer. The window drives it: a `QTimer` calls `tick` and repaints only while `tick` asks for frames, and never when animations are off. That keeps idle CPU near zero.

A scene **rests** when nobody looks: 60 seconds after the UI last called `noticed()` (the pointer came over the card) `interval()` is None and no timer runs. Finishing a task wakes it too.

**Tasks and time** are separate. An entry has its own name and may point to a task by the id of the task's first copy (`Store.roots()`), so its time stays together while the task rolls over. After any change to the tasks the UI calls `tracking.follow()`, which pauses the timer of a finished or deleted task and keeps the time. While an entry runs the UI calls `TimeLog.beat()` once a minute; a late beat means the computer slept, and the entry ends at the last one. `time.json` is not part of `data.json` because older versions drop fields they don't know when they save.

**`Sync`** (`day/sync.py`): one round is `job = begin(account)`, then `answer = exchange(account, job)` on a thread and `changed, job = finish(answer)` on the UI's thread, until there is no next job. `exchange` gets everything it needs in the job and never touches `Store` or `TimeLog`; `finish` first looks again for changes made while the network was busy. `note()` writes down what changed and when; `day/qt/syncing.py` calls it a few seconds after `Store.on_save` or `TimeLog.on_save`, and holds everything back while the user edits or drags. The server (`POST /sync`) only stores the latest text per item and never looks inside. Its unit is the whole task, not the copy per day, because each computer makes its own copies when a day starts.

**`SCENES`**: maps a theme's `"scene"` name to a factory. A new theme with a new scene adds a module and one registry line; no UI file changes (open for extension, closed for modification).

**View models**: each page is built from a plain object (for example `TodayView(title, subtitle, ring, rows, empty_text)`). The page only turns it into widgets. Any rule about *what* to show (ordering, "↪ 3rd day", when "let go" appears, streak text) lives in `viewmodels.py`, where it is tested without a screen.

**`Store`**: the only way to read or change user data. The UI never touches `store.data`. Besides `Store` itself only `day/sync.py` writes the lists, after a merge. Anything that reads today's list goes through `Store.tasks` / `ensure_today()` so carry-over runs first.

## SOLID, applied to a widget

- **Single responsibility.** One module, one job (the table above). A page builds one page; the window only places and sinks the card; `Store` only manages data.
- **Open/closed.** Themes and scenes are added through data (`THEMES`) and the registry (`SCENES`), not by editing the window.
- **Liskov.** Every scene honours the same `Scene` contract, and every `Canvas` (cairo in tests, QPainter in the app) behaves the same for the same calls. The fake-canvas test checks it.
- **Interface segregation.** Scenes see a `Canvas` with 8 calls, not a whole `QPainter`. Pages see a view model, not the whole `Store`.
- **Dependency inversion.** Scenes depend on the `Canvas` and `Scene` abstractions; Qt is plugged in from outside. Time (`now`) and today's date are passed in, never read inside logic, so tests control them.

## Running on each OS

| | Linux | Windows | macOS |
|---|---|---|---|
| UI | Qt (PySide6) | Qt (PySide6) | Qt (PySide6) |
| Python | the system's `python3` + a venv with PySide6 | python.org Python + a venv | Python from python.org or Homebrew + a venv |
| Day's folder | `~/.local/share/day-widget/` | `%LOCALAPPDATA%\day-widget\` | `~/Library/Application Support/day-widget/` |
| Data | `data.json` in Day's folder | `%APPDATA%\day-widget\data.json` | `data.json` in Day's folder |
| Start at login | autostart `.desktop` file | Startup folder | LaunchAgent |
| Install | `install.sh` | PowerShell script (#2) | not started (#3) |

Day's folder holds these side by side:

```
day-widget/
├── app/            the app's files, exactly what MANIFEST.txt lists (code, requirements.txt)
├── venv/           Python environment with PySide6, made by the installer
├── data.json       your tasks
├── time.json       your time entries
├── account.json    the session, if you signed in
└── sync.json       what the server has, if you turned sync on
```

`MANIFEST.txt` in the repository lists which files make up the app. The installer and the updater both read it from the release they install, so a new release can add files or folders and an older updater still installs it correctly. An update swaps `app/` only (the old one is kept as `app.previous/` for rollback); `data.json` and `venv/` are never touched, and `venv/` is refreshed when `requirements.txt` changed.

On Linux the app sets `QT_QPA_PLATFORM=xcb` (XWayland) under Wayland, because Wayland doesn't let a window place itself, and Day must remember where you put it.

## Testing

| Kind | What | Needs a screen? |
|---|---|---|
| Unit | `core`, `look`, `themes`, `viewmodels`, `updates`, `platform`, `pixel` | no |
| Scene contract | every scene through the strict fake `Canvas` | no |
| Canvas | every scene, the font, checkbox and ring drawn through cairo and through `day/qt/painter.py`: the same pixels (`tests/test_qt_painter.py`) | no (offscreen) |
| Sync | several computers against a pretend server and against `server/app.py`, and random storms (`tests/sync_world.py`) | no |
| Architecture | imports point down; only `day/qt/` imports PySide6 | no |
| UI smoke | the real Qt window, each page, long lists, broken data | no: `QT_QPA_PLATFORM=offscreen` |
| Golden images | each theme × page compared with `tests/golden/` | no (offscreen), reference system only |

Golden images are made on the reference system (Ubuntu 24.04 with the PySide6 version in `requirements.txt`). Elsewhere they are skipped, because other font files lay text out differently.

## Changing this document

This file is the contract. A PR that changes a layer, an interface or the dependency rule updates this file in the same PR and says why.
