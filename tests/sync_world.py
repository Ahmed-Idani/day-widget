"""Computers, clocks and servers for tests/test_sync.py. Nothing here opens a window or a port."""
import datetime as dt
import json
import os

from parasang.online.account import AccountError
from parasang.online.exchange import exchange
from parasang.online.items import view
from parasang.online.sync import Sync
from parasang.online.items import chains, shown
from parasang.timer.timelog import TimeLog
from parasang.timer.store import Store

NOON = dt.datetime(2026, 12, 28, 12, tzinfo=dt.timezone.utc).timestamp()        # a Monday
HOUR, DAY = 3600, 86400


class PretendServer:
    """/sync as server/app.py does it, for machines without fastapi. old: before it told the time."""

    def __init__(self, world, old=False):
        self.world, self.old, self.users, self.limit, self.names = world, old, {}, None, {}

    def login(self, name):
        return self.names.setdefault(name, f"id-{name}")

    def call(self, uid, method, path, body):
        u = self.users.setdefault(uid, {"seq": 0, "copy": 0, "items": {}})
        if path == "/me":
            return {"id": uid}
        if method == "DELETE":
            u["items"], u["copy"] = {}, u["copy"] + 1
            return {"ok": True}
        items, seq = dict(u["items"]), u["seq"]
        assert len(body["changes"]) <= 500
        if body.get("copy") not in (None, u["copy"]):
            raise AccountError("erased", 409)
        for ch in body["changes"]:
            assert set(ch) == {"kind", "id", "changed", "body"} and len(ch["body"] or "") <= 4000
            key, changed = (ch["kind"], ch["id"]), min(ch["changed"], int(self.world.t + 300) * 1000)
            if key in items and items[key][1] >= changed:
                continue
            seq += 1
            items[key] = (seq, changed, ch["body"])
        if body["changes"] and self.limit is not None and \
                sum(len((b or "").encode()) + 100 for _s, _c, b in items.values()) > self.limit:
            raise AccountError("full", 402)
        u["items"], u["seq"] = items, seq
        rows = sorted((v, k) for k, v in items.items() if v[0] > body["since"])
        page = rows[:500]
        out = {"cursor": page[-1][0][0] if page else body["since"], "more": len(rows) > 500,
               "changes": [{"kind": k[0], "id": k[1], "changed": v[1], "body": v[2]} for v, k in page]}
        return out if self.old else {**out, "now": int(self.world.t) * 1000, "copy": u["copy"]}

    def items(self, name="ann"):
        return {k: v[2] for k, v in self.users[self.login(name)]["items"].items()}


class RealServer:
    """The same through server/app.py itself, without a socket."""

    def __init__(self, world):
        from fastapi.testclient import TestClient
        from server import app
        from server.tests import pg
        self.app = app.create_app({"DAY_ENV": "testing", "DAY_DB": pg.fresh(),
                                   "DAY_URL": "https://day.test", "DAY_SECRET": "s" * 40,
                                   "DAY_DEV_KEY": "dev"}, clock=lambda: world.t)
        self.app.state.limiter.check = lambda *_a: None
        self.http = TestClient(self.app, base_url="https://day.test")
        self.close = self.app.state.pool.close

    def login(self, name):
        return self.http.post(f"/dev/login/{name}", headers={"X-Dev-Key": "dev"}).json()["token"]

    def call(self, token, method, path, body):
        r = self.http.request(method, path, json=body, headers={"Authorization": f"Bearer {token}"})
        if r.status_code != 200:
            raise AccountError(str(r.json()["detail"]), r.status_code)
        return r.json()

    def items(self, name="ann"):
        got = self.call(self.login(name), "GET", "/me/export", None)["items"]
        return {(i["kind"], i["id"]): i["body"] for i in got}


