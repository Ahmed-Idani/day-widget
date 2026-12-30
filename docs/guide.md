# Day: user guide

Day is a small widget that sits on your desktop and shows what you have to do today, most important first. This guide covers everything you can do with it. Building or changing Day? See [architecture.md](architecture.md) and [AGENTS.md](../AGENTS.md) instead.

- [Install](#install)
- [If you had Day](#if-you-had-day)
- [Your first day](#your-first-day)
- [Tasks](#tasks)
- [Days, carry-over and streaks](#days-carry-over-and-streaks)
- [Tracking your time](#tracking-your-time)
- [The icon in the top bar](#the-icon-in-the-top-bar)
- [Groups](#groups)
- [Sync](#sync)
- [History](#history)
- [Settings](#settings)
- [Updates](#updates)
- [Privacy and your data](#privacy-and-your-data)
- [Uninstall](#uninstall)
- [Troubleshooting](#troubleshooting)

## Install

**Linux** (Ubuntu 22.04 or newer, Debian 12 or newer, Fedora; GNOME and other desktops). Open a terminal and run:

```bash
curl -fsSL https://raw.githubusercontent.com/Ahmed-Idani/day-widget/main/install.sh | bash
```

It installs the latest release into your home folder, adds **Parasang** to your apps and to startup, and opens it. It downloads about 90 MB, and needs 450 MB of free space while it works and 250 MB after. If a system library is missing it asks for your password once, to install it. Prefer clicking? Use the [install page](https://ahmed-idani.github.io/day-widget/).

**Windows and macOS** are on the way ([#2](https://github.com/Ahmed-Idani/day-widget/issues/2), [#3](https://github.com/Ahmed-Idani/day-widget/issues/3)).

## If you had Day

Parasang is the next version of Day. Run the install command above once: it finds your Day and updates it.

- **Your history stays**, with your settings and the place of the window. A copy from before the update is in `~/.local/share/day-widget/backup/`.
- **One app.** **Day (new)** is gone from your menu, and `day-widget --new` opens Parasang.
- **At login** it opens if Day did. If you had switched that off or removed it, it stays so.
- **If Parasang does not start** on your computer, Day comes back by itself.
- **The old system packages** (GTK for Python) stay, because other programs may use them.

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

**In the [new interface](#if-you-had-day)** a task is important or it isn't: click the **!** on its row, or the one next to **ADD** before you add it. Click a task's name to change it.

## Days, carry-over and streaks

- **A new day starts at midnight** in your time zone (see [Settings](#settings)).
- **Nothing gets lost.** A task you didn't finish moves to the next day and shows how long it has been rolling, for example *↪ 3rd day*.
- **Nothing rots.** After three days of rolling over, a task turns orange and offers **let go**: do it, or drop it. It stays in History either way. (The new interface only turns the line orange; **×** deletes the task.)
- **The ring** fills as you finish today's tasks.
- **The streak** counts the days in a row on which you finished everything.

## Tracking your time

> In the [new interface](#if-you-had-day) only.

Four places at the bottom, on every page: **TASKS**, **TIME**, **GROUPS** and a gear for the settings. **▮▮** next to TIME means that something is running.

| To… | Do this |
|---|---|
| Time a task | Click **▶** on it. Click **▮▮** to pause. |
| Time anything else | On **TIME**, type what you're doing and click **START**. |
| Change the name of what runs | Click its name, or the pen. If it is a task, the task gets the new name too. |
| Go on with something from before | Click **▶** on its entry. |
| Correct an entry | Click it, and change the name or the times. |
| Add time you forgot to track | Start it, pause it after a few seconds, then click the entry and correct its times. |
| Delete an entry | Hover over it and click **×**. |

**One thing at a time.** While something runs, nothing else can be started: pause it first.

**What happens to the time when…**

- **you finish the task:** the timer stops, and the time is kept.
- **you delete the task:** the time stays, under the task's last name. To remove it, delete the entry.
- **the task moves to tomorrow:** its time goes on adding up.
- **the computer sleeps, or Day closes:** the entry ends at the last full minute.

Day never watches your keyboard or mouse, so it can't know that you walked away.

**Your week** is the seven bars on the TIME page. Click a day to see what you did on it: what you tracked, and the tasks you finished (**✓**). **7 DAYS** shows how long each thing took over the whole week. **◂** and **▸** go to older and newer weeks. Two entries at the same time count once in the totals.

## The icon in the top bar

> In the [new interface](#if-you-had-day) only.

A small camel beside the icons of your other apps, in the top bar on Linux and in the corner of the taskbar on Windows. It walks with the sun on its back while your timer runs, and carries **▮▮** while it is paused.

![The menu of the icon while nothing runs, while the timer runs, and while it is paused](design/tray/menu.png)

- **Click it** for the menu: pause, go on or stop, start one of the last three things again, open the settings, quit. **Start…** opens the TIME page to type something new.
- **Pause** keeps the thing ready, so **Resume** goes on with it. **Stop** puts it away. The time is kept either way.
- **Show Day** brings it in front of your windows until you click elsewhere. **Hide Day** takes it off the desktop; the timer goes on.
- **On Windows** a left click shows or hides Day, and a right click opens the menu. On Ubuntu a double click does the same as that left click.
- **Remove this icon** takes it away for good. To get it back, click **On** next to **Icon in the top bar** in the settings.
- **Hidden, and no icon?** Open Day from your apps and it is back. Day also comes back by itself if the bar with the icon goes away.

## Groups

> In the [new interface](#if-you-had-day) only.

Study or work next to each other: a private group sees who worked how long this week. You need an account for this and for [sync](#sync), and for nothing else.

- **Sign in with Google** on the GROUPS page. Your browser opens. Day learns neither your email nor your name; you start as "Nomad 1234" and can change that in the settings.
- **NEW GROUP** makes one. While you're alone in it, it shows its code: press **COPY** and send it to your friends. Later, **INVITE** next to its name copies the code.
- **JOIN A GROUP** if you got a code. Type or paste it; the code you just copied is already filled in.
- **All your groups** are on one page, with everybody in them. You can be in 3 groups, with up to 20 people each.
- **The goal** is for everybody together, in hours a week. Who started the group sets it, under **⋯**.
- **The week** starts on Monday. Time from before you joined stays private.
- **Leave a group** under **⋯**. **SIGN OUT** and **delete account** are in the settings. Deleting removes everything at once; the server's nightly backups forget it within 14 days.

## Sync

> In the [new interface](#if-you-had-day) only.

The same tasks and tracked time on all your computers. It is **off until you turn it on**, because it sends more than groups do: your tasks and your tracked time, with their names, go to Day's server, and whoever runs it can read them. Your groups can't.

- **Turn it on** on each computer: click the gear, sign in with the same account, click **On** next to **Same tasks on all my computers**, read what is sent, click **YES, SEND THEM**.
- **When:** a few seconds after a change, at the start, and every five minutes. Offline, Day works as always and catches up later, even after weeks.
- **Changed on both computers?** A tick here and a new name there both stay. If both changed the same thing, the later change wins. If you delete a task on one and change it later on the other, it stays.
- **What stays on its computer:** settings, the window's place and a running timer. A time entry travels once you pause it.
- **The first time,** the lists of both computers are put together. A task you had typed on both is there twice: delete one.
- **Off** stops it on this computer. The server keeps its copy, and turning it on again goes on from there.
- **erase the synced copy**, which appears once sync is off, deletes the server's copy. Your computers keep all their tasks, and your other computers stop syncing too.
- **Your clock may be hours off.** If it is off by more than a day, sync waits until you set it right.

## History

Click **[ HISTORY ]** to see every past day: what you did, and what moved on. Click a day to open or close it. **[ < TODAY ]** takes you back.

The [new interface](#if-you-had-day) has no History page: its TIME page shows the tasks you finished on each day. Nothing is deleted, and Day itself still shows all of it.

## Settings

Click **[ SETTINGS ]**, or the gear in the [new interface](#if-you-had-day).

| Setting | Choices | Default | What it does |
|---|---|---|---|
| Theme | Desert, Robot | Desert | Deep Desert: dunes, two moons, a sandworm. Night Shift (Robot): Cron the robot and his server rack. |
| Size | S, M, L | M | How big the widget is. |
| Animations | On, Off | On | Off stops all movement, for a quieter desktop. |
| Pixel size | 2, 3, 4 | 3 | How chunky the pixel art is. |
| Time zone | System, or a common zone | System | Decides when "today" starts. |
| Icon in the top bar | On, Off | On | The [icon with the menu](#the-icon-in-the-top-bar). New interface only. |
| Updates | On, Off | On | Checks once a day for a new version. See [Updates](#updates). |

The new interface shows the first three, the icon, your account and [sync](#sync). A time zone or pixel size you chose before stays saved: it still uses the time zone, and always draws with pixel size 3.

## Updates

While **Updates** is on, Parasang asks GitHub once a day whether a new version exists. If one does, it shows a sign. Click it, and the new version is installed and opens by itself.

- **Your version is safe until the new one works.** The new one is downloaded beside it, its checksum must match the release, and it is tried on a copy of your data. If anything goes wrong, nothing was changed.
- **If the new one does not start later,** the one before comes back by itself. That is possible until the new one has run for a minute; then the one before is removed.
- **Your data is copied first,** to `backup/before-VERSION/` in `~/.local/share/day-widget`. To go back to it, close Parasang and copy the files one folder up.
- **Sometimes a new version needs a system package.** Then it tells you to run the install command once.

Turn **Updates** off and it never asks. You can still update by running the install command again.

Running it from a copy of the source code (a `git clone`)? Update with `git pull`.

## Privacy and your data

- **No account needed, no tracking.** Your tasks never leave your computer, unless you turn on [sync](#sync).
- **If you sign in for groups,** Day sends your nickname, and for each of the last seven days your minutes. Never your tasks, their names or how many you finished. Your group sees the same.
- **If you turn on sync,** Day sends your tasks, time entries and estimates with their names. They are stored so that whoever runs the server can read them, and only your own account gets them back. **erase the synced copy** deletes them at once; the server's nightly backups forget them within 14 days. Signing in alone never turns sync on.
- **Without an account, the only network traffic** is the daily update check with GitHub while **Updates** is on, and the download when you click update: the new version from GitHub, and sometimes PySide6, the library it is drawn with, from PyPI. Nothing about you is sent: no id, no tasks, no usage data.
- **Your time** is in `time.json` in the same folder, and what sync remembers in `sync.json`.
- **Only you can read these files.** Other users of the computer can't.
- **Your tasks are one file:** `~/.local/share/day-widget/data.json` on Linux. Back it up, sync it, read it. It's plain JSON.
- **Day never overwrites a file it can't read.** If `data.json` is ever damaged, Day keeps a copy next to it (`data.json.broken-…`) and starts fresh.

## Uninstall

```bash
curl -fsSL https://raw.githubusercontent.com/Ahmed-Idani/day-widget/main/install.sh | bash -s -- --uninstall
```

It asks whether your history should go too. If you say no, it stays in `~/.local/share/day-widget`, and is there again when you install Parasang later. `--purge` instead of `--uninstall` deletes everything without asking.

## Troubleshooting

**I can't see it.** It is behind your windows on purpose. Press <kbd>Super</kbd>+<kbd>D</kbd>, or open **Day** from your apps to bring it forward.

**There is no icon in the top bar.** GNOME shows such icons only with an extension. Ubuntu has it on by default: look for *Ubuntu AppIndicators* in the **Extensions** app. On other systems with GNOME, install *AppIndicator and KStatusNotifierItem Support*. Day's icon appears as soon as it is on.

**It covers my desktop icons.** Drag it somewhere empty. It opens there from now on.

**It opens off-screen after I unplugged a monitor.** Day checks for this and moves back to the top of your main screen. If it doesn't, quit it, then start it again from your apps.

**Why XWayland?** GNOME on Wayland doesn't let an app choose where its window goes. Day runs through XWayland (part of Ubuntu) so it can remember its place and stay behind your windows.

**The update failed.** The last line says why. Nothing changed: the version you had goes on. Try again later, or run the install command again.

**"The new Parasang did not start, so the old one is back."** Please [tell us](https://github.com/Ahmed-Idani/day-widget/issues/new/choose), with the file `~/.local/share/day-widget/app.failed/errors.txt`.

**Something else?** [Open an issue](https://github.com/Ahmed-Idani/day-widget/issues/new/choose) with what happened, what you expected, and your system (`lsb_release -ds`, `echo $XDG_SESSION_TYPE`).
