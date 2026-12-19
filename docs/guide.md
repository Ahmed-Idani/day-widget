# Day: user guide

Day is a small widget that sits on your desktop and shows what you have to do today, most important first. This guide covers everything you can do with it. Building or changing Day? See [architecture.md](architecture.md) and [AGENTS.md](../AGENTS.md) instead.

> **Coming with the next version:** Day is moving to a new UI toolkit (Qt) so it can run on Windows and macOS too. The **Updates** setting and the **[ UPDATE ]** button arrive with it. Everything else here works today.

- [Install](#install)
- [Your first day](#your-first-day)
- [Tasks](#tasks)
- [Days, carry-over and streaks](#days-carry-over-and-streaks)
- [History](#history)
- [Settings](#settings)
- [Updates](#updates)
- [Privacy and your data](#privacy-and-your-data)
- [Uninstall](#uninstall)
- [Troubleshooting](#troubleshooting)

## Install

**Linux** (Ubuntu 22.04 and 24.04, other GNOME desktops too). Open a terminal and run:

```bash
curl -fsSL https://raw.githubusercontent.com/Ahmed-Idani/day-widget/main/install.sh | bash
```

It installs the latest release into your home folder, adds **Day** to your apps and to startup, and opens it. It may ask for your password once, to install a few system packages. Prefer clicking? Use the [install page](https://ahmed-idani.github.io/day-widget/).

**Windows and macOS** are on the way ([#2](https://github.com/Ahmed-Idani/day-widget/issues/2), [#3](https://github.com/Ahmed-Idani/day-widget/issues/3)).

## Your first day

1. Show your desktop (<kbd>Super</kbd>+<kbd>D</kbd>). Day sits there, behind your apps.
2. Type a task in the **new task** line and press <kbd>Enter</kbd>.
3. Tick it off when it's done. In Deep Desert, a sandworm breaches the dunes.
4. Drag the widget by any empty spot to where you want it. It remembers.

## Tasks

| To… | Do this |
|---|---|
| Add a task | Type it, press <kbd>Enter</kbd>. |
| Set its priority while typing | Start or end it with `!!!` (high), `!!` (medium) or `!` (low): `!!! call the bank`. |
| Change the default priority | Click the `!!` next to the new task line. |
| Finish a task | Click its box. Click again to undo. |
| Change a task's priority | Click its `!` marks. |
| Reorder | Drag a task onto another one. It takes that task's priority. |
| Rename | Double-click it. <kbd>Enter</kbd> saves, <kbd>Esc</kbd> cancels. |
| Delete | Hover over it and click **×**. |

Tasks are always shown open first, then by priority, then in your own order.

## Days, carry-over and streaks

- **A new day starts at midnight** in your time zone (see [Settings](#settings)).
- **Nothing gets lost.** A task you didn't finish moves to the next day and shows how long it has been rolling, for example *↪ 3rd day*.
- **Nothing rots.** After three days of rolling over, a task turns orange and offers **let go**: do it, or drop it. It stays in History either way.
- **The ring** fills as you finish today's tasks.
- **The streak** counts the days in a row on which you finished everything.

## History

Click **[ HISTORY ]** to see every past day: what you did, and what moved on. Click a day to open or close it. **[ < TODAY ]** takes you back.

## Settings

Click **[ SETTINGS ]**.

| Setting | Choices | Default | What it does |
|---|---|---|---|
| Theme | Desert, Robot | Desert | Deep Desert: dunes, two moons, a sandworm. Night Shift (Robot): Cron the robot and his server rack. |
| Size | S, M, L | M | How big the widget is. |
| Animations | On, Off | On | Off stops all movement, for a quieter desktop. |
| Pixel size | 2, 3, 4 | 3 | How chunky the pixel art is. |
| Time zone | System, or a common zone | System | Decides when "today" starts. |
| Updates | On, Off | On | Checks once a day for a new version. See [Updates](#updates). |

## Updates

While **Updates** is on, Day asks GitHub once a day whether a new version exists. If one does, **[ UPDATE ]** appears. Click it and Day downloads the new version, checks it is the genuine release (its checksum must match), installs it and restarts. Your tasks are never touched, and the previous version is kept in case something goes wrong.

Turn **Updates** off and Day never connects to the internet. You can still update by running the install command again.

Running Day from a copy of the source code (a `git clone`)? Update with `git pull`.

## Privacy and your data

- **No account, no cloud, no tracking.** Your tasks never leave your computer.
- **The only network traffic** is the daily update check while **Updates** is on, and the download when you click update. Nothing about you is sent: no id, no tasks, no usage data.
- **Your tasks are one file:** `~/.local/share/day-widget/data.json` on Linux. Back it up, sync it, read it. It's plain JSON.
- **Day never overwrites a file it can't read.** If `data.json` is ever damaged, Day keeps a copy next to it (`data.json.broken-…`) and starts fresh.

## Uninstall

```bash
curl -fsSL https://raw.githubusercontent.com/Ahmed-Idani/day-widget/main/install.sh | bash -s -- --uninstall
```

Your tasks stay in `data.json`. Use `--purge` instead of `--uninstall` to delete them too.

## Troubleshooting

**I can't see it.** It is behind your windows on purpose. Press <kbd>Super</kbd>+<kbd>D</kbd>, or open **Day** from your apps to bring it forward.

**It covers my desktop icons.** Drag it somewhere empty. It opens there from now on.

**It opens off-screen after I unplugged a monitor.** Day checks for this and moves back to the top of your main screen. If it doesn't, quit it, then start it again from your apps.

**Why XWayland?** GNOME on Wayland doesn't let an app choose where its window goes. Day runs through XWayland (part of Ubuntu) so it can remember its place and stay behind your windows.

**The update failed.** Nothing changed: the old version keeps running. Try again later, or run the install command again.

**Something else?** [Open an issue](https://github.com/Ahmed-Idani/day-widget/issues/new/choose) with what happened, what you expected, and your system (`lsb_release -ds`, `echo $XDG_SESSION_TYPE`).
