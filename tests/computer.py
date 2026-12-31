"""One computer with the app on it, for tests: real files, and clocks that a test moves by hand."""
import datetime as dt
import os

from parasang.pages.desk import Desk
from parasang.timer.timelog import TimeLog
from parasang.timer.store import Store

TZ = dt.timezone(dt.timedelta(hours=1))
START = dt.datetime(2026, 12, 29, 9, 0, tzinfo=TZ)          # a Tuesday


class Computer:
    def __init__(self, folder, start=START):
        self.folder, self.wall, self.mono, self.touched = str(folder), start, 1000.0, 1000.0
        self.open()

    def open(self):
        self.store = Store(os.path.join(self.folder, "data.json"), clock=lambda: self.wall.date())
        self.log = TimeLog(os.path.join(self.folder, "time.json"), now=lambda: self.wall,
                           mono=lambda: self.mono)
        self.desk = Desk(self.store, self.log)

    def sleep(self, secs):
        """Time passes and the app doesn't run: asleep, closed or killed."""
        self.wall += dt.timedelta(seconds=secs)

    def restart(self, secs=1):
        self.sleep(secs)
        self.open()

    def wait(self, secs, away=False):
        """Time passes. away: nobody touches anything. Returns the news."""
        news = []
        while secs > 0:
            step = min(secs, 20)
            secs -= step
            self.wall += dt.timedelta(seconds=step)
            self.mono += step
            if not away:
                self.touched = self.mono
            self.desk.tick(self.mono - self.touched)
            news += self.desk.take_news()
        return news

    def do(self, action, arg=None):
        """A click, a second after the last one."""
        self.wait(1)
        return self.desk.do(action, arg)

    def did(self, title, days_ago, minutes, hour=9):
        """Work on an earlier day."""
        start = (self.wall - dt.timedelta(days=days_ago)).replace(hour=hour, minute=0, second=0)
        entry = self.log.add(title, start, minutes * 60)
        self.desk.count()
        return entry

    @property
    def view(self):
        return self.desk.view()
