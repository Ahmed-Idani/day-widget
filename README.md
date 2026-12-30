# Day

A small pixel-art widget for your Linux desktop: **today's tasks, a timer, and your week at a glance.**

<p align="center">
  <img src="docs/demo.gif" width="378" alt="Day in action: a task is added, a timer starts on another one, the time page shows seven bars for the week, and a sandworm breaches the dunes each time a task is ticked off">
  <br><sub>The new interface. <a href="#new-in-preview">Get it with <code>--new</code></a>; without it you get the one before.</sub>
</p>

- **Today's tasks**, most important first. What you don't finish moves to tomorrow (*↪ 3rd day*).
- **A ring and a streak.** The ring fills as you tick tasks. Finish everything several days in a row to build a streak.
- **Two pixel-art themes.** In **Deep Desert** a sandworm breaches when you finish a task. In **Night Shift** a small robot called Cron cheers.
- **Lives on the desktop**, behind your windows, and starts when you log in.
- **No account needed.** Your tasks are one JSON file on your computer.

## New in preview

New in 0.4.0: a simpler interface with four pages: tasks, time, groups, settings. It's a preview: it works, but expect a few rough edges. Linux only for now, Windows and macOS are in progress.

<p align="center">
  <img src="docs/desert-tasks.png" width="32%" alt="The tasks page: four tasks, and a timer running on the first">
  <img src="docs/desert-time.png" width="32%" alt="The time page: a running timer, a bar for each of the last seven days, and what was done today">
  <img src="docs/nightshift-groups.png" width="32%" alt="Two groups in Night Shift: a bar for everybody, and the goal of the first: 60 of 70 hours">
</p>

- **Track your time.** Press ▶ on a task and the clock runs. Forgot to start or stop it? Click the entry and correct the times.
- **See your week.** Seven bars. Click a day to see what you did, or see how long each thing took.
- **Do it together.** A private group for exam week, or a friendly race at work: who worked how long this week, and one goal for everybody. It starts again on Monday.

The names and hours in these pictures are made up.

**Privacy.** Tracking needs no account. Groups do: you sign in with Google, and Day never gets your email or your real name. Your group sees your nickname and your minutes. Never your tasks. Sync between your own computers is off until you turn it on, because it does send the names of your tasks to Day's server. I run that server, and I can see who is active and, if you sync, your tasks: [what exactly, and why](https://day-api.ahmedbuilds.dev/privacy).

Try it:

```bash
curl -fsSL https://raw.githubusercontent.com/Ahmed-Idani/day-widget/main/install.sh | bash -s -- --new
```

It downloads about 85 MB and adds a second app, **Day (new)**. You can also start it with `day-widget --new`. The normal Day stays. Both show the same tasks, and opening one closes the other. How it all works is in the [guide](docs/guide.md#tracking-your-time).

## Install (one command)

Or use the install page: **https://parasang.ahmedbuilds.dev/**

```bash
curl -fsSL https://raw.githubusercontent.com/Ahmed-Idani/day-widget/main/install.sh | bash
```

It installs the few system packages it needs (Python GTK 3 bindings, asks for your password once), copies Day to `~/.local/share/day-widget`, adds it to your apps and to startup, and launches it. Nothing is installed system-wide besides those packages.

It installs the latest release. To pick one, put `DAY_WIDGET_VERSION=v0.4.1` before `bash`; for the newest code, `DAY_WIDGET_BRANCH=main`. See [CHANGELOG.md](CHANGELOG.md) for what changed.

Works on **Ubuntu 22.04 / 24.04** and other GNOME desktops (Debian, Fedora, Arch: the installer uses `apt`, `dnf` or `pacman`). Tested on a fresh Ubuntu 24.04.

## Use it

| To… | Do this |
|---|---|
| See it | Minimise your windows (<kbd>Super</kbd>+<kbd>D</kbd>). It sits on the desktop, behind your apps. |
| Move it | Drag it by any empty spot. It remembers. |
| Add a task | Type it, press <kbd>Enter</kbd>. |
| Finish a task | Click its box. |
| Reorder | Drag a task onto another one. |
| Delete | Hover, click **×**. |

Everything else, for both interfaces, is in the [user guide](docs/guide.md): time, groups, sync, settings, privacy, troubleshooting.

## Themes

### Deep Desert, a Dune-inspired theme

<p align="center">
  <img src="docs/desert-worm.png" width="40%" alt="A sandworm breaching when a task is done">
  <img src="docs/desert-done.png" width="40%" alt="Spice burst when the day is complete">
</p>

We chose a Dune-inspired look on purpose: a to-do list is a desert crossing, one task at a time. Finish a task and a worm breaches the dunes. Finish the whole day and a giant one crosses the sky in a burst of spice.

All the art is original and drawn in code. Day is a fan-made project, not affiliated with or endorsed by the Dune franchise or its owners.

### Night Shift

<p align="center">
  <img src="docs/nightshift.gif" width="380" alt="Night Shift: a small robot with a monitor for a head cheers when a task is ticked off, and a lamp on its server rack turns green">
</p>

Meet Cron. He works the night shift. His server rack has one lamp per task: amber while it is open, green once it is done (with more than eight tasks, the lamps show the share that is done). Finish a task and he cheers. Finish the whole day and he gets confetti, then goes to sleep. Pick **Robot** in the settings.

## Uninstall

```bash
curl -fsSL https://raw.githubusercontent.com/Ahmed-Idani/day-widget/main/install.sh | bash -s -- --uninstall
```

Your tasks stay in `~/.local/share/day-widget/data.json`. Use `--purge` instead to delete them too.

## FAQ

**I can't see it.** It is behind your windows on purpose. Press <kbd>Super</kbd>+<kbd>D</kbd>, or launch **Day** from the app grid to bring it back.

**It covers my desktop icons.** Drag it somewhere empty; it will open there from now on.

**Why does it use XWayland?** GNOME on Wayland doesn't let an app choose where its window goes. Day runs through XWayland (included in Ubuntu) so it can remember its position and stay behind your other windows.

**Where is my data?** `~/.local/share/day-widget/data.json`. Back it up, sync it, edit it. If the file is ever unreadable, Day keeps a copy (`data.json.broken-…`) instead of overwriting it.

## Contributing

Ideas, bug reports and pull requests are welcome: see [CONTRIBUTING.md](CONTRIBUTING.md). Good first issues: new themes (a theme is ~20 lines in `themes.py`), keyboard shortcuts, recurring tasks, translations.

## License

[MIT](LICENSE)
