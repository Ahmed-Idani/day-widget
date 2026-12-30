# Parasang

**A focus timer in pixel art. Press start, and a caravan sets out.**

<p align="center">
  <img src="docs/caravan.gif" width="720" alt="The time, 24:13, stands in the desert like a building. Two camels and their guides walk past it at dusk, towards a small town.">
</p>

A *parasang* is an old Persian measure of the road: about as far as you walk in an hour. This app takes it literally. Every hour you focus moves the caravan one hour further, on the road that Ibn Battuta took across the Sahara to Mali in 1352. There are twenty places on the way. The last one is eighty hours from here.

If you miss a day, the caravan rests by the fire and waits for you.

## Install

```bash
curl -fsSL https://raw.githubusercontent.com/Ahmed-Idani/day-widget/main/install.sh | bash
```

That was Linux: Ubuntu 22.04, Debian 12, or anything newer. On Windows 10 or 11, open PowerShell:

```powershell
irm https://raw.githubusercontent.com/Ahmed-Idani/day-widget/main/install.ps1 | iex
```

Either way it downloads about 90 MB into a folder of yours and checks every file. Windows needs no administrator. Linux asks for your password only if your system lacks a library.

To remove it: on Windows in Settings, under Apps. On Linux, put `-s -- --uninstall` after `bash`. Your data stays unless you say otherwise.

Android comes next. The [roadmap](ROADMAP.md) says how far it is.

## How it works

Choose 25, 50 or 90 minutes, or count up. A break follows by itself. Give the work a name if you like, also while the clock runs. What you do often is one click away the next time.

Leave for ten minutes and it asks when you are back: *You were away 12 min. Keep it or remove it?* It knows that nobody touched the mouse or the keyboard. It never knows what you typed.

Every day becomes a tower, and seven of them are your week. The longer you focused, the higher it is. All of it can go into a spreadsheet.

You can walk together, too. In a group everybody sees everybody's hours and one shared goal, and never what the others worked on.

## Six themes

<p align="center">
  <img src="docs/themes.png" width="100%" alt="The same minute, 24:13, in six themes: a clay building in the desert, the sails of a ship, giant trees, a golden page, lit windows in the rain, and the window of a server room">
</p>

Desert, Sea and Forest follow Ibn Battuta. Book of Wonders tells the tales people told him. In Night Rain a man has eighty pages to write, and a cat that doesn't trust him yet. In Night Shift, Cron the robot looks after his servers.

Nothing here is a picture file. The code draws every pixel, so [a new theme](CONTRIBUTING.md#draw-a-theme) is a Python file and an idea.

## Your data is yours

It lies on your computer, as JSON you can read: in `~/.local/share/day-widget`, or `%APPDATA%\day-widget` on Windows. There are no ads and no tracking, and you don't need an account.

Parasang goes online for three things, and you can say no to each:

| | What is sent |
|---|---|
| **Updates** | One question a day to GitHub: is there a new version? |
| **Groups** | Your nickname and your minutes. You sign in with Google, but we don't get your name or email. |
| **Sync** | Your time with the names you gave it, to have it on all your computers. Off until you turn it on. |

## Where are my tasks?

Parasang used to be Day, a to-do list with a timer. The timer was the better half, so it is the whole app now. Your tasks are still in your data file, and the settings can export them.

## Work on it

```bash
git clone https://github.com/Ahmed-Idani/day-widget.git && cd day-widget
python3 dev.py setup
python3 dev.py run
```

That starts it on made-up data, next to the one you use. [CONTRIBUTING.md](CONTRIBUTING.md) shows you around, [ROADMAP.md](ROADMAP.md) says where we are going, and [CONTRIBUTORS.txt](CONTRIBUTORS.txt) is waiting for your name.

[MIT license](LICENSE). Stuck, or have an idea? [Open an issue](https://github.com/Ahmed-Idani/day-widget/issues/new/choose).
