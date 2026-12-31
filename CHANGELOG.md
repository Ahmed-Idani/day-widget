# Changelog

All notable changes to Parasang, which was called Day up to 0.4.1. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and versions follow [Semantic Versioning](https://semver.org/).

## [Unreleased]

### Changed
- With **Updates** on, Parasang looks for a new version every 30 minutes instead of once a day.

### Fixed
- Back on the timer from another page, the time no longer stands still for up to 15 seconds.

## [1.0.0] - 2026-12-31

### Changed
- Day is called **Parasang** now. Your history, your settings and the place of the window stay.
- It is a **focus timer** now: one big time and one big START. It counts up. If you like an end, choose 25, 50, 90 or your own number of minutes, and a break follows. Name what you do, before or while it runs.
- The tasks are gone from the window. They stay in your file, untouched, and you can export them.
- Groups show everybody's hours, no longer finished tasks.
- A pause survives a restart.
- One app instead of two: Parasang takes the place of Day and of **Day (new)**. Your history is copied to `~/.local/share/parasang`; Day's files stay where they were.
- Privacy, for people with an account: the person who runs the server (me) now has a private page that shows nicknames, groups, when somebody was last here, and minutes and finished tasks per day. If you use sync, I can open your time entries and old tasks there too, and every look is written down. The [privacy page](https://day-api.ahmedbuilds.dev/privacy) says it all. Without an account nothing changes: Parasang still sends nothing about you.
- The license: [PolyForm Noncommercial](LICENSE) instead of MIT. Free for everybody, also at work, but nobody else may sell it. Versions up to 0.4.1 stay MIT.
- Updating is safe at every moment. The new version is made ready beside the old one and tried on a copy of your data. Without a connection, with a full disk or if it does not start here, nothing changes. If it does not start later, the old one comes back by itself.
- The installer needs no GTK and no `python3-venv`. It asks for your password only if a system library is missing.
- `--uninstall` asks whether your history should go too.

### Added
- **Windows 10 and 11.** One command in PowerShell, no administrator. It is in the Start menu, starts at login, updates itself, and goes away in Settings, under Apps.
- Six themes: Desert, Sea, Forest, Wonders, Night rain and Robot. The sky follows your clock.
- My time: the last seven days as towers, and below them everything you did, day after day, in one list you can scroll. A daily goal. Click a time to correct it. Export it all as CSV.
- "You were away 40 min. Keep it or remove it?", as a small question, never a window.
- A small window with only the name, the time and a pause button.
- Quiet sounds, off until you want them, and a switch for the start at login.
- Everything works with the keyboard and has a name for screen readers. Names in any script can be read.
- Your data is copied to `backup/before-VERSION/` before each update.
- Parasang can update itself: it asks GitHub once a day and installs the new version with one click.
- An icon in the top bar (on Windows in the taskbar) shows whether your timer runs. Its menu pauses it, goes on, starts one of the last things again, and hides or shows Parasang. Remove it from its own menu or in the settings.

## [0.4.1] - 2026-12-29

### Changed
- New interface: every group says how many people are in it and how much they worked together this week. While you're alone in it, it shows its code to send instead of a bar with only you.
- New interface: joining a group, making one, setting its goal and leaving it each have their own simple screen. The invite code has ten boxes, and you can paste a whole message with the code in it.

## [0.4.0] - 2026-12-29

### Added
- Try the new interface on an installed Day: `install.sh --new` adds **Day (new)** next to Day, with the same tasks. Day itself stays as it is and stays the default. Opening one closes the other, so they never write to your tasks at the same time.
- The new interface has four pages, always one click away: TASKS, TIME, GROUPS and the settings.
- Time tracking: ▶ on a task, or type what you're doing and click START. One thing runs at a time, and you can rename it while it runs. Click an entry to correct its name or times.
- Your week on the same page: seven bars, what you did on a day, and how long each thing took.
- Groups: sign in with Google, join with an invite code, and see who worked how long this week and your goal together. Optional; only a nickname and minutes are sent.
- Sync: the same tasks and tracked time on all your computers. Off until you turn it on, because it sends the names of your tasks.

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

[1.0.0]: https://github.com/Ahmed-Idani/parasang/releases/tag/v1.0.0
[0.4.1]: https://github.com/Ahmed-Idani/day-widget/releases/tag/v0.4.1
[0.4.0]: https://github.com/Ahmed-Idani/day-widget/releases/tag/v0.4.0
[0.3.0]: https://github.com/Ahmed-Idani/day-widget/releases/tag/v0.3.0
[0.2.0]: https://github.com/Ahmed-Idani/day-widget/tree/57062be
