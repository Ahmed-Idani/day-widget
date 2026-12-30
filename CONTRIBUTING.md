# Working on Parasang

You need Python 3.10 or newer and git. That is all.

```bash
git clone https://github.com/Ahmed-Idani/parasang.git && cd parasang
python3 dev.py setup       # once, takes a minute
python3 dev.py run         # the app, on made-up data
```

If you use Parasang yourself, keep it open. The copy you work on has its own data in `.dev/` and never sees yours.

| | |
|---|---|
| `python3 dev.py run --fresh` | as if somebody opened it for the first time |
| `python3 dev.py test` | all tests, in about three minutes. No window opens. Those of the server need Docker, or are skipped. |
| `python3 dev.py test tests/test_focus.py` | one file |
| `python3 dev.py check` | what CI asks for: lint and all tests |
| `python3 dev.py coverage out/` | which lines the tests run, as pages to click through |
| `python3 dev.py picture out.png` | the app as a picture, for your pull request |

On Windows, write `py` instead of `python3`.

## Where things are

```
src/parasang/
  timer/     the clock, what counts as focus, the week, the story
  pages/     what each page shows and what a click does
  scenes/    the themes
  art/       the pixel font, colours, drawing
  online/    account, groups, sync
  system/    per system: paths, login, updates, sounds, the icon in the bar
  qt/        the window. The only part that knows Qt.
server/      the optional server for groups and sync, and the help site
site/        the install page
tests/       one file for each part
```

One rule holds it together: **everything outside `qt/` works without a window.** So the timer can be tested with a clock that runs backwards, and a scene can be drawn into plain bytes. If you find yourself importing PySide6 anywhere else, the thing belongs somewhere else. A test watches this. More in [docs/architecture.md](docs/architecture.md).

## Draw a theme

A theme is one file in `src/parasang/scenes/`. It gets a moment, say *24:13, running, a quarter to seven in the evening, near the third place*, and draws it with rectangles.

1. Read `scenes/journey.py`, the desert. Then copy it and change one thing.
2. Add it to `THEMES` in `scenes/__init__.py`. Now you can pick it in the settings.
3. Give it a story: twenty places with one line each, in `timer/stories.py`.
4. Look at it at every hour, paused, on a break and at the goal: `python3 tests/scene_pictures.py out/ yourtheme`.

Three things to keep:
- The time can be read at a glance.
- When nothing moves, nothing is drawn. With "Animations" off, nothing moves.
- All of it is yours. No characters, names or pictures from films, games or books.

## Your pull request

- **Bigger than a fix? Open an issue first.** The [roadmap](ROADMAP.md) says what fits. Comment on an issue to take it. After two quiet weeks it is free again.
- **One thing at a time.** A fix, a feature or a theme.
- **A fixed bug gets a test** that fails without the fix.
- **Old data must open.** People have years in these files. Never drop a field you don't know.
- **If it looks different, show it:** a picture before and one after.
- **Say what you didn't try**, like "only on GNOME". Nobody will mind.
- **Add yourself** to [CONTRIBUTORS.txt](CONTRIBUTORS.txt).
- **Your work stays yours.** With the pull request you give it to the project under the [MIT license](LICENSE-MIT). Parasang itself is [PolyForm Noncommercial](LICENSE), so only the owner may sell it, with your part in it. If that is not for you, better know it now.

New here? Look for the label `good first issue`.

**You work with an AI agent?** Fine. It has to read [AGENTS.md](AGENTS.md), and you have to understand what you send.

## Branches

```
main ──●──●──●──●──●──►    always works, and changes only by pull request
          │        │
        v1.0.0   v1.1.0    a tag is a release, and never moves
```

Work on a small branch with a name like `fix/timer-sleep` or `feature/android`. It is deleted after the merge. There are no branches for releases: people update to the newest version. Only if `main` has moved on and 1.0 needs a fix alone, `release/1.0` starts at its tag.

## Make a release

For maintainers.

1. Put today's date in `CHANGELOG.md` and the version in `src/parasang/__init__.py`, and merge that.
2. `git tag v1.2.3 && git push origin v1.2.3`

GitHub checks that both versions match, runs everything and publishes it. Until then nothing on `main` reaches the people who use it.
