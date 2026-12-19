# AGENTS.md: read this before changing anything

Context for AI coding agents (Claude Code, Codex, Cursor, Copilot…) and the humans driving them. Day welcomes AI-written pull requests; this file is how to make one that gets merged.

## What Day is

A desktop widget for today's tasks, Ubuntu/GNOME first. Tasks are stacked by priority (`!!!` `!!` `!`), unfinished ones roll over to tomorrow, and there's a streak, a progress ring and a history of every day. The default theme, **Deep Desert**, is a Dune-inspired, animated pixel-art desert: a sandworm breaches when you finish a task. **Night Shift** is the second pixel-art theme: a small robot minds a server room. Every theme is pixel art.

Python 3 + GTK 3 (PyGObject) + cairo. No pip dependencies, no build step. User data: one JSON file at `~/.local/share/day-widget/data.json`.

## Map

| File | What's in it | Rule |
|---|---|---|
| `day_core.py` | `Store`: days, tasks, carry-over, streak, history counts, settings, atomic saving | **No GTK imports.** Pure logic, fully unit-tested. Put logic here, not in the UI. |
| `themes.py` | `THEMES` dict + CSS built from it | Every theme is a pixel scene and needs the same keys as `desert` (a test checks). |
| `pixel.py` | 5×7 pixel font, stepped shapes, dunes, worm path | Cairo only, no GTK. |
| `nightshift.py` | The Night Shift scene: Cron the robot, his rack, the city | Cairo and GLib only, no GTK. |
| `updates.py` | Update check, download, checksum, safe extraction, install with one backup | **No GTK, no Qt, stdlib only**, so any UI can use it. Never raises into the UI: returns a `Result`. No network on import. Only replaces `app/`; `data.json` and `venv/` next to it are never touched. |
| `MANIFEST.txt` | The app files (paths or globs) that `install.sh` and the updater copy into `app/` | A new module or package must be listed here (a test runs `install.sh` and checks both agree). |
| `day_widget.py` | GTK window, today / history / settings pages, `DesertScene` animation | Thin UI over `Store`. |
| `install.sh` | One-command installer (`curl … \| bash`), `--uninstall`, `--purge` | Must pass `shellcheck`. Never run as root. |
| `site/` | Install page (static HTML/CSS/JS), built by `site/build.sh`, published by `pages.yml` | Nothing loaded from other sites. Commands must match the README (a test checks). |
| `tests/` | `test_core.py`, `test_pixel_and_themes.py` (no screen), `test_ui_smoke.py` (real widget on Xvfb), `test_updates.py` (fake network, no real requests), `hover_probe.py` | |

## Run and test

The tests use pytest: `sudo apt install python3-pytest xvfb xdotool`.

```bash
python3 day_widget.py                                  # run from the clone
xvfb-run -a python3 -m pytest -q                       # full suite (needs xvfb, xdotool)
python3 -m pytest -q tests/test_core.py                # data model only, instant
DAY_WIDGET_DATA=/tmp/x.json DAY_WIDGET_THEME=desert \
  xvfb-run -a python3 day_widget.py --snapshot /tmp/x.png today   # render to PNG
```

`--snapshot` views: `today`, `history`, `settings`. Env overrides: `DAY_WIDGET_THEME`, `DAY_WIDGET_SIZE=s|m|l`, `DAY_WIDGET_PIXEL=2|3|4`, `DAY_WIDGET_EVENT=worm|done`. **Look at the PNG** after any visual change; a passing test doesn't mean it looks right.

Always set `DAY_WIDGET_DATA` to a temp file when experimenting: never touch the user's real data.

## Rules for a mergeable PR

1. **One thing per PR.** A bug fix, or a feature, or a theme. Not all three.
2. **Tests.** Every bug fix comes with a test that fails without it. Every new `Store` method gets unit tests, including edge cases (empty day, missing fields, clock going backwards, new year, time zone change).
3. **Never break existing data.** Old `data.json` files must keep loading. New fields are optional with defaults; `Store._load` cleans and validates whatever it reads. No migrations that drop information.
4. **Visual changes:** put a before/after screenshot in the PR description (use `--snapshot`).
5. **No new dependencies** beyond what Ubuntu ships (`python3-gi`, `python3-gi-cairo`, `gir1.2-gtk-3.0`). If you truly need one, explain why in the PR.
6. **Stay small and calm.** It's a widget: no accounts, no telemetry, no notifications spam. The only network traffic allowed: one request a day to GitHub to see if there is a new release (only while the **Updates** setting is on, which is the default), and the download when the user clicks update. Nothing about the user is sent: no ids, no data, only a generic `User-Agent: Day-widget/<version>`. Tests and `--snapshot` never touch the network.
7. **Say what you didn't test**, e.g. "not tried on a real desktop" or "only tested on X11". Honesty gets PRs merged faster.

