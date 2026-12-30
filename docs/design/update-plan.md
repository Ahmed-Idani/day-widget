# From Day to Parasang, and from then on

How people get the new version without losing anything. **Built** in `install.sh`, `day/install.py`, `start.sh` and `updates.py`; how it works inside is in [architecture.md](../architecture.md) ("An update never leaves the person without a program"). This page says what was decided, what people see, and what was tried.

## Decided

- **One release, Parasang 1.0.0, for everybody.** The old GTK interface is gone, and 0.4 gets no more fixes. The version before stays on the computer only until the new one has run for a minute.
- **By the install command, once.** No version up to 0.4.1 ever asks for a new one, so people hear of it from the README, the site and the release page. From 1.0.0 on the app asks once a day and updates with one click, with the same steps.
- **The name changes for people, not inside.** Folder, desktop ids, `DAY_*` variables stay, so nobody gets a second menu entry or a second login entry.
- **PySide6 without pip and venv.** The pinned wheels are downloaded, checked and unpacked. So no `python3-venv` is needed, and a system upgrade to another Python breaks nothing.
- **`install.sh` on `main` is live for everybody** the moment it is merged. While 0.4.1 is still the latest release it hands over to the installer inside 0.4.1, so it can be merged before the tag.

## What people see

| If… | they have | and see |
|---|---|---|
| there is no internet, or it breaks off | the old version, open | "Could not download PySide6. Nothing was changed. Check your connection and try again." |
| the disk is (or gets) full | the old version, open | "Parasang needs 450 MB of free space, there are 300. Nothing was changed." |
| the download is not the genuine one | the old version, open | "The download is damaged (wrong checksum). Nothing was changed. Try again." |
| a system library is missing | the old version, open | the password question; without it, nothing was changed |
| the new version can't draw their data or open a window | the old version, open | the reason, and "Nothing was changed." |
| the update is killed half way | the old or the new version, never half of one | nothing; running it again finishes it |
| the new version crashes, or never lasts a minute in three starts | the old version again | "The new Parasang did not start, so the old one is back. Nothing is lost." |
| all is well | Parasang | "Day is called Parasang now. Your history is still here." |

**At login** the same entry opens the new version. If it was switched off or removed, it stays so.

**Going back after the new version wrote something** loses no history. Day reads the files the new version wrote: every task, and from 0.4 on every minute (0.2.0 and 0.3.0 don't know the minutes and leave their file alone). Day forgets the daily goal and the length of a running countdown when it saves. A version that did not start is not offered again; the next one is.

**The data** is copied to `backup/before-1.0.0/` before the change, without the key of the account. Other files in the folder are never touched.