class Session:
    """Stands in for parasang.online.account.Account."""

    def __init__(self, server, name):
        self.server, self.token, self.online = server, server.login(name), True
        self.lose = 0                   # this many answers get lost after the server has done its work
        self.drop = 0                   # this many changes get lost on their way to it
        self.sent = []

    signed_in = property(lambda self: bool(self.token))

    def call(self, method, path, body=None):
        if not self.online:
            raise AccountError("offline")
        body = json.loads(json.dumps(body))
        self.sent.append((method, path, body))
        if self.drop and body and body.get("changes"):
            self.drop -= 1
            raise AccountError("offline")
        try:
            answer = self.server.call(self.token, method, path, body)
        except AccountError as e:
            if e.status == 401:
                self.token = None
            raise
        if self.lose and body and body.get("changes"):
            self.lose -= 1
            raise AccountError("offline")
        return json.loads(json.dumps(answer))


class World:
    def __init__(self, folder, server=None):
        self.t, self.folder = NOON, str(folder)
        self.server = server(self) if server else PretendServer(self)

    def computer(self, name, user="ann", **kw):
        return Computer(self, name, user, **kw)


class Computer:
    def __init__(self, world, name, user="ann", skew=0, tz=0, on=True):
        self.world, self.skew, self.tz = world, skew, tz
        self.path = os.path.join(world.folder, name, "data.json")
        self.account = Session(world.server, user)
        self.start()
        if on:
            self.sync.turn_on()

    def wall(self):
        return self.world.t + self.skew

    def moment(self):
        return dt.datetime.fromtimestamp(self.wall(), dt.timezone(dt.timedelta(seconds=self.tz)))

    def start(self):
        """Start Day, or start it again after it was killed."""
        folder = os.path.dirname(self.path)
        self.store = Store(self.path, clock=lambda: self.moment().date())
        self.log = TimeLog(os.path.join(folder, "time.json"), now=self.moment, mono=lambda: self.world.t)
        self.sync = Sync(os.path.join(folder, "sync.json"), self.store, self.log, wall=self.wall)

    def go(self, meanwhile=lambda: None):
        """One round, as the window does it. meanwhile: what the user does while it waits."""
        job, changed = self.sync.begin(self.account), False
        while job:
            answer = exchange(self.account, job)
            meanwhile()
            news, job = self.sync.finish(answer)
            changed = changed or news
        self.check()
        return changed

    def check(self):
        """The lists show the items, each task in one place, and what is saved is what is shown."""
        found = chains(self.store.data["days"])
        for root, copies in found.items():
            days = [d for d, _t in copies]
            assert len(days) == len(set(days)) and copies[0][1]["id"] == root
            assert all(t.get("moved") and not t["done"] for _d, t in copies[:-1])
        ids = [t["id"] for ts in self.store.data["days"].values() for t in ts]
        assert len(ids) == len(set(ids))
        if self.sync.on and self.sync.day == self.store.key:
            for root, r in self.sync.records["task"].items():
                want = view(r.item, self.store.key)
                assert (shown(found[root]) if root in found else want._replace(days=())) == want
        with open(self.path, encoding="utf-8") as f:
            assert json.load(f)["days"] == self.store.data["days"]

    # what a person sees
    def today(self):
        return [("x " if t["done"] else "") + t["title"] for t in self.store.ordered()]

    def open_now(self):
        return [t["title"] for t in self.store.ordered() if not t["done"]]

    def picture(self):
        """Everything there is, in a form that must be the same on every computer."""
        days = {}
        for root, copies in chains(self.store.data["days"]).items():
            chain = shown(copies)
            for day, t in copies:
                live = day == chain.days[-1]
                days.setdefault(day, []).append(
                    (root, t["done"], bool(t.get("moved")), t["title"] if live else "",
                     t["prio"] if live else 0, t.get("from")))
        return ({d: sorted(ts) for d, ts in days.items()},
                [(self.store.roots()[t["id"]], t["title"], t["done"]) for t in self.store.ordered()],
                sorted((e.id, e.title, e.task or "", e.start.isoformat(), e.secs) for e in self.log.entries),
                self.log.estimates)

    def tid(self, title):
        return next(t["id"] for t in self.store.tasks if t["title"] == title)