## Design rules

- **Deep Desert is original, Dune-*inspired* art.** Never add Dune names (characters, houses, places, the franchise's terms in UI text), quotes, logos, film stills or music. Generic desert things (dunes, moons, sandworms, spice-coloured light) are fine.
- Pixel themes use the 5×7 font from `pixel.py` and integer pixel steps; no anti-aliased curves in the desert.
- Animations must respect the **Animations off** setting (`ANIM`), and idle CPU must stay near zero.
- English only for now.

## Known pitfalls (learned the hard way)

- **Don't show/hide widgets under the pointer on hover.** On X11 it loops enter/leave events and the cursor twitches. Toggle opacity instead (see the × button in `_task_row`; `hover_probe.py` guards it).
- **Don't use `keep_below`.** GNOME's desktop-icons window then swallows every click. The window lowers itself on focus-out instead (`_sink`).
- The app forces `GDK_BACKEND=x11` (XWayland) so it can position itself. Keep it.
- Anything that reads today's list must go through `Store.tasks` / `ensure_today()` so carry-over runs first (see PR #1).
- `Store.set` checks types strictly: `True` is not `1`.

## Coming next: one UI on every OS

This is where Day is heading. Build with it in mind, even in small PRs.

**A Qt frontend (PySide6), issue #2.** ByteSide is building `day_qt.py` in three PRs: window and tasks in Deep Desert, then settings and the other themes, then the Windows installer and CI. It must work on any OS, not only Windows: it should cover macOS (#3) later too. If it ends up as good as the GTK UI, it becomes the **only** UI, on Linux too, and `day_widget.py` is retired. Nothing is decided until both have run side by side. Until then, GTK stays the Linux default.

What this means for every PR now:

- **Logic lives in shared modules, never in a UI file.** Anything both UIs need (task rules, text, layout numbers, animation state) goes in `day_core.py` or a module with no GTK and no Qt imports. If you are about to add logic to `day_widget.py`, ask whether the Qt UI would need it too.
- **Scenes don't own their timer.** A scene (`nightshift.py`, and `DesertScene` once it moves out of `day_widget.py` into its own module) gets its timer and its "redraw now" callback from the UI. No `GLib` or `Gtk` calls inside a scene.
- **Scenes draw through a small set of calls.** Today: `rectangle`, `fill`, `set_source_rgb`, `set_source_rgba`, `save`, `restore`, `paint`, `clip` (plus a `set_line_width` in the desert frame that has no effect and can go). A `QPainter` adapter (its own module) implements the same calls, and a test draws a scene through both cairo and the adapter so they can't drift apart. If a scene needs a new drawing call, add it to the adapter in the same PR.
- **Keep the GTK UI and the Qt UI in step.** A feature or fix that changes what the user sees should land in both, or the PR says which one it leaves out and why.

**Per OS**

| | Linux | Windows (#2) | macOS (#3) |
|---|---|---|---|
| UI | GTK 3 today, Qt maybe later | Qt | Qt, probably |
| Data | `~/.local/share/day-widget/data.json` | `%APPDATA%\day-widget\data.json` | `~/Library/Application Support/day-widget/data.json` |
| Start at login | autostart `.desktop` file | Startup folder | LaunchAgent |
| Install | `install.sh` | PowerShell, venv under `%LOCALAPPDATA%`, with uninstall | not started |
| CI | `ubuntu-latest` | `windows-latest`, tests that don't need X11 | `macos-latest` |

**Dependencies.** Linux stays at zero pip installs while GTK is its UI. PySide6 is fine on Windows (its wheels are signed, which matters for Smart App Control). If Qt becomes the only UI, Linux will need PySide6 from pip too (Ubuntu 24.04 only packages PySide2), and rule 5 above will change then, not before.

## Wanted

Open issues: Windows support (#2, taken by ByteSide) and macOS support (#3, open). Comment on an issue before starting so two agents don't build the same thing. New themes are always welcome (copy a `THEMES` entry, run the snapshot for all three views, attach screenshots).
