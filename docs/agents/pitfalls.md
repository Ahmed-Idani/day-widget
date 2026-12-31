# Pitfalls, learned the hard way

For AI agents. Read this before you touch the window, the icon, sync, time or the installer.

- **Don't show/hide widgets under the pointer on hover.** On X11 it loops enter/leave events and the cursor twitches. Change opacity instead (the × on a task row).
- **Don't keep the window below others with a toolkit flag** (GTK's `keep_below`, Qt's `WindowStaysOnBottomHint`) on Linux. GNOME's desktop-icons window then swallows every click. Lower the window when it loses focus instead. On Windows and macOS the Qt UI does use the flag (see `window_flags()` in `src/parasang/qt/window.py`); on Windows that is being tried on a real machine, on macOS not yet.
- **A second window must be a dialog on X11** (`WA_X11NetWmWindowTypeDialog`). GNOME keeps a Tool window, which the widget is, in front of the program's normal windows, even after `lower()`.
- **Qt counts a `Qt.Tool` window as no window** when deciding to quit: without `WA_QuitOnClose`, closing the widget (Alt+F4) leaves the program running unseen. A test checks it.
- **Under X11 Qt looks for the bar's D-Bus service once,** when a `QSystemTrayIcon` is made. If the desktop is not ready yet, as at login, the icon never comes. `src/parasang/qt/tray.py` waits for the service first.
- **`QApplication.quit()` does not close hidden windows,** so `closeEvent` may never run. What must be saved is in `Window.leave()`, which `aboutToQuit` calls, too.
- **Unsetting `DBUS_SESSION_BUS_ADDRESS` does not keep a test off your real session bus:** the D-Bus library then takes `$XDG_RUNTIME_DIR/bus`. Set both, as `tests/test_qt_tray_bus.py` does.
- **Cairo and Qt round translucent colours differently** (cairo down, Qt to the nearest), so colours drawn both ways may differ by up to 2; coverage and alpha may not. `tests/test_qt_painter.py` allows exactly that. Keep Qt's antialiasing off.
- **Linux + Wayland:** a window can't place itself there, so it runs through XWayland (`QT_QPA_PLATFORM=xcb`) to remember where you put it. Keep it.
- **The tasks of the versions before 1.0 are only kept.** The UI never calls `Store.tasks`, `ensure_today()` or `tracking.follow()`: they roll tasks over. Only sync does.
- **`QTimer.singleShot` always gets a receiver object.** Without one it fires after its widget was deleted, and Python crashes. A test checks it.
- `Store.set` checks types strictly: `True` is not `1`.
- **Changing carry-over, ids, `was`, `moved` or deleting?** Sync reads all of them. Read the top of `src/parasang/online/sync.py`, then run the storm for a while: `PYTHONPATH=src:tests python tests/sync_world.py 0 100 300` (three computers, random changes, random time offline; it says which seed fails).
- **Every version runs the installer of the next one:** `src/parasang/__main__.py --install --from-app`. Never change that call.
- **An X11 program ends with an error when the desktop goes away.** `start.sh` tells a logout from a crash.
