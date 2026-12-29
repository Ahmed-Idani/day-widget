"""When sync runs (day/sync.py says what it does): at the start, a few seconds after a
change and every few minutes. Only while the user has turned it on and is signed in.

The network is on the Net thread. The lists are only touched here, on the UI's thread,
and never while the user is editing, dragging or holding a mouse button down.
"""
import os

from PySide6.QtCore import QObject, Qt, QTimer
from PySide6.QtGui import QGuiApplication

from day.sync import NO_DISK, Sync, erase, exchange

SOON_MS = 4000
EVERY_MS = 5 * 60 * 1000
HANDS_MS = 500


def path_beside(data_path):
    """sync.json for a data.json: the same folder, and never the same file."""
    folder, name = os.path.split(data_path)
    return os.path.join(folder, "sync.json" if name == "data.json"
                        else os.path.splitext(name)[0] + ".sync.json")


class Syncing(QObject):
    """win: the DayWindow (store, log, account, net, page)."""

    def __init__(self, win):
        super().__init__(win)
        self.win = win
        self.sync = Sync(path_beside(win.store.path), win.store, win.log)
        self.soon = QTimer(self)
        self.soon.setSingleShot(True)
        self.soon.setInterval(SOON_MS)
        self.soon.timeout.connect(self._note)
        self.regular = QTimer(self)
        self.regular.setInterval(EVERY_MS)
        self.regular.timeout.connect(self.go)
        if not win.preview:
            win.store.on_save = win.log.on_save = self._changed

    def watch(self):
        """Run the timers if they should: after the start, signing in or out, and a choice."""
        if self.sync.on and self.win.account.signed_in and not self.win.preview:
            if not self.regular.isActive():
                self.regular.start()
                self.go()
        else:
            self.regular.stop()

    def go(self):
        job = self.sync.begin(self.win.account)
        if job:
            self._run(job)

    def _run(self, job):
        account = self.win.account
        self.win.net.run(lambda: exchange(account, job),
                         lambda answer, wrong: self._answer(job, answer, wrong))

    def _hands_busy(self):
        page = self.win.page
        return page.dragging or page.editing is not None or getattr(page, "pending_drop", None) \
            or QGuiApplication.mouseButtons() != Qt.MouseButton.NoButton

    def _answer(self, job, answer, wrong):
        if self.win.net.closing:
            return
        if self._hands_busy():
            QTimer.singleShot(HANDS_MS, self, lambda: self._answer(job, answer, wrong))
            return
        if answer is None:
            self.sync.give_up(job, wrong)
            self._show()
            return
        changed, after = self.sync.finish(answer)
        if changed:
            self.win.watch_timer()              # a task done elsewhere pauses its timer
            self.win.page.refresh(animate=False)
            if self.win.stats is not None and self.win.stats.isVisible():
                self.win.stats.refresh()
        if after:
            self._run(after)
            return
        self.watch()
        if answer.status == 401:
            self.win.share(answer.wrong)        # signed out: the groups go, too
        else:
            self._show()

    def _show(self):
        if self.win.page_name == "groups":
            self.win.page.refresh(animate=False)

    # ── something changed here ──
    def _changed(self):
        if self.sync.on:
            self.soon.start()

    def _note(self):
        if self._hands_busy() or self.sync.busy:
            self.soon.start()                   # in a moment, then
            return
        try:
            news = self.sync.note()
        except OSError:
            self.sync.problem = NO_DISK
            return
        if news:
            self.go()

    def close(self):
        """Day closes: remember when the last changes were made."""
        self.soon.stop()
        self.regular.stop()
        if self.sync.on and not self.win.preview:
            try:
                self.sync.note()
            except OSError:
                pass

    # ── the user's choice ──
    def turn_on(self):
        self.sync.turn_on()
        self.watch()

    def turn_off(self):
        self.sync.turn_off()
        self.watch()

    def erase(self, then):
        """Turn it off and delete the server's copy. then(what is wrong, or "")."""
        self.turn_off()
        account, who = self.win.account, self.sync.who

        def done(_answer, wrong):
            if not wrong:
                self.sync.erased()
            then(wrong and f"Sync is off, but its copy is still on the server. {wrong}")
        self.win.net.run(lambda: erase(account, who), done)
