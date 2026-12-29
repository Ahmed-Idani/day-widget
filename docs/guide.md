# Day: user guide

Day is a small widget that sits on your desktop and shows what you have to do today, most important first. This guide covers everything you can do with it. Building or changing Day? See [architecture.md](architecture.md) and [AGENTS.md](../AGENTS.md) instead.

> **Coming with the next version:** Day is moving to a new UI toolkit (Qt) so it can run on Windows and macOS too. The **Updates** setting and the **[ UPDATE ]** button arrive with it. Everything else here works today.

- [Install](#install)
- [Trying the new interface](#trying-the-new-interface)
- [Your first day](#your-first-day)
- [Tasks](#tasks)
- [Days, carry-over and streaks](#days-carry-over-and-streaks)
- [Tracking your time](#tracking-your-time)
- [Groups](#groups)
- [Sync](#sync)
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

## Trying the new interface

The next Day has a new interface with [time tracking](#tracking-your-time), statistics and [groups](#groups). On Linux you can try it now, next to the Day you have:

```bash
curl -fsSL https://raw.githubusercontent.com/Ahmed-Idani/day-widget/main/install.sh | bash -s -- --new
```

- **What it does:** updates Day, downloads PySide6 (about 85 MB, 265 MB on disk) into Day's own folder, and adds **Day (new)** to your apps. In a terminal it is `day-widget --new`. On Ubuntu it needs `python3-venv`, and tells you if that is missing. It may ask for your password to install a few system libraries.
- **Your tasks are the same** in both. Only one Day is open at a time: opening one closes the other. Everything is saved when you do it; only a text you are still typing is lost.
- **Day stays the default.** It is still the one that opens when you log in.
- **It can't slow your computer down:** where systemd allows it, it gets at most 400 MB of memory and one CPU core.
- **After an update** it may say that it wants other libraries. Run the command above again.
- **Remove it:** [uninstalling](#uninstall) Day removes both.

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

## Tracking your time

> In the [new interface](#trying-the-new-interface) only.

Tasks are what you plan. Time entries are what you did. They work together, but one doesn't need the other.

| To… | Do this |
|---|---|
| Track a task | Click **▶** on it. Click **▮▮** to pause. Only one thing runs at a time. |
| Track anything else | Open **[ TRACK ]**, type what you're doing, click **START**. Or pick one of today's tasks there. |
| Change the name of what runs | Click the name. |
| Go on with something from before | Click **▶** on its entry. |
| Add time you forgot to track | Type it with its times: `biology 9:00-10:30`. |
| Correct an entry | Double-click it and change the name or the times. |
| Sort your time into categories | Put a `#tag` in the name: `chapter 7 #biology`. You can add it later, by changing the name. |
| Plan how long a task takes | Add it when you type the task: `lab report ~45m`, `~1h30`. |

**What happens to the time when…**

- **you finish the task:** the timer stops, and the time is kept.
- **you delete the task:** the time stays, under the task's last name. To remove it, delete the entry.
- **the task moves to tomorrow:** its time goes on adding up.
- **the computer sleeps, or Day closes:** the entry ends at the last full minute.

Day never watches your keyboard or mouse, so it can't know that you walked away. After two hours without a pause the name of the running entry changes colour, in case you forgot it.

**[ STATS ]** shows the last 7, 30 or 90 days: hours a day and your categories. **[ BIGGER ]** opens a window with more: when you work best, priorities, and what you planned against what it took. Point at anything to see its exact value. Day only draws a conclusion when there is enough to go on.

**[ HISTORY ]** starts with a calendar: the stronger the colour, the more you finished that day. Click a day to go to it. Every day shows a mark for each task: a full block is done, an arrow moved to the next day, an empty one is still open.

## Groups

Study or work next to each other: a private group sees who did how much this week. Open it with **[ GROUPS ]** on the TRACK page. You need an account for this and for [sync](#sync), and for nothing else.

- **Sign in with Google.** Your browser opens. Day learns neither your email nor your name; you start as "Nomad 1234" and can change that under **[ ACCOUNT ]**.
- **NEW GROUP** makes one: **COPY INVITE** and send the code to your friends. **JOIN WITH A CODE** if you got one; the code you just copied is already filled in.
- **All your groups** are on one page, with your place in each. Click one to see everybody. You can be in 3 groups, with up to 20 people each.
- **The goal** is for everybody together, in hours a week. Who started the group sets it.
- **The week** starts on Monday. Time from before you joined stays private.
- **Leave this group** is under its ranking, **sign out** and **delete account** are under **[ ACCOUNT ]**. Deleting removes everything at once; the server's nightly backups forget it within 14 days.

## Sync

> In the new Qt interface only.

The same tasks and tracked time on all your computers. It is **off until you turn it on**, because it sends more than groups do: your tasks and your tracked time, with their names, go to Day's server, and whoever runs it can read them. Your groups can't.

- **Turn it on** on each computer: click the gear on the first page, sign in with the same account, open **ACCOUNT AND SYNC**, click **sync my computers**, read what is sent, click **yes, sync them**.
- **When:** a few seconds after a change, at the start, and every five minutes. Offline, Day works as always and catches up later, even after weeks.
- **Changed on both computers?** A tick here and a new name there both stay. If both changed the same thing, the later change wins. If you delete a task on one and change it later on the other, it stays.
- **What stays on its computer:** settings, the window's place and a running timer. A time entry travels once you pause it.
- **The first time,** the lists of both computers are put together. A task you had typed on both is there twice: delete one.
- **turn sync off** stops it on this computer. The server keeps its copy, and turning it on again goes on from there.
- **turn off and erase** also deletes the server's copy. Your computers keep all their tasks, and your other computers stop syncing too.
- **Your clock may be hours off.** If it is off by more than a day, sync waits until you set it right.

## History

Click **[ HISTORY ]** to see every past day: what you did, and what moved on. Click a day to open or close it. **[ < TODAY ]** takes you back.

In the new Qt interface, History also shows the time you tracked, for each day and for each task on it:

- **A task that rolled over** is on every day it was open, marked **↪**. It counts once, on the day you finished it. Its time is shown on the day you worked on it; point at it to see all of it.
- **other work** is time you tracked without a task, or on a task that wasn't planned for that day.
- **show more** at the end of the list brings older days, 14 at a time.

## Settings

Click **[ SETTINGS ]**, or the gear in the [new interface](#trying-the-new-interface).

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

- **No account needed, no tracking.** Your tasks never leave your computer, unless you turn on [sync](#sync).
- **If you sign in for groups,** Day sends your nickname, and for each of the last seven days your minutes and how many tasks you finished. Never what they are. Your group sees the same.
- **If you turn on sync,** Day sends your tasks, time entries and estimates with their names. They are stored so that whoever runs the server can read them, and only your own account gets them back. **turn off and erase** deletes them at once; the server's nightly backups forget them within 14 days. Signing in alone never turns sync on.
- **Without an account, the only network traffic** is the daily update check while **Updates** is on, and the download when you click update. Nothing about you is sent: no id, no tasks, no usage data.
- **Your time** is in `time.json` in the same folder, and what sync remembers in `sync.json`.
- **Only you can read these files.** Other users of the computer can't.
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
