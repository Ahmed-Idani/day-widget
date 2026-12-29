# Contributing to Day

**Using an AI agent?** Point it at [AGENTS.md](AGENTS.md) first (Claude Code reads it automatically through `CLAUDE.md`). AI-written PRs are welcome when they follow those rules.

Thanks for helping! Day is small on purpose: plain Python, GTK 3, no build step.

## Claiming an issue

1. Pick an issue and comment on it. Ask to be assigned.
2. The maintainer assigns you. Then it's yours.
3. If nothing happens for 14 days (no pull request, no update), the issue is free again and someone else can take it.

New here? Look for the `good first issue` label. Those are good first steps, like a new theme. Issues labelled `theme` are about themes.

## Get it running

```bash
git clone https://github.com/Ahmed-Idani/day-widget.git
cd day-widget
sudo apt install python3-gi python3-gi-cairo gir1.2-gtk-3.0 python3-pytest xvfb
python3 day_widget.py                      # runs from the clone, using your real tasks
DAY_WIDGET_DATA=/tmp/try.json python3 day_widget.py   # or with a throwaway file
```

Only one copy runs at a time. If the installed widget is open, quit it first (`pkill -f day_widget.py`).

## Where things are

| File | What it does |
|---|---|
| `day_core.py` | Data model: days, tasks, carry-over, streak, settings, saving. No GTK. |
| `themes.py` | Colour themes and the CSS built from them. |
| `look.py` | The current look (theme, pixel size, size, animations) built from the settings. No GTK. |
| `pixel.py` | Pixel-art helpers: 5×7 font, shapes, dunes, worm path. Cairo only. |
| `scenes.py` | Which scene each theme can use (`SCENES`), and how a UI runs a scene. No GTK. |
| `desert.py` | The Deep Desert scene: stars, moons, dunes, the sandworm. No GTK. |
| `nightshift.py` | The Night Shift scene: Cron the robot, his rack, the city. No GTK. |
| `updates.py` | Checks GitHub for a new release, downloads it, checks it and installs it. No GTK, no Qt. |
| `MANIFEST.txt` | The files that get installed. Add new app files here, or they won't reach users. |
| `day_widget.py` | The GTK 3 widget: window, today / history / settings pages, the scene timer. |
| `day/viewmodels.py` | What the today page shows (dates, texts, rows in order). Both UIs build their page from it. No GTK, no Qt. |
| `day/platform.py` | Per-OS facts: where the data file lives on Linux, Windows and macOS. |
| `day/qt/` | The Qt UI (PySide6), the one that is replacing GTK: `app.py`, `window.py`, `today.py`, `widgets.py`, `painter.py`. Today page so far. |
| `install.sh` | One-command installer / uninstaller. |
| `site/` | The install page on GitHub Pages. `bash site/build.sh /tmp/site` puts it together; `.github/workflows/pages.yml` publishes it. |
| `tests/` | `test_core.py`, `test_pixel_and_themes.py`, `test_look.py`, `test_scenes.py`, `test_viewmodels.py`, `test_platform.py` and `test_architecture.py` need no screen; `test_ui_smoke.py` starts the real widget; `test_qt_painter.py` and `test_qt_ui.py` need PySide6 and skip without it. |

## Tests

```bash
xvfb-run -a python3 -m pytest -q          # everything, on a virtual screen
python3 -m pytest -q tests/test_core.py   # just the data model, instantly
```

Please add a test for any bug you fix or edge case you handle.

The Qt UI and its tests need PySide6, in a venv that also sees Ubuntu's pycairo (the canvas test draws with both):

```bash
python3 -m venv --system-site-packages /tmp/qt && /tmp/qt/bin/pip install --require-hashes -r requirements.txt
/tmp/qt/bin/python -m day.qt.app                                   # run it
QT_QPA_PLATFORM=offscreen /tmp/qt/bin/python -m pytest -q tests/test_qt_painter.py tests/test_qt_ui.py
DAY_WIDGET_DATA=/tmp/x.json /tmp/qt/bin/python -m day.qt.app --snapshot /tmp/x.png   # a picture
```

CI also checks the Python code with pyflakes. To run it yourself:

```bash
sudo apt install python3-pyflakes
python3 -m pyflakes *.py tests/*.py
```

What CI runs:

- **Always** (seconds): pyflakes, `shellcheck` on the shell scripts, and the tests that need no screen.
- **When code changes** (anything but docs): the whole suite on Ubuntu 22.04 and 24.04 with the real widget on a virtual screen, the Qt tests with PySide6 (job `qt`), and a fresh install on Ubuntu 24.04. A pull request that only changes docs (`*.md`, `docs/`, `site/`, issue templates) skips these; they show as skipped, not failed. `.github/needs-gui.sh` decides.
- **On `main`, on a release and when started by hand**: everything, always.

A new push to a pull request cancels its older run. The GUI tests run in parallel (`python3-pytest-xdist`), except the hover test, which moves the mouse and runs alone:

```bash
sudo apt install python3-pytest-xdist
xvfb-run -a python3 -m pytest -q -n auto -k "not hover_flicker"
xvfb-run -a python3 -m pytest -q -k hover_flicker
```

## Preview without touching your desktop

```bash
DAY_WIDGET_DATA=/tmp/x.json DAY_WIDGET_THEME=desert DAY_WIDGET_EVENT=worm \
  xvfb-run -a python3 day_widget.py --snapshot /tmp/x.png today
```

Views: `today`, `history`, `settings`. Also `DAY_WIDGET_SIZE=s|m|l`, `DAY_WIDGET_PIXEL=2|3|4` and `DAY_WIDGET_TODAY=YYYY-MM-DD` (pins the date). If you change how something looks, include a before/after snapshot in your pull request.

`tests/test_golden.py` checks that both themes still look like the reference images in `tests/golden/`. If your PR changes the look on purpose, regenerate them on Ubuntu 24.04 (the reference system; elsewhere these tests are skipped) with `DAY_WIDGET_UPDATE_GOLDEN=1 xvfb-run -a python3 -m pytest -q tests/test_golden.py` and show before/after.

## Adding a theme

1. Copy an entry in `THEMES` in `themes.py`, give it a new key, change the colours.
2. Add the key to `ORDER`.
3. `tests/test_pixel_and_themes.py` checks it has every colour it needs, and `tests/test_scenes.py` that its `"scene"` is in `SCENES` (`scenes.py`). A brand-new scene is a new module plus one line in `SCENES`.

## Pull requests

When you open a pull request, GitHub fills in a short template ([.github/pull_request_template.md](.github/pull_request_template.md)). Fill in each part. Keep each pull request to one thing: a bug fix, a feature or a theme.

## Releasing

The installer installs the latest release, so `main` can move without reaching users until a release is cut. The version lives in one place: `__version__` in `day_widget.py`.

For maintainers:

1. In `CHANGELOG.md`, change `## [X.Y.Z] - unreleased` to today's date, e.g. `## [0.3.0] - 2026-12-20`.
2. Make sure `__version__` is `X.Y.Z` (bump it if needed). Merge that to `main`.
3. Tag and push: `git tag vX.Y.Z && git push origin vX.Y.Z`.

The Release workflow checks the tag matches `__version__`, runs the tests, and publishes a GitHub release with that version's CHANGELOG section. New installs get it right away. After the release, add a new `## [next] - unreleased` section at the top.

## Ground rules

- Keep it simple and opinionated: a new setting needs a good reason.
- The data file must stay backward compatible: old files must still open (add a test).
- Original art only. Don't add copyrighted names, logos or assets from films, games or books.
- Be kind in issues and reviews.