def meet(*computers):
    """Everybody goes online until nobody has anything new."""
    for _ in range(4):
        for c in computers:
            c.account.online = True
            c.world.t += 1
            c.go()
            c.sync.note()
    first = computers[0].picture()
    for c in computers[1:]:
        assert c.picture() == first
    assert not any(r.dirty for c in computers for rs in c.sync.records.values() for r in rs.values())


# ── thousands of random things on three computers ──

class Diary:
    """What people did to each task, and so what must be there in the end."""

    def __init__(self):
        self.tasks, self.entries = {}, {}

    def did(self, when, root, what, value=None):
        self.tasks.setdefault(root, []).append((when, what, value))

    def check(self, computer):
        found = {root: shown(c) for root, c in chains(computer.store.data["days"]).items()}
        assert set(found) <= set(self.tasks), "a task nobody made"
        doubled = [t["title"] for t in computer.store.tasks]
        assert len(doubled) == len(set(doubled)), "a task twice"        # every name is given once
        for root, story in self.tasks.items():
            story.sort(key=lambda s: s[0])
            last = {what: (when, value) for when, what, value in story}
            wanted = max(last[w][0] for w in ("title", "prio", "done") if w in last)
            chain = found.get(root)
            if "deleted" not in last:
                assert chain, f"lost: {story}"
                assert (chain.title, chain.prio) == (last["title"][1], last["prio"][1]), story
                assert chain.state == ("done" if last["done"][1] else "open"), story
            elif wanted > last["deleted"][0]:
                assert chain and chain.state != "dropped", f"lost: {story}"
            else:
                assert chain is None or chain.state == "dropped", f"it is back: {story}"
        have = {e.id: e.secs for e in computer.log.entries}
        assert have == {k: v for k, v in self.entries.items() if v is not None}, "time entries"


