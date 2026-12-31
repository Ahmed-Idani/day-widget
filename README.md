<div align="center">

<img src="assets/logo/icon.svg" width="88" alt="">

# Parasang

**A focus timer in pixel art. Press start, and a caravan sets out.**

[![Tests](https://github.com/Ahmed-Idani/parasang/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/Ahmed-Idani/parasang/actions/workflows/ci.yml)
[![Coverage](https://ahmed-idani.github.io/parasang/coverage/badge.svg)](https://ahmed-idani.github.io/parasang/coverage/)
[![Release](https://img.shields.io/github/v/release/Ahmed-Idani/parasang?label=release&color=c96a2b)](https://github.com/Ahmed-Idani/parasang/releases/latest)
[![Linux and Windows](https://img.shields.io/badge/runs%20on-Linux%20%7C%20Windows-c96a2b)](#install)
[![License: PolyForm Noncommercial](https://img.shields.io/badge/license-PolyForm%20Noncommercial-c96a2b)](#license)

<img src="docs/parasang.webp" width="760" alt="START is pressed, the time runs, and camels walk through the desert. Then the same minute at sea, in a forest, in a painted book, in the rain and in a server room. At the end a week as seven towers, and a group with a common goal.">

[Website](https://parasang.ahmedbuilds.dev/) · [Guide](docs/guide.md) · [Roadmap](ROADMAP.md) · [Changelog](CHANGELOG.md) · [Contribute](CONTRIBUTING.md)

</div>

## Install

**Linux** (Ubuntu 22.04, Debian 12, or newer)

```bash
curl -fsSL https://raw.githubusercontent.com/Ahmed-Idani/parasang/main/install.sh | bash
```

**Windows** 10 and 11, in PowerShell. No administrator needed.

```powershell
irm https://raw.githubusercontent.com/Ahmed-Idani/parasang/main/install.ps1 | iex
```

It updates itself, and [goes away cleanly](docs/guide.md#uninstall). macOS and Android are on the [roadmap](ROADMAP.md).

## What it does

- **One button.** Press START and the time counts up. Prefer an end? Choose 25, 50 or 90 minutes, and a break follows.
- **See what you did.** Every day and every session in one list, and your week as seven towers.
- **Six worlds.** Desert, Sea, Forest, Book of Wonders, Night Rain, Night Shift. All drawn by code, and the sky follows your clock.
- **Honest time.** You left for a while? It asks whether to keep those minutes.
- **A daily goal**, and a CSV for your spreadsheet.
- **Groups**, if you like: a common goal, and nobody sees what you worked on.

## Private by default

No ads, no tracking, no account needed. Your data is a [readable file on your computer](docs/guide.md#privacy-and-your-data). It goes online to look for updates every 30 minutes, and for groups or sync if you turn them on. I run the server for those two, and I can see who is active and, if you sync, what you worked on: [what exactly, and why](https://day-api.ahmedbuilds.dev/privacy).

## Work on it

```bash
git clone https://github.com/Ahmed-Idani/parasang.git && cd parasang
python3 dev.py setup && python3 dev.py run
```

| | |
|---|---|
| [CONTRIBUTING.md](CONTRIBUTING.md) | First steps, drawing a theme, pull requests |
| [docs/architecture.md](docs/architecture.md) | How it is built, on one page |
| [AGENTS.md](AGENTS.md) | For AI coding agents |
| [SECURITY.md](SECURITY.md) | Found a hole? Tell us in private |

## License

Source available under [PolyForm Noncommercial 1.0.0](LICENSE). Everybody may use Parasang for free, also at work. You may read, change and share the code, but not make money with it. Versions up to 0.4.1 are [MIT](LICENSE-MIT).
