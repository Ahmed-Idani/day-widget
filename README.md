# Day

A small widget for your Linux desktop that shows **what you have to do today**, most important first.

**New, in preview:** [track your time, see where the week went, and race your friends](#new-in-preview) in a private group.

<p align="center">
  <img src="docs/demo.gif" width="380" alt="Deep Desert in action: a task is added, and a sandworm breaches the dunes each time one is ticked off; finishing the day sends a giant worm across the sky">
</p>

<p align="center">
  <img src="docs/desert.png" width="40%" alt="Deep Desert theme (default)">
  <img src="docs/nightshift.png" width="40%" alt="Night Shift theme">
</p>

- **Today's tasks, stacked by priority.** `!!!` high, `!!` medium, `!` low.
- **Nothing gets lost, nothing rots.** Whatever you don't finish moves to tomorrow and shows how long it's been rolling (*↪ 3rd day*). After 3 days it turns orange with a one-click **let go**: do it or drop it (it stays in History).
- **Progress ring + streak.** The ring fills as you tick tasks; finish every task several days in a row to build a streak.
- **History.** Every past day, with what you did and what moved on.
- **A Dune-inspired desert.** The default theme, **Deep Desert**, is pixel art straight out of the dune sea: two moons, drifting sand, and a sandworm that breaches every time you finish a task.
- **A robot on the night shift.** In **Night Shift**, the second pixel-art theme, a small robot called Cron minds the server room and cheers when you finish a task.
- **Lives on the desktop.** It stays behind your windows, remembers where you put it and starts when you log in.
- **Works without an account.** Your tasks are one JSON file on your computer.

## New in preview

I'm rebuilding Day with a new interface, and it can do more. It's a preview: it works, but expect a few rough edges. Linux only for now, Windows and macOS are in progress.

<p align="center">
  <img src="docs/desert-track.png" width="32%" alt="The track page: a running timer, and what was worked on today and yesterday">
  <img src="docs/desert-groups.png" width="32%" alt="A study group in Deep Desert: 42 of 45 hours together, and a ranking of four people">
  <img src="docs/nightshift-groups.png" width="32%" alt="A group at work in Night Shift: 60 of 70 hours together, and a ranking of four people">
</p>

- **Track your time.** Press ▶ on a task and the clock runs. Forgot to start it? Type `biology 9:00-10:30`.
- **See your week.** Hours a day, on what, at what time, and how far off your guesses are.
- **Do it together.** A private group for exam week, or a friendly race at work: who did how much this week, and one goal for everybody. It starts again on Monday.

<p align="center">
  <img src="docs/desert-stats.png" width="80%" alt="The statistics window: hours a day, hours per category and short findings">
</p>

The names and hours in these pictures are made up.

**Privacy.** Tracking and statistics need no account. Groups do: you sign in with Google, and Day never gets your email or your real name. Your group sees your nickname, your minutes and how many tasks you finished. Never what they are. Sync between your own computers is off until you turn it on, because it does send the names of your tasks to Day's server.

Try it:

```bash
curl -fsSL https://raw.githubusercontent.com/Ahmed-Idani/day-widget/main/install.sh | bash -s -- --new
```

It downloads about 85 MB and adds a second app, **Day (new)**. You can also start it with `day-widget --new`. The normal Day stays. Both show the same tasks, and opening one closes the other. How it all works is in the [guide](docs/guide.md#tracking-your-time).

## Install (one command)

Or use the install page: **https://ahmed-idani.github.io/day-widget/**

```bash
curl -fsSL https://raw.githubusercontent.com/Ahmed-Idani/day-widget/main/install.sh | bash
```

It installs the few system packages it needs (Python GTK 3 bindings, asks for your password once), copies Day to `~/.local/share/day-widget`, adds it to your apps and to startup, and launches it. Nothing is installed system-wide besides those packages.

It installs the latest release. To pick one, put `DAY_WIDGET_VERSION=v0.3.0` before `bash`; for the newest code, `DAY_WIDGET_BRANCH=main`. See [CHANGELOG.md](CHANGELOG.md) for what changed.

Works on **Ubuntu 22.04 / 24.04** and other GNOME desktops (Debian, Fedora, Arch: the installer uses `apt`, `dnf` or `pacman`). Tested on a fresh Ubuntu 24.04.

### Try the new interface

Day is getting a new interface (Qt) with time tracking, statistics and groups. You can try it next to the one you have:

```bash
curl -fsSL https://raw.githubusercontent.com/Ahmed-Idani/day-widget/main/install.sh | bash -s -- --new
```

It adds a second app, **Day (new)**, with the same tasks. **Day** stays the default. Opening one closes the other. Details in the [guide](docs/guide.md#trying-the-new-interface).

## Use it

The full [user guide](docs/guide.md) covers everything, including updates, privacy and troubleshooting.


| To… | Do this |
|---|---|
| See it | Minimise your windows (<kbd>Super</kbd>+<kbd>D</kbd>). It sits on the desktop, behind your apps. |
| Move it | Drag it by any empty spot. It remembers the position. |
| Add a task | Type in **New task**, press <kbd>Enter</kbd>. Start or end with `!!!`, `!!` or `!` to set the priority (`!!! call the bank`). The `!!` next to the field sets the default. |
| Finish a task | Click its box. |
| Change priority | Click the `!` marks on a task. |
| Reorder | Drag a task onto another one (it takes that task's priority). |
| Rename | Double-click it. <kbd>Esc</kbd> cancels. |
| Delete | Hover, click **×**. Tasks rolling over for 3+ days also offer **let go**. |
| Look back | **History**. Click a day to open it. |
| Change the look | **Settings**. |

### Settings

<p align="center">
  <img src="docs/desert-settings.png" width="40%" alt="Settings in Deep Desert">
  <img src="docs/nightshift-settings.png" width="40%" alt="Settings in Night Shift">
</p>

| Setting | Choices | Default |
|---|---|---|
| Theme | Desert · Robot | Desert |
| Size | S · M · L | M |
| Animations | On · Off (also stops the pixel-art scenes, for a quieter desktop) | On |
| Pixels | 2 · 3 · 4 (how chunky the pixel art is) | 3 |
| Time zone | System, or one of the common zones. It decides when "today" starts. | System |

### Deep Desert, a Dune-inspired theme

<p align="center">
  <img src="docs/desert-worm.png" width="40%" alt="A sandworm breaching when a task is done">
  <img src="docs/desert-done.png" width="40%" alt="Spice burst when the day is complete">
</p>

We chose a Dune-inspired look on purpose: a to-do list is a desert crossing, one task at a time. Finish a task and a worm breaches the dunes. Finish the whole day and a giant one crosses the sky in a burst of spice.

All the art is original and drawn in code. Day is a fan-made project, not affiliated with or endorsed by the Dune franchise or its owners.

### Night Shift

<p align="center">
  <img src="docs/nightshift.gif" width="380" alt="Night Shift: a small robot with a monitor for a head cheers as tasks are ticked off and the lamps on its server rack turn green; after the last one it sits down and sleeps">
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
