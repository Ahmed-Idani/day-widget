# Changelog

All notable changes to Day. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and versions follow [Semantic Versioning](https://semver.org/).

## [Unreleased]

### Added
- Try the new interface on an installed Day: `install.sh --new` adds **Day (new)** next to Day, with the same tasks. Day itself stays as it is and stays the default. Opening one closes the other, so they never write to your tasks at the same time.
- Time tracking in the Qt interface: ▶ on a task or the new TRACK page, entries you can edit, `~30m` estimates and `#tags`.
- Groups: sign in with Google, join with an invite code, and see the week's ranking and your goal together. Optional; only minutes and counts are sent.
- History in the Qt interface: a calendar of your days, a mark for every task (done, moved on, open), and the time you tracked. Long histories open 14 days at a time.
- Settings in the Qt interface, behind the gear on the first page.
- Sync: the same tasks and tracked time on all your computers. Off until you turn it on, because it sends the names of your tasks.
- Statistics: a STATS page in the widget with your hours and categories, and a bigger window with when you work and planned against taken.

### Changed
- The scenes stand still a minute after you last pointed at the widget. Deep Desert used about 5% of a CPU core all day.
- The Qt interface repaints only the stars, sand and dunes that moved, not the whole card. The picture is the same, for less than half the CPU in calm moments and about 45% less when a task is finished.

### Security
- Your tasks file can only be read by you. Existing files are fixed when Day starts.
- Other users of the computer can't talk to a running Day (Qt interface), or sign it in to their own account.
- The installer checks the release's checksum before it changes anything, and half a download does nothing.

## [0.3.0] - 2026-12-19

### Changed
- The installer installs the latest **release** instead of the newest code on `main`, and says which version it installs. Set `DAY_WIDGET_VERSION=v0.3.0` to pick a release, or `DAY_WIDGET_BRANCH=main` to get the newest code.
- The installer rebuilds the app folder from the files listed in `MANIFEST.txt`, so files from older versions go away. Your tasks live outside that folder and are never touched.

### Removed
- The Frosted and Midnight themes (#9). Day now has two pixel-art themes: Deep Desert and Night Shift. If you used one of the removed themes, Day opens in Deep Desert.

### Fixed
- In History, "Today" and "Yesterday" followed the computer's date instead of the time zone chosen in Settings (#13).

### Added
- Releases: pushing a version tag runs every CI check and publishes a GitHub release with notes, a source archive and its SHA-256 checksum (`SHA256SUMS`).
- The groundwork for updating from inside the app: checking for a new release, verifying its checksum and installing it with a backup (#22). Nothing in 0.3.0 uses it yet, so Day still makes no network requests. The **Updates** setting and button come with the next version.
- A security policy (`SECURITY.md`) with private reporting, plus Dependabot, CodeQL and secret scanning on the repository (#19).
- For contributors: golden snapshot tests that catch any change in how the widget looks (#13), a Python linter (#12), faster CI that tests only what a change needs (#21), a PR template and a way to claim issues (#11), and `docs/architecture.md` describing the move to Qt (#16).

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
