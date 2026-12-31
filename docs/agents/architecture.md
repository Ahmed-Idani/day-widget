# Architecture, in detail

For AI agents, and for people who change an interface. The one-page version is [../architecture.md](../architecture.md).

## The big picture

One UI toolkit, **Qt** (through PySide6), on every system. Everything that isn't drawing a window is plain Python with no toolkit at all, so it can be tested in milliseconds and never has to be written twice.

```
src/parasang/
  __main__.py          the entry
  qt/                  the window: the only code that imports PySide6
  pages/               what each page shows and what a click does
  scenes/   online/    the themes   |   account, groups, sync
  art/      timer/     font, look, drawing   |   the clock, the entries
  system/              per system: paths, login, install, updates, sound, icon
```

**The one rule that matters most: dependencies point down.** A module may import the layers below it, never the ones above. Only `src/parasang/qt/` imports PySide6. A test (`tests/test_architecture.py`) reads every import and fails if this is broken.

## Modules

**One at a time.** Two running programs would overwrite each other's `data.json`, so whoever shows the widget holds a lock on `data.json.lock` (`src/parasang/system/onlyone.py`). A second one sends the holder SIGTERM and waits for the lock before it reads the file; if the holder stays, it does not start.

| Module | Responsibility (one each) | May import |
|---|---|---|
| `src/parasang/__main__.py` | Entry point only: finds the libraries installed for this version, starts `parasang.qt.app`, and tells `src/parasang/system/install.py` once it has run for a minute. | `updates`, `install`, `qt`, `PySide6` for one timer |
| `src/parasang/__init__.py` | `NAME` and `__version__`. | nothing |
| `src/parasang/timer/store.py` | `Store`: settings, window position, atomic saving, and the days and tasks of older versions. | `values` |
| `src/parasang/timer/values.py` | What may be in `data.json`: settings and tasks, checked and repaired as they are read. Pure functions. | stdlib |
| `src/parasang/art/look.py` | `Look`: what the settings say about how it looks: the theme, the sizes S, M and L of the card and the small window, animations. | `scenes` |
| `src/parasang/art/pixel.py` | The 5×7 pixel font and stepped shapes. | `repaint` |
| `src/parasang/scenes/` | The scenes, and `THEMES` in `__init__.py`: for each theme its name, its scene, its small scene, its story and the landmarks. | `pixel`, `src/parasang/timer/stories.py` |
| `src/parasang/scenes/stage.py` | `Stage` is what all of them share: the `Moment`, frames, events, kept parts, layout, mini mode. A theme adds its colours and its sheets, and needs nobody who walks. | `pixel` |
| `src/parasang/scenes/journey.py`, `sea.py`, `forest.py`, `wonders.py`, `nightrain.py` | One theme each: `JourneyScene`/`MiniJourney` (desert), `SeaScene`/`MiniSea`, `ForestScene`/`MiniForest`, `WondersScene`/`MiniWonders` (the Book of Wonders), `NightRainScene`/`MiniNightRain`. `shift.py` puts the robot of `src/parasang/scenes/nightshift.py` into the same frame. Their landmarks are in `places.py`, `sea_places.py`, `forest_places.py`, `wonders_places.py`, `nightrain_places.py`; what only one of them draws in `ships.py`, `trees.py`, `animals.py`, `painting.py`, `city.py`. | `stage` |
| `cells.py`, `hours.py`, `digits.py`, `land.py`, `pen.py`, `figures.py`, `plates.py` in `src/parasang/scenes/` | Drawing for all themes: bit masks and dithering, colours by the hour, the time, sky and ground, small drawings, people, names and buttons. | `pixel` |
| `src/parasang/art/repaint.py` | `DRAW_CALLS`, the only drawing calls a scene may use; `Recording`, a canvas that writes the drawing steps down, and `changed()`: which rectangles differ between two frames. | stdlib |
| `src/parasang/timer/timelog.py` | `TimeLog`: time entries and the running one, in `time.json`. Estimates of older versions are kept and synced, but not shown. | stdlib |
| `src/parasang/timer/analytics.py` | Counting: time per day and per name, overlaps once, cut at midnight. Pure functions. | `timelog` |
| `src/parasang/timer/tracking.py` | View model of the TIME page, and what the user can do with the timer and the entries. One thing runs at a time: starting is refused while something runs. | `core`, `timelog`, `analytics` |
| `src/parasang/timer/focus.py` | `Focus`: the focus timer. Count down or up, break, pause, what happens after being away. The session is kept in `time.json`, its minutes are ordinary entries. | `timelog`, `tracking` |
| `src/parasang/pages/desk.py` | `Desk`: what the timer page shows and what a click does, around `Focus`. Also the notes (away, a new place, old tasks, a full disk), of which there is one at a time, and the goal of the day. Page, small window and icon all use this one. | `focus`, `progress`, `scenes` |
| `src/parasang/pages/` | One module per page, and `paper.py`, on which they write. A page paints itself in art pixels and says where something can be clicked, what that does and what a screen reader says. No Qt. | `desk`, `scenes`, the view models |
| `src/parasang/pages/choices.py` | The lines of the settings, and what a click on each does. | `progress`, `scenes` |
| `src/parasang/timer/stories.py` | The story of each theme: hours, name and line of 20 places. **Not told in the app for now**; only the landmarks and the rare sights still use it. A test compares it with `docs/design/story*.md`. | nothing |
| `src/parasang/timer/idle.py` | For how many seconds nobody touched the computer (X11, Windows; GNOME is in `src/parasang/qt/idle.py`), or nobody knows. Never which key. | stdlib |
| `src/parasang/system/sound.py` | Playing one of our own sounds, if the system can. They are made by `assets/sounds/make.py`. | stdlib |
| `src/parasang/system/assets.py` | `asset(...)`: where a file of `assets/` is. The only place that knows. | stdlib |
| `src/parasang/timer/progress.py` | What focus adds up to: today, seven days, share of each name, daily goal, and `diary()`: every day with its entries, for the list. Counted from the entries every time. | `analytics`, `tracking` |
| `src/parasang/timer/export.py` | The entries as a CSV file for spreadsheet programs. | stdlib |
| `src/parasang/online/account.py` | The optional account: signing in through the browser, calls to the server. Blocking; the UI runs it on a thread. | stdlib |
| `src/parasang/online/teams.py` | What a group gets to know, and the view model of the GROUPS page. | `analytics`, `timelog`, `tracking` |
| `src/parasang/online/sync.py` | `Sync`: the same tasks and time entries on all of a user's computers. Keeps its own state in `sync.json`. The rules are at the top of the file. Off until the user turns it on. | `items`, `exchange`, `store`, `timelog`, `tracking`, `account` |
| `src/parasang/online/items.py` | What is sent: one item per task, estimate or time entry, and how two versions become one. Pure functions. | `values`, `timelog` |
| `src/parasang/online/exchange.py` | The network part of a round, on a thread: a `Job` in, an `Answer` out. | `items`, `account` |
| `src/parasang/system/updates.py` | `Updater` for the UI: is there a new release, and install it. Downloads and verifies the release, then hands over to that release's `src/parasang/system/install.py`. Also says where things are in a release (`MAIN`, `VERSION_FILE`, `MANIFEST`). | stdlib |
| `src/parasang/system/install.py` | Puts a release in place, step by step, and cleans up afterwards. The only code that does it: `install.sh` and `Updater` both run it from the new release. | `updates`, `platform` |
| `src/parasang/system/former.py` | Once, at the first installation: copies the history of Day, as Parasang was called up to 0.4, and removes its program. | `platform` |
| `start.sh` | Becomes `~/.local/bin/parasang`. Starts the app; goes back to the version before if a fresh update does not start. | |
| `src/parasang/system/tray.py` | The icon in the bar: its state, its menu, what a click does, which picture, and what happens when the bar goes away. `Timer` in it is the only place where the icon meets the time tracker. | `timelog` |
| `src/parasang/system/platform.py` | Per-OS facts: where data lives, whether the bar with the icons is dark, how start-at-login works, whether self-update is possible. | stdlib |
| `src/parasang/system/onlyone.py` | One program at a time on a data file. | stdlib |
| `src/parasang/system/windows.py` | What only Windows needs. A copy of it is `start.pyw`, which starts the app, goes back after a broken update and uninstalls. Also the Start menu, the login and the list of installed apps. | stdlib |
| `install.ps1` | The install command for Windows: gets Python from python.org and a release, checks both, and lets the release install itself. | |
| `src/parasang/qt/` | The UI: `app.py` (start, single instance, snapshots), `window.py` (`Window`: the ticking, the pages, staying on the desktop, and what a page may ask for), `card.py` (paints scene and page, puts a real button on each place to click, and one line to type in), `painter.py` (QPainter as a `Canvas`), `net.py` (what takes a while, on a thread), `syncing.py` (when to sync), `tray.py` (the icon in the bar), `idle.py` (GNOME's idle time). | everything above, PySide6 |

## Interfaces

These are the seams. Change them on purpose, in their own PR.

**`Canvas`** (`DRAW_CALLS` in `src/parasang/art/repaint.py`): the drawing calls a scene may use: `rectangle(x, y, w, h)`, `fill()`, `set_source_rgb(r, g, b)`, `set_source_rgba(r, g, b, a)`, `save()`, `restore()`, `paint()`, `clip()`. Coordinates are in device pixels; colours are 0..1 floats. `src/parasang/qt/painter.py` implements it with `QPainter`. A test draws every scene through a strict fake canvas that fails on any other call, so a scene can't quietly depend on more.

**`Scene`** (`src/parasang/scenes/__init__.py`): `draw(canvas, size, now)`, `tick(now) -> bool` (advance; returns whether another frame is wanted), `task_done()`, `day_done()`, `arrive()` and `progress = (done, total)`. A scene never owns a timer. The window drives it: a `QTimer` calls `tick` and repaints only while `tick` asks for frames, and never when animations are off. That keeps idle CPU near zero.

A scene **rests** when nobody looks: 60 seconds after the UI last called `noticed()` (the pointer came over the card) `interval()` is None and no timer runs. Finishing a task wakes it too.

**The scenes of the timer page** (`Stage` in `src/parasang/scenes/stage.py`) keep this contract and add `show(moment) -> bool`. A `Moment` holds everything the picture depends on: `time` (the text), `name`, `state` (`idle`, `running`, `paused`, `break`, `rest`, `done`), `progress` (0..1 of the way), `hour` (0..24, local), `place` (1 to 20, a name from the theme's story, or None) and `foot` (pixels kept free under the road for buttons). Odd values are repaired, never raised. The page calls `show()` when something changes and repaints if it returns True; that works with animations off too. `goal_reached()` and `rare()` play a short event once, `skip()` ends it; `rare()` is False when it is not the hour for it. Every theme has a second class for the small window (`MiniJourney`, `MiniSea`, ...); `button()` says where its button is.

They pick the size of their art pixels themselves (about 180 across) and keep the parts that stay the same (`Sheet`s) between frames. A new theme is a `Stage` with `colours`, `place_number` and `_sheets()`, a line in `THEMES` in `tests/scene_pictures.py` (then `tests/test_stage.py` checks it like the others) and a test file for what only it has. Look at a scene without the app: `PYTHONPATH=src python tests/scene_pictures.py OUT [theme] [name ...]`.

**Repainting.** A scene always draws its whole picture and knows nothing of this. In Qt each frame is drawn into a `Recording` first, `changed()` compares it with the one before, and only the rectangles that differ are repainted, with the text on top of them. `Picture` in `painter.py` keeps the last recording (rectangles, no pixels), so when something in front of the scene is repainted the scene is not asked again. Repainting the whole card (`card.update()`) always draws the scene anew, so after a change of theme, size, page or progress call that and nothing old is left.

**What it costs.** Percent of one core over 30 seconds, size M, in Xvfb on a laptop that was busy with other work, one run each, so take them as a rough size (December 2026): waiting 0.0, paused 0.0, hidden 0.0, running with animations 1.6 (Deep Desert) to about 3.5 (Night rain), running once the scene rests 0.5, the small window 0.9, animations off 0.6. Measure again after a change to the drawing.

**Old tasks.** The versions before 1.0 were a list of tasks. The tasks stay in `data.json` and nothing in the UI changes them: never call `Store.tasks`, `ensure_today()` or anything else that rolls them over. Only sync, if somebody turned it on, still does, because the other computers may run an older version. A test opens an old file, uses everything and compares.

**The clock.** `Window.tick()` runs once a second while the time runs, twice a minute while it stands still, and just when a session ends while nobody sees the window. It asks `Desk.tick(idle)` and draws again only if the view is another one.

**`Focus`** (`src/parasang/timer/focus.py`): `start(title, minutes)`, `pause()`, `resume()`, `stop()`, `take_break()`, `again()`, `rename(title)`, `keep_away()`, `remove_away()` do one thing each and return whether they did it. The UI calls `tick(idle)` every second with the seconds nobody touched the computer; it tells `"done"` or `"rested"` once, and saves once a minute. `view()` is a plain object to draw. A pause ends the entry and going on starts another, so `start + secs` is always an entry's end, for older versions and other computers, too. Nothing raises on a full disk: `view().problem` says so and the time goes on in memory. The rules for being away are at the top of the file.

**`progress(store, log)`** and **`story(store, log)`** (`src/parasang/timer/progress.py`) read every entry, so call them when something changed or a minute has passed. Never keep a sum: it would differ between computers and after a correction.

**Unknown fields.** `Store` and `TimeLog` keep fields they don't know, on top, in the settings, in a task and in an entry, so going back to this version loses nothing a newer one wrote.

**`Sync`** (`src/parasang/online/sync.py`): one round is `job = begin(account)`, then `answer = exchange(account, job)` on a thread and `changed, job = finish(answer)` on the UI's thread, until there is no next job. `exchange` gets everything it needs in the job and never touches `Store` or `TimeLog`; `finish` first looks again for changes made while the network was busy. `note()` writes down what changed and when; `src/parasang/qt/syncing.py` calls it a few seconds after `Store.on_save` or `TimeLog.on_save`, and holds everything back while the user edits or drags. The server (`POST /sync`) only stores the latest text per item and never looks inside. Its unit is the whole task, not the copy per day, because each computer makes its own copies when a day starts.

**`THEMES`** (`src/parasang/scenes/__init__.py`): another theme is one line there, with a `Stage` and a `MiniStage`, and nothing in the UI changes. `rim` on a `Stage` keeps the signs away from a border, `c.light` makes letters dark on light paper.

**`Page`** (`src/parasang/pages/page.py`): `paint(paper)` draws the whole page anew and fills `paper.spots` (key, box, words for a screen reader, what a click does), `key(name)` takes a key, `scroll(steps)` the wheel, `leave()` ends it. A page sees the window only as `app`: the methods and values in `src/parasang/qt/window.py` that have no underscore. `Card` puts a transparent button on every spot and keeps it as long as the key stays, so the keyboard's place is not lost, and nothing is ever deleted while it is clicked. There is one line to type in (`paper.entry`); with `keep=True` another click takes what was typed, too.

**The icon in the bar.** `Window.changed` is emitted when the timer, a setting or the window's visibility changed, and with the beat once a minute; `src/parasang/qt/tray.py` then asks `src/parasang/system/tray.py` what to show and changes only what differs. It has no timer of its own, and brings the menu up to date when it opens. Another timer engine replaces `tray.Timer` (`now`, `recent`, `start`, `pause`, `resume`, `stop`) and nothing else. **A hidden window always has a way back:** only the menu hides it (`put_away()`); removing the icon shows it, starting it again shows it, and when the bar is gone for five seconds it shows itself, unless the screen is locked, when GNOME takes its extensions away for a while. The pictures are `assets/logo/tray-STATE-INK-SIZE.png`; another logo only replaces the files.

**View models** say what to show, a page only where: `DeskView` (`desk.py`), `GroupsView` (`teams.py`), `choices()`, `Progress` and `diary()` (`progress.py`). They are tested without a screen.

**`Store`**: the only way to read or change user data. The UI never touches `store.data`. Besides `Store` itself only `src/parasang/online/sync.py` writes the lists, after a merge. Anything that reads today's list goes through `Store.tasks` / `ensure_today()` so carry-over runs first.

**`Updater`** (`src/parasang/system/updates.py`): `check(on)` returns the version that can be installed or None, and asks GitHub at most every 30 minutes; `install(progress)` returns `""` when all is ready (the program is then asked to close within seconds and the new version opens) or a sentence to show. Both block and never raise, so call them on a thread. Between versions there is one more contract, because an older version runs the newer one's installer: `python3 <release>/src/parasang/__main__.py --install --from-app`, lines for people on stdout, `restarting` as the last one when it is time to close, otherwise an exit code that is not 0. Never change it.

## SOLID, applied to a widget

- **Single responsibility.** One module, one job (the table above). A page builds one page; the window only places and sinks the card; `Store` only manages data.
- **Open/closed.** Themes and scenes are added through one line in `THEMES`, not by editing the window.
- **Liskov.** Every scene honours the same `Scene` contract, and every `Canvas` (cairo in tests, QPainter in the app) behaves the same for the same calls. The fake-canvas test checks it.
- **Interface segregation.** Scenes see a `Canvas` with 8 calls, not a whole `QPainter`. Pages see a view model, not the whole `Store`.
- **Dependency inversion.** Scenes depend on the `Canvas` and `Scene` abstractions; Qt is plugged in from outside. Time (`now`) and today's date are passed in, never read inside logic, so tests control them.

## Running on each OS

| | Linux | Windows | macOS |
|---|---|---|---|
| Python | the system's `python3` | python.org's embeddable Python, in Parasang's folder | not started (#3) |
| Libraries | the pinned wheels, unpacked into `libs/` | the same | |
| Parasang's folder | `~/.local/share/parasang/` | `%LOCALAPPDATA%\parasang\` | |
| Data | in the same folder | `%APPDATA%\parasang\` | |
| Starting | `~/.local/bin/parasang` (`start.sh`) | `start.pyw` (`windows.py`) | |
| Start at login | autostart `.desktop` file | `Run` in the user's registry | |
| Closing it from outside | SIGTERM | `close` on its named pipe | |
| Install | `install.sh` | `install.ps1` | |

**Windows and its protections.** Smart App Control and Defender ask who signed a program. Nothing of ours is a program: `python.exe` and all of its DLLs are signed by the Python Software Foundation, Qt's by The Qt Company, and Parasang itself is text that they run. That is why Python comes from python.org, and why there is no `.exe` of our own. Keep it like that. `windows.py` never needs an administrator.

Parasang's folder holds these side by side:

```
parasang/
├── app/            the app's files, exactly what MANIFEST.txt lists
│   └── trial       only after an update: how often it was started without lasting a minute
├── libs/NAME/      PySide6 and shiboken6; NAME comes from requirements.txt
├── app.previous/   the version before, until the new one has run for a minute
├── app.new/        only while updating
├── update/         only while updating: the download
├── app.failed/     a version that did not start, with errors.txt; it is not offered again
├── backup/         before-VERSION/: the data from before each update
├── last-check      when GitHub was asked, and what it said
├── data.json.lock  held by the program that is open
├── data.json       tasks and settings
├── time.json       time entries
├── account.json    the session, if you signed in (never copied to backup/)
└── sync.json       what the server has, if you turned sync on
```

**An update never leaves the person without a program.** Everything is made ready beside the version in use and tried on a copy of the data (`--snapshot`, and Qt on the real screen). Changing over is two renames, and `start.sh`, which is replaced before them, finds a version to start at every point in between. `tests/test_install.py` stops the installer before every single change it makes to the disk, once by killing it and once with a full disk, and starts whatever is there. A new version is on trial until it has run for a minute *and its event loop still answers*; `start.sh` goes back if it ends with an error before that, or did not last in three starts. A deliberate exit code from `src/parasang/qt/app.py` does not count (75), nor does a logout.

**The libraries** are the pinned wheels from PyPI, unpacked into `libs/` and put in front of `sys.path`: no pip, no venv. PySide6 is built for the stable ABI, so a system with a newer Python keeps working. Another `requirements.txt` is another folder, so the version before keeps its own until it is removed.

`MANIFEST.txt` in the repository lists which files make up the app. It is read from the release that is being installed, so a new release can add files or folders.

On Linux the app sets `QT_QPA_PLATFORM=xcb` (XWayland) under Wayland, because Wayland doesn't let a window place itself, and it must remember where you put it.

## Testing

| Kind | What | Needs a screen? |
|---|---|---|
| Unit | the plain parts, one test file each | no |
| Scene contract | every scene through the strict fake `Canvas` | no |
| Timer scenes | every theme, state, hour, place and size, odd input, frames, contrast (`tests/test_stage.py`, and a file for each theme); in Qt (`tests/test_qt_stage.py`) | no |
| Installing | `install.sh`, `src/parasang/system/install.py` and `start.sh` in a temporary home, stopped at every step (`tests/test_install.py`); the real program on clean systems, also where Day was (`tests/clean_system.sh`) | no: containers |
| Canvas | every scene and the font drawn through cairo and through `src/parasang/qt/painter.py`: the same pixels (`tests/test_qt_painter.py`) | no (offscreen) |
| Repainting | the window after many partial repaints against a whole one: the same pixels (`tests/test_qt_repaint.py`) | no (offscreen) |
| Focus | random things in random order against a diary of the true time (`tests/test_focus.py FROM TO [jumps]` runs more of them) | no |
| Sync | several computers against a pretend server and against `server/app.py`, and random storms (`tests/sync_world.py`) | no |
| Architecture | imports point down; only `src/parasang/qt/` imports PySide6 | no |
| UI | the real window with a clock the test moves (`tests/qt_day.py`): each page, random clicks and keys, sleep, midnight, a full disk, broken files (`tests/test_qt_ui.py`, `tests/test_qt_pages.py`) | no: `QT_QPA_PLATFORM=offscreen` |
| Icon in the bar | the program on a D-Bus and an X server of its own, with a pretend bar (`tests/test_qt_tray_bus.py`, `tests/fake_bar.py`) | no: it starts `Xvfb` |

## Changing this document

This file is the contract. A PR that changes a layer, an interface or the dependency rule updates this file in the same PR and says why.