def storm(folder, seed, steps, server=None, skews=(0, 0, 0), zones=(0, 0, 0), crashes=False, travel=False):
    """Three computers, `steps` random steps, random time offline. In the end all show the same,
    and what the diary says. crashes: also kill Day between saving the lists and sync.json; what
    was merged then looks like a change made here, so an older name may win, but nothing is lost.
    travel: the time zone changes now and then, so days start too early and are taken back."""
    import random
    rnd = random.Random(seed)
    w, diary, names = World(folder, server), Diary(), iter(range(10 ** 9))
    pcs = [w.computer(f"c{i}", skew=s, tz=z) for i, (s, z) in enumerate(zip(skews, zones))]
    for pc in pcs:
        pc.go()

    def act(pc):
        """One thing a user does; returns what the diary should say about it."""
        store, log = pc.store, pc.log
        tasks, what = store.tasks, rnd.random()
        t = rnd.choice(tasks) if tasks else None
        root = store.roots()[t["id"]] if t else None
        if t is None or what < 0.22:
            t = store.add(f"t{next(names)}", rnd.choice((1, 2, 3)))
            if rnd.random() < 0.2:
                log.set_estimate(t["id"], rnd.randrange(1, 90))
            return [(t["id"], "title", t["title"]), (t["id"], "prio", t["prio"]), (t["id"], "done", False)]
        if what < 0.42:
            return [(root, "done", store.toggle(t["id"])["done"])]
        if what < 0.52:
            return [(root, "title", store.rename(t["id"], f"t{next(names)}")["title"])]
        if what < 0.60:
            return [(root, "prio", store.cycle_prio(t["id"])["prio"])]
        if what < 0.70:
            store.delete(t["id"])
            return [(root, "deleted", None)]
        if what < 0.82:
            other = rnd.choice(tasks)
            before, after = t["prio"], other["prio"]
            moved = store.move(t["id"], other["id"], rnd.random() < 0.5)
            return [(root, "prio", after)] if moved and before != after else []
        if what < 0.90 and not t["done"]:
            log.start(t["title"], root)
            w.t += rnd.randrange(3, 170)
            log.beat()
            if rnd.random() < 0.7:
                log.pause()
        elif what < 0.95:
            log.pause()
        elif log.entries:
            e = rnd.choice(log.entries)
            if rnd.random() < 0.5:
                log.delete(e.id)
                diary.entries[e.id] = None
        return []

    def live(pc):
        for root, field, value in act(pc):
            diary.did(w.t, root, field, value)
        w.t += 2

    def book(pc):
        """New entries appear when a timer stops, whatever stopped it."""
        for e in pc.log.entries:
            diary.entries.setdefault(e.id, e.secs)

    for _ in range(steps):
        w.t += rnd.choice((3, 5, 60, 170, 900, HOUR, 5 * HOUR)) if rnd.random() < 0.97 else rnd.randrange(8) * DAY + 3
        pc, what = rnd.choice(pcs), rnd.random()
        if travel and rnd.random() < 0.04:
            pc.tz = rnd.choice((0, 9 * HOUR, 14 * HOUR, -8 * HOUR))
        if what < 0.72:
            live(pc)
            mine = pc.open_now()
            if rnd.random() < 0.05:
                book(pc)
                pc.start()              # killed before it could note the change; does it right away
            back = pc.sync.day > pc.store.key       # then tasks come back from tomorrow, too
            pc.sync.note()
            assert back or pc.open_now() == mine, "noting a change changed the list"
        elif what < 0.90:
            if rnd.random() < 0.3:
                pc.account.lose, pc.account.drop = rnd.randrange(3), rnd.randrange(2)
            before = open(os.path.join(os.path.dirname(pc.path), "sync.json"), "rb").read()
            pc.go(lambda: rnd.random() < 0.3 and live(pc))
            pc.account.lose = pc.account.drop = 0
            if crashes and rnd.random() < 0.3:
                with open(os.path.join(os.path.dirname(pc.path), "sync.json"), "wb") as f:
                    f.write(before)
                book(pc)
                pc.start()
                pc.sync.note()
        elif what < 0.97:
            pc.account.online = not pc.account.online
        else:
            book(pc)
            pc.start()
        book(pc)
        pc.check()
    for pc, zone in zip(pcs, zones):
        pc.tz = zone
        pc.log.pause()
        pc.sync.note()
        book(pc)
    w.t += 2 * DAY - (w.t - NOON) % DAY - 6 * HOUR       # six in the morning: the same day everywhere
    for pc in pcs:
        pc.log.beat()
        pc.sync.note()
        book(pc)
    meet(*pcs)
    if not crashes:
        for pc in pcs:
            diary.check(pc)
    else:
        alive = {root for root, story in diary.tasks.items() if "deleted" not in {s[1] for s in story}}
        found = chains(pcs[0].store.data["days"])
        assert alive <= set(found) <= set(diary.tasks)
        assert not [r for r in alive if shown(found[r]).state == "dropped"]
    return diary, pcs


if __name__ == "__main__":               # python tests/sync_world.py FROM TO [STEPS] [real]
    import sys
    import tempfile
    first, last = int(sys.argv[1]), int(sys.argv[2])
    many = int(sys.argv[3]) if len(sys.argv) > 3 else 1500
    for number in range(first, last):
        with tempfile.TemporaryDirectory() as tmp:
            odd = number % 4
            made = RealServer if "real" in sys.argv else None
            try:
                book_, _pcs = storm(tmp, number, many, made, crashes=number % 5 == 4,
                                    travel=number % 3 == 0,
                                    skews=(0, 5 * HOUR, -4 * HOUR) if odd in (1, 3) else (0, 0, 0),
                                    zones=(0, 9 * HOUR, 0) if odd in (2, 3) else (0, 0, 0))
            except BaseException:
                print("seed", number)
                raise
            print(number, len(book_.tasks), "tasks,", len(book_.entries), "entries", flush=True)
