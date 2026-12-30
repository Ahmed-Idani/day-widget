# From the old Day to the new one

How people with the old GTK interface get the new Day without losing anything. Nothing here is built yet, and GTK stays until this plan is agreed. **(T)** means tried on this PC, **(R)** means only read in the code.

## What happens today

**No released Day updates itself (T, R).** `updates.py` can check, download, install and go back, and all of that works, but no page calls it. `docs/guide.md` and `SECURITY.md` say Day checks once a day. That is not true yet. So everybody updates by running the install command again, and nobody with an old version ever hears about a new one.

This has a good side: the install command always takes `install.sh` from `main`. So the newest installer does every update, from any old version, and we can make it careful.

| Version | Release | Starts with | Files in `app/` | Own libraries | Data | Updated by |
|---|---|---|---|---|---|---|
| 0.2.0 | no, only `main` | system Python + GTK 3 | 5 fixed `.py` files | none | `data.json` | install command |
| 0.3.0 | yes | system Python + GTK 3 | from `MANIFEST.txt` | none | `data.json` | install command |
| 0.4.0, 0.4.1 | yes | system Python + GTK 3 | from `MANIFEST.txt` | none | `data.json` | install command |
| the same with **Day (new)** | yes | `venv/` + Qt | the same | `venv/`, 265 MB | also `time.json`, `sync.json`, `account.json` | install command |

**If GTK vanished now,** I made a 0.5.0 without GTK and installed it over 0.4.1 with today's `install.sh`, in a temporary home, from a local server instead of GitHub:

- Without Day (new), Day no longer starts. It prints one line in a terminal nobody sees. At login there is just no widget. **(T)**
- With Day (new), it works, also at login. **(T)**
- If the installer is killed or the disk gets full while it copies, the old Day is already deleted and the new one is half there. Nothing starts. This can happen today, with any update. **(T)**
- If `updates.py` is killed between its two renames, there is no `app/`, only `app.previous/`. **(T)**
- After an Ubuntu upgrade with a new Python, `venv/` stops working. Today the GTK Day still opens. Without GTK, nothing would. **(R)**

## The route

**One release, 0.5.0, and a new `install.sh` that gets everything ready beside the old Day and changes over at the very end.** Until that moment the old Day keeps running, and any problem means: nothing changed.

1. **Look first.** Python 3.10 or newer, glibc 2.34 or newer (Ubuntu 22.04, Debian 12), 700 MB free (PySide6 takes 265 MB, its download 85, and there is one copy of everything while it changes). If not: say why and stop.
2. **Download beside.** Day into `app.new/`, PySide6 into its own folder, both with checksums. Day then runs with the system's Python and that folder in its path **(T)**, not with a venv's Python. The PySide6 files fit Python 3.10 to 3.15 **(R)**, so an Ubuntu upgrade breaks nothing and needs no internet.
3. **Try it.** Start the new Day once on a *copy* of the data, on the person's real screen, without showing a window. It must read the data and draw a page. This finds a missing system library or a missing XWayland.
4. **Save the data.** Copy all `.json` files to `backup/before-0.5.0/`. A second run never replaces that copy.
5. **Change over.** Close the old Day, rename `app` to `app.previous` and `app.new` to `app`, start the new one.
6. **Go back by itself.** The start script `day-widget` knows the update is fresh. If the new Day ends with an error, or did not run for a minute in three starts, the script puts `app.previous` back and starts it. If `app/` is missing, it does the same.

I built steps 3 to 6 small, with pretend Days, and killed them after each of 12 small steps: at the next two logins a Day started every time, running the update again worked, and the data was the same. A new Day that exits, crashes or hangs went back to the old one. **(T)**

| If… | the person has | and sees |
|---|---|---|
| there is no internet, or it breaks off | the old Day, running | "Could not download. Nothing was changed." |
| the disk is full | the old Day, running | "Day needs 700 MB. Nothing was changed." |
| PySide6 can't be installed | the old Day, for as long as they want | the reason, and which version they keep |
| the update dies half way | the old or the new Day, never half of one | nothing; running it again finishes it |
| the new Day does not start | the old Day again | "The new Day did not start, so the old one is back. Nothing is lost." |
| all is well | the new Day | their history, and once: "Day is a focus timer now. Your old tasks are still saved." |

**At login.** Today the login entry (`~/.config/autostart/io.github.ahmed_idani.DayWidget.desktop`) runs `~/.local/bin/day-widget`, which opens the old Day, also for people who have Day (new). The new Day keeps both names. So the same entry opens the new Day after the update, and the old one if step 6 went back **(T)**, and nobody has to change anything. Only its description changes, "today's tasks" is wrong now. One thing to repair: today's installer switches the login start on again for people who had switched it off or removed it **(T)**. The new one leaves their choice alone.

**X11 and Wayland.** Both Days are X11 programs and use XWayland on Wayland **(R)**, so where the old one runs the new one can. Qt needs a few more system libraries than GTK (`libxcb-cursor0`). The installer asks for the password for them; without it, step 3 fails and nothing changes.

**The data.** The new Day writes the same files. The code of 0.3.0, 0.4.0 and 0.4.1 read data written by the new one: every task was there, and in 0.4 every minute. 0.3.0 doesn't know the minutes and leaves their file alone. **(T)** They forget the daily goal and the length of a running countdown when they save. Computers with 0.4.1 and 0.5.0 can sync with each other: the entries have the same form. **(R)**

**Day (new)** disappears from the app menu, and `day-widget --new` just opens Day. The GTK packages stay, other programs use them.

**The owner's PC** gets it like everybody's: when 0.5.0 is out, run the install command once. No special steps, no files copied by hand.

**From then on** 0.5.0 really checks once a day and shows an update button, with the same steps 1 to 6. This is the last update by hand. People with an old Day only hear of it from the README, the site and the release page, because their Day never asks.

## The order of work

1. `install.sh` and the start script, still installing 0.4.1. Merging it to `main` makes it live for everybody at once, so it is tested first.
2. The new interface is the default, GTK still in the code.
3. The update check and button. Correct the guide and `SECURITY.md`.
4. Remove GTK, as the last change before the tag. Every updated PC still has the old Day in `app.previous/`.

## How each step is tested

On clean systems in CI: Ubuntu 22.04, 24.04 and the newest, Debian 12, Fedora. Each starts from 0.2.0, 0.3.0, 0.4.1 and 0.4.1 with Day (new), with real-looking data.

| Step | Test |
|---|---|
| 1, 2 | no network; network that stops half way; PyPI blocked; wrong checksum; a disk of fixed size that gets full |
| 3 | without `libxcb-cursor0`; with broken data; on Xvfb, and on a Wayland desktop with and without XWayland |
| 4, 5 | killed after every step, then started and updated again; the data compared byte by byte; what the login entry opens, with the entry on, switched off and removed |
| 6 | a new Day that exits, crashes and hangs; one that breaks a week later must *not* go back |
| all | an Ubuntu upgrade to a newer Python; then a real PC with GNOME on Wayland, and one with X11 |

**Not tested yet:** other systems than Ubuntu 24.04, a real download of PySide6 (I linked libraries that were already here), a disk that is really full (I made the copy command fail instead), a real login on Wayland or X11, and another Python version. The small copy of steps 3 to 6 was thrown away; the real one needs these tests again.

## For the owner to decide

- Is one release fine, or should 0.5.0 keep the old interface as a second app for a while? I recommend one: `app.previous/` already is the way back.
- How long do people who can't have PySide6 get fixes for 0.4? I recommend security fixes for six months.
