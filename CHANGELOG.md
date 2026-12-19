# Changelog

All notable changes to Day. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and versions follow [Semantic Versioning](https://semver.org/).

## [0.3.0] - unreleased

### Changed
- The installer copies the files listed in the new `MANIFEST.txt`, and rebuilds the app folder each time (old files from earlier versions go away). Your tasks are not in it and stay where they are.
- The installer now installs the latest release instead of the newest code on `main`. Set `DAY_WIDGET_VERSION=v0.3.0` to pick a release, or `DAY_WIDGET_BRANCH=main` to get the newest code.

### Removed
- The Frosted and Midnight themes (#9). Day now has two pixel-art themes: Deep Desert and Night Shift. If you used one of the removed themes, Day opens in Deep Desert.

### Added
- For contributors: golden snapshot tests that catch changes in how the widget looks, and a Python linter in CI.
- Updates from inside the app (the logic; the button comes in the UI). Once a day Day asks GitHub if there is a new release, and can download it, check its SHA-256 checksum and install it, keeping the previous version as a backup. It tells the app when `requirements.txt` changed, so the libraries can be updated too. Your tasks are never touched. Nothing about you is sent. A new **Updates** setting turns the check off; it is on by default.
- A release workflow: pushing a version tag runs the same checks as CI and publishes a GitHub release with a source archive and its SHA-256 checksum (`SHA256SUMS`).

## [0.2.0] - 2026-12-19

First public version. It was never tagged as a release.

### Added
- A desktop widget for today's tasks, stacked by priority (`!!!`, `!!`, `!`), with a progress ring, a streak and a history of every day.
- Unfinished tasks move to tomorrow and show how long they have been rolling. After 3 days they offer **let go**.
- Deep Desert, a pixel-art desert theme where a sandworm breaches when you finish a task. It is the default for new installs.
- Night Shift, a pixel-art theme with Cron, a small robot who minds a server rack (#5).
- A one-command installer for Ubuntu and other GNOME desktops, with `--uninstall` and `--purge`.
- An install page on GitHub Pages, with an animated Deep Desert preview (#7, #8).

### Fixed
- Tasks are kept when the day goes back, for example after a time zone change (#6).
- Tasks carry over even if the list is changed before the new day starts.
- A task rolled over to another day is counted once in History, on the day it ends up.
- The cursor no longer twitches when moving over tasks.
- The window comes to the front without GNOME warnings.

[0.3.0]: https://github.com/Ahmed-Idani/day-widget/releases/tag/v0.3.0
[0.2.0]: https://github.com/Ahmed-Idani/day-widget/tree/57062be
