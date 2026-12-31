# Parasang: user guide

Parasang is a focus timer that lives on your desktop, in pixel art. This guide covers everything you can do with it. Building or changing it? See [architecture.md](architecture.md) and [AGENTS.md](../AGENTS.md) instead.

- [Install](#install)
- [If you had Day](#if-you-had-day)
- [Your first session](#your-first-session)
- [The timer](#the-timer)
- [My time](#my-time)
- [The icon in the top bar](#the-icon-in-the-top-bar)
- [Groups](#groups)
- [Sync](#sync)
- [Settings](#settings)
- [Your old tasks](#your-old-tasks)
- [Updates](#updates)
- [Privacy and your data](#privacy-and-your-data)
- [Uninstall](#uninstall)
- [Troubleshooting](#troubleshooting)

## Install

**Linux** (Ubuntu 22.04 or newer, Debian 12 or newer, Fedora; GNOME and other desktops). Open a terminal and run:

```bash
curl -fsSL https://raw.githubusercontent.com/Ahmed-Idani/parasang/main/install.sh | bash
```

It installs the latest release into your home folder, adds **Parasang** to your apps and to startup, and opens it. It downloads about 90 MB, and needs 450 MB of free space while it works and 250 MB after. If a system library is missing it asks for your password once, to install it. Prefer clicking? Use the [install page](https://parasang.ahmedbuilds.dev/).

**Windows** 10 or 11 (64-bit). Open **PowerShell** from the Start menu and run:

```powershell
irm https://raw.githubusercontent.com/Ahmed-Idani/parasang/main/install.ps1 | iex
```

It needs no administrator. It gets Python from python.org into a folder of its own, so a Python you already have is left alone, and adds **Parasang** to the Start menu and to startup.

**macOS** is looking for somebody with a Mac ([#3](https://github.com/Ahmed-Idani/parasang/issues/3)).

## If you had Day

Parasang is the next version of Day. Run the install command above once.

- **Your history comes along**, with your settings and your account. Day's own files stay untouched in `~/.local/share/day-widget`. Delete that folder when you like.
- **Day itself is removed**, from your apps and from the login.
- **The old system packages** (GTK for Python) stay, because other programs may use them.

## Your first session

1. Show your desktop (<kbd>Super</kbd>+<kbd>D</kbd>, on Windows <kbd>Windows</kbd>+<kbd>D</kbd>). Parasang sits there, behind your apps.
2. Click the line at the top, type what you'll do, and press <kbd>Enter</kbd>. The time runs. Or just click **START** and give it a name later, or never.
3. Click **■** when you are done. It says what was saved, and you find it under **MY TIME**.
4. Drag the window by any empty spot to where you want it. It remembers.

## The timer

| To… | Do this |
|---|---|
| Start something you did before | Click its name under **START**. |
| Name it, or change the name | Click the name with the pencil at the top. It works at any time. |
| Let it end after 25, 50 or 90 minutes | Click the hourglass next to **START**. |
| Choose another number | The hourglass, then **..**, and type it. |
| Count up again | The hourglass, then the arrow up. |
| Pause, go on, stop | The two buttons under the time. |
| Skip the break | Click **▶** during the break. |

- **It counts up** until you stop it. If you chose an end, a break starts by itself after it: 5 minutes after 25, 10 after 50, 20 after 90.
- **Were you away?** After ten minutes without mouse or keyboard Parasang asks: keep this time, or remove it? You don't have to answer; then it is kept. It only knows how many seconds nothing was touched, never what you type. You can switch the question off.
- **The computer slept or was off** in the middle of a session: it waits, and asks the same.
- **A pause survives a restart** of Parasang or of the computer.
- **With the keyboard:** <kbd>Space</kbd> or <kbd>Enter</kbd> starts and pauses, <kbd>Tab</kbd> goes to every button, <kbd>Esc</kbd> goes back.

**The small window.** The little sign at the top right makes the window a low strip with the name, the time and one button. A double click on it brings the big one back.

## My time

Seven towers are your last seven days, and the line across them is your daily goal. A tower that reached it has a flag. Below is one list of everything you did, the newest first.

- **Scroll** with the wheel, or pull the slider at the right.
- **Click a tower** and the list goes to that day. The big number at the top is the time of the day you are looking at.
- **Correct something:** click it (there is a pencil beside it), and change the name or the times, like `9:00-10:30`. **DELETE** throws it away.
- **Did you forget to start?** Start and stop once, then correct the times of that entry.
- Two times at once count once in the total.

**The daily goal** is two hours at first. When you reach it, there is something to see. After seven goals, not in a row, something rare may pass by in the evening.

## The icon in the top bar

A small camel beside the icons of your other apps, in the top bar on Linux and in the corner of the taskbar on Windows. It walks with the sun on its back while your timer runs, and carries **▮▮** while it is paused.

- **Click it** for the menu: start, pause, go on or stop, start one of the last three things again, open the settings, quit.
- **Show Parasang** brings it in front of your windows until you click elsewhere. **Hide Parasang** takes it off the desktop; the timer goes on.
- **On Windows** a left click shows or hides it, and a right click opens the menu. On Ubuntu a double click does the same as that left click.
- **Remove this icon** takes it away for good. To get it back, switch on **Icon in the bar** in the settings.
- **Hidden, and no icon?** Open Parasang from your apps and it is back. It also comes back by itself if the bar with the icon goes away.

## Groups

Study or work next to each other: a private group sees how long everybody focused this week. You need an account for this and for [sync](#sync), and for nothing else.

- **Sign in with Google** on the **GROUPS** page. Your browser opens. Parasang learns neither your email nor your name; you start as "Nomad 1234" and can change that in the settings, under **Account**.
- **NEW** makes a group. While you're alone in it, it shows its code: press **COPY** and send it to your friends.
- **JOIN** if you got a code. Type or paste it; the code you just copied is already filled in.
- **The three dots** at the top right have the rest: the code, the goal, another group, and leaving. You can be in 3 groups, with up to 20 people each.
- **The goal** is for everybody together, in hours a week. Who started the group sets it.
- **The week** starts on Monday. Time from before you joined stays private. Nobody sees what you worked on.
- **Sign out** and **delete the account** in the settings, under **Account**. Deleting removes everything at once; the server's backups forget it within 14 days.

## Sync

The same time on all your computers. It is **off until you turn it on**, because it sends more than groups do: your tracked time, and the tasks of older versions, with their names, go to our server, and whoever runs it can read them. Your groups can't.

- **Turn it on** on each computer: settings, **Account**, sign in with the same account, **Sync**, read what is sent, **YES**.
- **When:** a few seconds after a change, at the start, and every five minutes. Offline, everything works as always and catches up later, even after weeks.
- **Changed on both computers?** If both changed the same thing, the later change wins.
- **What stays on its computer:** settings, the window's place and a running timer. Time travels once you pause it.
- **Off** stops it on this computer. The server keeps its copy, and turning it on again goes on from there.
- **Erase the synced copy**, which appears once sync is off, deletes the server's copy. Your computers keep everything, and your other computers stop syncing too.
- **Your clock may be hours off.** If it is off by more than a day, sync waits until you set it right.

## Settings

The last sign at the bottom. A click takes the next choice, a right click the one before, and you see it at once.

| Setting | Choices | Default | What it does |
|---|---|---|---|
| Theme | Desert, Sea, Forest, Wonders, Night rain, Robot | Desert | The picture. The sky follows your clock. |
| Size | S, M, L | M | How big the window is. |
| Animations | on, off | on | Off stops all movement. |
| Sounds | on, off | off | A quiet sound at the end of a session, of a break, and at your goal. |
| Daily goal | 30 min to 8 h | 2 h | For the flags and the day's picture. |
| Ask when away | on, off | on | The question after ten minutes without mouse and keyboard. |
| Icon in the bar | on, off | on | The [icon with the menu](#the-icon-in-the-top-bar). |
| Start at login | on, off | on | Only in an installed copy. |
| Updates | on, off | on | Looks every 30 minutes for a new version. See [Updates](#updates). |
| Account | | | For [groups](#groups) and [sync](#sync). |
| Export my time | | | A CSV file for a spreadsheet: every time, with its name. |

## Your old tasks

Up to 0.4.1 this app was a list of tasks. Parasang has none, but **your tasks are still saved** in the same file, and nothing changes them. At the first start it tells you so, and **EXPORT** writes them to a CSV file. Later the settings have **Export old tasks**.

## Updates

While **Updates** is on, Parasang asks GitHub every 30 minutes whether a new version exists. If one does, a small green arrow appears at the top left. Click it, and the new version is installed and opens by itself.

- **Your version is safe until the new one works.** The new one is downloaded beside it, its checksum must match the release, and it is tried on a copy of your data. If anything goes wrong, nothing was changed.
- **If the new one does not start later,** the one before comes back by itself. That is possible until the new one has run for a minute; then the one before is removed.
- **Your data is copied first,** to `backup/before-VERSION/` in the [folder with your data](#privacy-and-your-data). To go back to it, close Parasang and copy the files one folder up.
- **Sometimes a new version needs a system package.** Then it tells you to run the install command once.

Turn **Updates** off and it never asks. You can still update by running the install command again.

Running it from a copy of the source code (a `git clone`)? Update with `git pull`.

## Privacy and your data

- **No account needed, no tracking.** Your time never leaves your computer, unless you turn on [sync](#sync).
- **If you sign in for groups,** Parasang sends your nickname, and for each of the last seven days your minutes. Never what you worked on. Your group sees the same.
- **If you turn on sync,** Parasang sends your time entries, and the tasks and estimates of older versions, with their names. They are stored so that whoever runs the server can read them, and only your own account gets them back. **erase the synced copy** deletes them at once; the server's backups forget them within 14 days. Signing in alone never turns sync on.
- **Who runs the server** has a private page that shows nicknames, groups, when somebody was last here, minutes and finished tasks per day, and, only for people who use sync, their tasks and time entries when it opens them. Every such look is written down. It's there to keep the server working, to help, and to stop abuse.
- **Without an account, the only network traffic** is the update check with GitHub every 30 minutes while **Updates** is on, and the download when you click update: the new version from GitHub, and sometimes PySide6, the library it is drawn with, from PyPI. Nothing about you is sent: no id, no names, no usage data.
- **Only you can read these files.** Other users of the computer can't.
- **Your data is two files** in `~/.local/share/parasang` on Linux and `%APPDATA%\parasang` on Windows: `time.json` has your time, `data.json` your settings and old tasks. It's plain JSON. What sync remembers is in `sync.json`.
- **A file that can't be read is never overwritten.** If `data.json` is ever damaged, a copy is kept next to it (`data.json.broken-…`), and Parasang starts fresh.

## Uninstall

**Windows:** Settings, **Apps**, **Installed apps**, **Parasang**, **Uninstall**. It asks whether your history should go too.

**Linux:**

```bash
curl -fsSL https://raw.githubusercontent.com/Ahmed-Idani/parasang/main/install.sh | bash -s -- --uninstall
```

It asks whether your history should go too. If you say no, it stays in `~/.local/share/parasang`, and is there again when you install Parasang later. `--purge` instead of `--uninstall` deletes everything without asking.

## Troubleshooting

**I can't see it.** It is behind your windows on purpose. Press <kbd>Super</kbd>+<kbd>D</kbd> (<kbd>Windows</kbd>+<kbd>D</kbd>), or open **Parasang** from your apps to bring it forward.

**There is no icon.** On Windows it is behind the small arrow in the taskbar; drag it out to keep it in sight. GNOME shows such icons only with an extension. Ubuntu has it on by default: look for *Ubuntu AppIndicators* in the **Extensions** app. On other systems with GNOME, install *AppIndicator and KStatusNotifierItem Support*. The icon appears as soon as it is on.

**It covers my desktop icons.** Drag it somewhere empty. It opens there from now on.

**It opens off-screen after I unplugged a monitor.** Parasang checks for this and moves back to the top of your main screen. If it doesn't, quit it, then start it again from your apps.

**Why XWayland?** GNOME on Wayland doesn't let an app choose where its window goes. Parasang runs through XWayland (part of Ubuntu) so it can remember its place and stay behind your windows.

**The update failed.** The last line says why. Nothing changed: the version you had goes on. Try again later, or run the install command again.

**"The new Parasang did not start, so the old one is back."** Please [tell us](https://github.com/Ahmed-Idani/parasang/issues/new/choose), with the file `~/.local/share/parasang/app.failed/errors.txt`, on Windows `%LOCALAPPDATA%\parasang\app.failed\errors.txt`.

**Something else?** [Open an issue](https://github.com/Ahmed-Idani/parasang/issues/new/choose) with what happened, what you expected, and your system (on Linux `lsb_release -ds` and `echo $XDG_SESSION_TYPE`, on Windows `winver`).
