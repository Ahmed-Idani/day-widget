"""Sync between a user's computers: nothing lost, nothing twice. No network, no window.

Each case runs against the pretend server in sync_world.py and, where fastapi is
installed (the server job in CI), against server/app.py itself.
"""
import json
import os
import shutil
import stat
import sys

import pytest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "src")))
sys.path.insert(0, os.path.dirname(__file__))
from parasang.online import sync  # noqa: E402
from parasang.online.sync import chains, erase, exchange, merge, read, shown  # noqa: E402
from sync_world import DAY, HOUR, Computer, PretendServer, RealServer, World, meet, storm  # noqa: E402


@pytest.fixture(params=["pretend", "real"])
def world(request, tmp_path):
    if request.param == "real":
        pytest.importorskip("fastapi")
        w = World(tmp_path, RealServer)
        yield w
        w.server.close()
    else:
        yield World(tmp_path)


@pytest.fixture
def two(world):
    return world.computer("home"), world.computer("uni")


def states(pc):
    return {root: shown(copies) for root, copies in chains(pc.store.data["days"]).items()}


def file_of(pc, name):
    return os.path.join(os.path.dirname(pc.path), name)


# ── the choice ──

def test_nothing_is_sent_before_the_user_turns_it_on(world):
    pc = world.computer("home", on=False)
    pc.store.add("secret")
    assert not pc.sync.on and pc.sync.begin(pc.account) is None and pc.account.sent == []
    assert "names" in sync.ASK and "read" in sync.ASK
    assert "gone" not in pc.store.data                  # and no notes are kept for nothing
    pc.sync.turn_on()
    pc.go()
    assert len(world.server.items()) == 1


def test_off_keeps_the_copy_and_on_again_sends_what_changed(world, two):
    home, uni = two
    home.store.add("stays")
    home.store.add("ticked")
    home.store.add("deleted")
    meet(home, uni)
    home.sync.turn_off()
    before, n = world.server.items(), len(home.account.sent)
    home.store.toggle(home.tid("ticked"))
    home.store.delete(home.tid("deleted"))
    home.start()                                        # the choice outlives a restart
    assert not home.sync.on and home.go() is False and len(home.account.sent) == n
    assert world.server.items() == before and home.sync.copy_left
    world.t += 60
    home.sync.turn_on()
    meet(home, uni)
    assert uni.today() == ["stays", "x ticked"]


def test_erasing_deletes_the_copy_and_nobodys_tasks(world, two):
    home, uni = two
    home.store.add("mine")
    meet(home, uni)
    home.sync.turn_off()
    erase(home.account, home.sync.who)
    home.sync.erased()
    assert world.server.items() == {} and not home.sync.copy_left
    uni.store.add("later")
    uni.sync.note()
    uni.go()
    assert not uni.sync.on and uni.sync.problem == sync.ERASED
    assert world.server.items() == {}                   # the other computer did not send it again
    assert home.today() == ["mine"] and uni.today() == ["mine", "later"]
    for pc in two:
        pc.sync.turn_on()
    meet(home, uni)
    assert home.today() == ["mine", "later"]


def test_erased_between_looking_and_sending(world, two):
    home, uni = two
    meet(home, uni)
    uni.store.add("late")
    job = uni.sync.begin(uni.account)
    _changed, job = uni.sync.finish(exchange(uni.account, job))
    erase(home.account, home.sync.who)
    uni.sync.finish(exchange(uni.account, job))
    assert world.server.items() == {} and not uni.sync.on and uni.today() == ["late"]


def test_turned_off_while_the_answer_is_on_its_way(world, two):
    home, uni = two
    home.store.add("a")
    home.go()
    job = uni.sync.begin(uni.account)
    answer = exchange(uni.account, job)
    uni.sync.turn_off()
    assert uni.sync.finish(answer) == (False, None) and uni.today() == []


def test_another_account_never_gets_the_tasks_by_itself(world):
    pc = world.computer("home")
    pc.store.add("ann's plan")
    pc.go()
    pc.account = type(pc.account)(world.server, "bob")
    pc.store.add("more")
    pc.go()
    assert not pc.sync.on and pc.sync.problem == sync.OTHER
    assert world.server.items("bob") == {}
    with pytest.raises(sync.AccountError):              # nor is bob's copy erased for ann's
        erase(pc.account, "somebody else")
    pc.sync.turn_on()
    pc.go()
    assert len(world.server.items("bob")) == 2


# ── two computers ──

def test_the_first_sync_of_two_full_computers(world):
    home, uni = world.computer("home", on=False), world.computer("uni", on=False)
    for pc, names in ((home, "abc"), (uni, "xyz")):
        for name in names:
            pc.store.add(name)
        pc.store.toggle(pc.tid(names[2]))
    world.t += DAY
    for pc in (home, uni):
        pc.store.add(f"new at {pc.tid('a') if pc is home else pc.tid('x')}"[:6])
        pc.log.add("read", pc.moment().replace(hour=8), 1800)
        pc.sync.turn_on()
    meet(home, uni)
    assert len(states(home)) == 8 and len(home.log.entries) == 2
    assert [t for t in home.today() if t in "abc"] == ["a", "b"]        # each in its own order
    assert [t for t in uni.today() if t in "xyz"] == ["x", "y"]
    assert len(home.store.data["days"]["2026-12-28"]) == 6


def test_a_copied_folder_is_not_twice_the_tasks(world):
    """Somebody carried data.json to the new computer by hand, and used both since."""
    home = world.computer("home", on=False)
    home.store.add("a")
    home.store.add("b")
    shutil.copytree(os.path.dirname(home.path), os.path.join(world.folder, "uni"))
    uni = Computer(world, "uni", on=False)
    world.t += DAY
    home.store.toggle(home.tid("a"))
    uni.store.toggle(uni.tid("b"))
    for pc in (home, uni):
        pc.sync.turn_on()
    meet(home, uni)
    assert home.today() == ["x a", "x b"]


def test_the_same_day_rolled_over_on_both(world, two):
    home, uni = two
    home.store.add("task")
    meet(home, uni)
    world.t += DAY
    for pc in two:
        pc.account.online = False
        pc.store.ensure_today()
        pc.sync.note()
    assert home.tid("task") != uni.tid("task")          # each made its own copy
    meet(home, uni)
    assert home.today() == uni.today() == ["task"]
    sent = len(home.account.sent)
    meet(home, uni)
    assert not [c for c in home.account.sent[sent:] if c[2] and c[2].get("changes")]    # at rest
    world.t += 3 * DAY
    meet(uni, home)
    chain, = states(home).values()
    assert chain.days == ("2026-12-28", "2026-12-29", "2027-01-01") and chain.state == "open"
    assert home.store.carried_days(home.store.tasks[0]) == 4


def test_done_on_monday_goes_from_the_other_computers_tuesday(world, two):
    home, uni = two
    home.store.add("task")
    meet(home, uni)
    home.store.toggle(home.tid("task"))
    home.sync.note()
    world.t += DAY
    assert uni.today() == ["task"]
    meet(uni, home)
    assert uni.today() == [] and home.today() == []
    assert uni.store.day_stats(uni.store.data["days"]["2026-12-28"]) == (1, 1, 0)


def test_ticked_here_and_renamed_there(world, two):
    home, uni = two
    home.store.add("task")
    meet(home, uni)
    world.t += 10
    home.store.toggle(home.tid("task"))
    home.sync.note()
    world.t += 10
    uni.store.rename(uni.tid("task"), "new name")
    uni.store.cycle_prio(uni.tid("new name"))
    uni.sync.note()
    meet(home, uni)
    assert home.today() == ["x new name"] and home.store.tasks[0]["prio"] == 3


@pytest.mark.parametrize("carried", [False, True])
@pytest.mark.parametrize("edit_is_last", [False, True])
def test_edited_here_and_deleted_there(world, two, carried, edit_is_last):
    home, uni = two
    home.store.add("task")
    meet(home, uni)
    world.t += DAY if carried else 10
    for pc in two:
        pc.store.ensure_today()

    def drop():
        home.store.delete(home.tid("task"))
        home.sync.note()

    def edit():
        uni.store.rename(uni.tid("task"), "still wanted")
        uni.sync.note()
    for do in (drop, edit) if edit_is_last else (edit, drop):
        do()
        world.t += 10
    meet(home, uni)
    assert home.today() == (["still wanted"] if edit_is_last else [])
    left = [c.state for c in states(home).values()]     # "let go" stays in History
    assert left == (["open"] if edit_is_last else ["dropped"] if carried else [])


def test_a_place_in_the_list_does_not_bring_a_deleted_task_back(world, two):
    home, uni = two
    for name in "abc":
        home.store.add(name)
    meet(home, uni)
    home.store.delete(home.tid("a"))
    home.sync.note()
    world.t += 10
    uni.store.move(uni.tid("a"), uni.tid("c"), before=False)
    uni.sync.note()
    meet(home, uni)
    assert home.today() == ["b", "c"]


def test_a_week_offline(world, two):
    home, uni = two
    for name in ("open", "done", "gone"):
        home.store.add(name)
    meet(home, uni)
    uni.account.online = False
    uni.store.add("from the train")
    uni.go()
    assert uni.sync.problem == "offline"
    for day in range(7):
        world.t += DAY
        home.store.add(f"day {day}")
        if day == 2:
            home.store.toggle(home.tid("done"))
        if day == 4:
            home.store.delete(home.tid("gone"))
        home.go()
    uni.store.rename(uni.tid("open"), "still open")
    meet(uni, home)
    assert sorted(uni.today()) == sorted(["still open", "from the train"] + [f"day {d}" for d in range(7)])
    assert uni.sync.problem == ""
    assert {c.title: c.state for c in states(uni).values()}["done"] == "done"
    assert len(uni.store.data["days"]) == 8             # the days it slept through are there, too


@pytest.mark.parametrize("skew", [5 * HOUR, -5 * HOUR, 11 * HOUR])
def test_a_clock_that_is_hours_off(world, skew):
    home, uni = world.computer("home"), world.computer("uni", skew=skew)
    home.store.add("task")
    meet(home, uni)
    for i, pc in enumerate([uni, home, uni, home]):     # whoever changes it last is right
        world.t += 60
        pc.store.rename(pc.store.tasks[0]["id"], f"name {i}")
        pc.sync.note()
    for pc in (home, uni):
        pc.go()
    home.go()
    assert home.store.tasks[0]["title"] == uni.store.tasks[0]["title"] == "name 3"
    world.t += DAY
    meet(home, uni)


def test_a_clock_that_jumps_does_not_win_for_ever(tmp_path):
    """Also with a server that does not tell the time (before `now` was in its answer)."""
    world = World(tmp_path, lambda w: PretendServer(w, old=True))
    home, uni = world.computer("home"), world.computer("uni", skew=6 * HOUR)
    home.store.add("task")
    meet(home, uni)
    uni.store.rename(uni.tid("task"), "from the future")
    uni.sync.note()
    meet(home, uni)
    world.t += 5                                        # still "before" that change: seen, so later
    home.store.rename(home.tid("from the future"), "now")
    home.sync.note()
    world.t += HOUR
    meet(home, uni)
    assert uni.today() == ["now"]


def test_a_clock_that_is_days_off_stops_the_sync(world):
    home, lost = world.computer("home"), world.computer("lost", skew=-400 * DAY)
    home.store.add("task")
    home.go()
    lost.store.add("other")
    lost.go()
    assert lost.sync.problem == sync.CLOCK and lost.today() == ["other"]
    assert len(world.server.items()) == 1
    lost.skew = 0
    lost.go()
    assert lost.sync.problem == "" and "task" in lost.today()


def test_two_time_zones(world):
    home, tokyo = world.computer("home"), world.computer("tokyo", tz=14 * HOUR)
    tokyo.store.add("a")                                # it is Tuesday there already
    tokyo.store.add("b")
    meet_all = [tokyo, home, tokyo, home]
    for pc in meet_all:
        pc.go()
    assert home.today() == tokyo.today() == ["a", "b"]
    tokyo.store.toggle(tokyo.tid("a"))
    home.store.toggle(home.tid("b"))
    for pc in meet_all:
        pc.go()
    assert home.today() == ["x a", "x b"]               # done "tomorrow" is done
    assert tokyo.today() == ["x a"]                     # b was done yesterday
    world.t += DAY - 6 * HOUR - (world.t % DAY - 12 * HOUR)
    meet(home, tokyo)
    assert home.today() == tokyo.today() == ["x a"]     # and here it moves to its own day


def test_a_visit_to_tomorrow_and_back(world, two):
    """Store._take_back: a time zone tried in Settings starts the next day too early."""
    home, uni = two
    home.store.add("task")
    meet(home, uni)
    home.tz = 14 * HOUR
    home.go()
    uni.go()
    home.tz = 0
    for _ in range(3):
        home.go()
        uni.go()
    assert home.today() == uni.today() == ["task"]
    world.t += DAY
    meet(home, uni)
    assert home.today() == ["task"]


def test_an_edit_of_a_task_dropped_tomorrow(world, two):
    """Dropped in a time zone where it is tomorrow: back home, today shows its old copy again."""
    home, uni = two
    home.store.add("task")
    meet(home, uni)
    home.tz = 14 * HOUR
    home.store.delete(home.tid("task"))
    home.sync.note()
    home.tz = 0
    assert home.today() == ["task"]
    home.store.rename(home.tid("task"), "still wanted")
    home.sync.note()
    meet(home, uni)
    assert home.today() == uni.today() == ["still wanted"]


# ── the order ──

def test_the_order_within_a_priority(world, two):
    home, uni = two
    for name in "abcde":
        home.store.add(name)
    meet(home, uni)
    uni.store.move(uni.tid("e"), uni.tid("a"))
    uni.sync.note()
    home.store.move(home.tid("b"), home.tid("d"), before=False)
    home.store.add("f")
    home.sync.note()
    moved = [t["title"] for t in home.store.tasks]
    assert moved == list("acdbef")
    meet(home, uni)
    assert home.today() == uni.today() == list("eacdbf")


def test_dropping_in_the_same_gap_again_and_again(world, two):
    home, uni = two
    for name in "abcd":
        home.store.add(name)
    home.sync.note()
    for i in range(200):
        home.store.move(home.tid("cd"[i % 2]), home.tid("b"))
        now = home.today()
        home.sync.note()
        assert home.today() == now
    meet(home, uni)
    assert uni.today() == now


# ── time ──

def test_only_finished_entries_travel(world, two):
    home, uni = two
    task = home.store.add("write")
    meet(home, uni)
    home.log.start("write", task["id"])
    world.t += 100
    home.log.beat()
    home.go()
    uni.go()
    assert home.log.running and uni.log.entries == [] and not uni.log.running
    uni.log.start("read")                               # a timer of its own, untouched
    home.log.pause()
    home.log.set_estimate(task["id"], 30)
    home.sync.note()
    home.go()
    uni.go()
    assert [(e.title, e.task, e.secs) for e in uni.log.entries] == [("write", task["id"], 100)]
    assert uni.log.running["title"] == "read" and uni.log.estimates == {task["id"]: 30}
    uni.log.pause()
    entry = uni.log.entries[0]
    uni.log.edit(entry.id, secs=60)
    uni.log.set_estimate(task["id"], None)
    meet(uni, home)
    assert home.log.find(entry.id).secs == 60 and home.log.estimates == {}
    home.log.delete(entry.id)
    meet(home, uni)
    assert uni.log.find(entry.id) is None


def test_done_there_pauses_the_timer_here(world, two):
    home, uni = two
    task = home.store.add("write")
    meet(home, uni)
    home.log.start("write", task["id"])
    world.t += 100
    uni.store.toggle(uni.tid("write"))
    uni.go()
    assert home.go() and not home.log.running and home.log.entries[0].secs == 100


def test_a_new_name_reaches_the_entries_but_does_not_bring_them_back(world, two):
    home, uni = two
    task = home.store.add("write")
    for hour in (8, 9):
        home.log.add("write", home.moment().replace(hour=hour), 600, task["id"])
    meet(home, uni)
    home.log.delete(home.log.entries[0].id)
    home.sync.note()
    world.t += 60
    uni.store.rename(uni.tid("write"), "write more")
    meet(uni, home)
    assert [e.title for e in home.log.entries] == ["write more"]


def test_dropped_tasks_with_time_come_to_rest(world, two):
    """The entries follow the task's name, so that name must be the same everywhere."""
    home, uni = two
    task = home.store.add("old name")
    home.log.add("old name", home.moment().replace(hour=8), 600, task["id"])
    meet(home, uni)
    world.t += DAY
    home.store.rename(home.tid("old name"), "new name")
    home.sync.note()
    home.store.delete(home.tid("new name"))
    meet(home, uni)                                     # it checks that nobody has more to send
    assert home.log.entries[0].title == uni.log.entries[0].title == "new name"


# ── things that go wrong ──

def test_answers_that_get_lost_change_nothing(world, two):
    home, uni = two
    for name in "abc":
        home.store.add(name)
    home.account.lose = 1
    home.go()
    assert home.sync.problem == "offline" and len(world.server.items()) == 3
    home.start()                                        # killed before it knew
    uni.go()
    uni.store.toggle(uni.tid("a"))
    uni.go()
    home.go()                                           # sends all of it once more
    meet(home, uni)
    assert home.today() == ["b", "c", "x a"]


def test_killed_between_saving_the_lists_and_the_sync_file(world, two):
    home, uni = two
    home.store.add("a")
    home.go()
    shutil.copy(file_of(uni, "sync.json"), file_of(uni, "old"))
    uni.go()
    shutil.copy(file_of(uni, "old"), file_of(uni, "sync.json"))
    uni.start()
    assert uni.today() == ["a"]
    meet(uni, home)
    assert uni.today() == ["a"]


@pytest.mark.parametrize("damage", ["broken", "missing", "yesterday"])
def test_a_lost_list_is_not_a_deleted_one(world, two, damage):
    home, uni = two
    home.store.add("a")
    home.log.add("read", home.moment().replace(hour=8), 600)
    meet(home, uni)
    shutil.copy(home.path, home.path + ".old")
    world.t += 60
    home.store.add("b")
    meet(home, uni)
    for path in (home.path, file_of(home, "time.json")):
        if damage == "broken":
            with open(path, "w", encoding="utf-8") as f:
                f.write("{")
        elif damage == "missing":
            os.remove(path)
    if damage == "yesterday":
        shutil.copy(home.path + ".old", home.path)
    home.start()
    meet(home, uni)
    assert home.today() == uni.today() == ["a", "b"] and len(home.log.entries) == 1
    home.store.delete(home.tid("a"))                    # and deleting still works
    meet(home, uni)
    assert uni.today() == ["b"]


@pytest.mark.parametrize("text", ["{", "[]", "{}", '{"on": true}', '{"on": true, "cursor": 1e999}',
                                  "[" * 100_000, "\x00"])
def test_a_broken_sync_file_turns_it_off_and_loses_nothing(world, two, text):
    home, uni = two
    home.store.add("a")
    home.store.add("b")
    meet(home, uni)
    with open(file_of(home, "sync.json"), "w", encoding="utf-8") as f:
        f.write(text)
    home.store.toggle(home.tid("a"))
    home.start()
    assert not home.sync.on and home.sync.problem == sync.DAMAGED
    assert any(n.startswith("sync.json.broken-") for n in os.listdir(os.path.dirname(home.path)))
    home.sync.turn_on()
    meet(home, uni)
    assert sorted(uni.today()) == ["b", "x a"]


def test_a_full_disk_never_leaves_the_sync_file_ahead(world, two, monkeypatch):
    home, uni = two
    home.store.add("a")
    home.go()

    def full():
        raise OSError("no space left")
    save = uni.store.save
    monkeypatch.setattr(uni.store, "save", full)
    before = open(file_of(uni, "sync.json"), encoding="utf-8").read()
    job, answer = uni.sync.begin(uni.account), None
    answer = exchange(uni.account, job)
    uni.sync.finish(answer)
    assert uni.sync.problem == sync.NO_DISK
    assert open(file_of(uni, "sync.json"), encoding="utf-8").read() == before
    monkeypatch.setattr(uni.store, "save", save)
    uni.go()
    uni.start()
    meet(home, uni)
    assert uni.today() == ["a"]


def test_the_server_went_back_to_a_backup(tmp_path):
    world = World(tmp_path)
    home, uni = world.computer("home"), world.computer("uni")
    home.store.add("a")
    meet(home, uni)
    old = json.dumps([[*k, *v] for k, v in world.server.users["id-ann"]["items"].items()])
    seq = world.server.users["id-ann"]["seq"]
    for name in "bcd":
        world.t += 5
        uni.store.add(name)
        meet(home, uni)
    world.server.users["id-ann"].update(
        items={(k, i): (s, c, b) for k, i, s, c, b in json.loads(old)}, seq=seq)
    world.t += 5
    home.store.add("e")
    for pc in (home, uni, home, uni):                   # who sends something finds out at once,
        world.t += 5
        pc.go()
    world.t += DAY                                      # the others the next day
    meet(home, uni)
    assert len(world.server.items()) == 5 and uni.today() == list("abcde")


def test_many_tasks_come_in_pages(world, two):
    home, uni = two
    for i in range(1100):
        home.store.data["days"].setdefault("2026-12-%02d" % (i % 27 + 1), []).append(
            {"id": f"t{i}", "title": f"{i} " + "\U0001f41b\"\\" * 160, "prio": 1, "done": True})
    home.store.add("today")
    home.store.save()
    home.go()
    posts = [b for _m, p, b in home.account.sent if p == "/sync"]
    assert max(len(b["changes"]) for b in posts) <= 500
    assert max(len(json.dumps(b)) for b in posts) < 1024 * 1024       # what the server takes
    uni.go()
    assert len(states(uni)) == 1101 and uni.picture() == home.picture()


def test_a_full_space_keeps_working_as_far_as_it_goes(world, two, monkeypatch):
    home, uni = two
    if isinstance(world.server, RealServer):
        from server import app
        monkeypatch.setitem(app.PLANS, "free", {**app.PLANS["free"], "bytes": 5000})
    else:
        world.server.limit = 5000
    uni.store.add("from uni")
    uni.go()
    for i in range(60):
        home.store.add(f"task {i}")
    home.go()
    assert home.sync.problem == sync.FULL and "from uni" in home.today()    # news still come in
    assert len(home.today()) == 61
    there = len(world.server.items())
    assert there > 5
    n = len(home.account.sent)
    home.go()
    assert len(home.account.sent) - n < 12                                  # no storm of tries
    for i in range(60):
        if i % 6:
            home.store.delete(home.tid(f"task {i}"))
    world.t += 60
    home.go()
    if isinstance(world.server, RealServer):
        monkeypatch.undo()
    else:
        world.server.limit = None
    meet(home, uni)
    assert sorted(uni.today()) == sorted(["from uni"] + [f"task {i}" for i in range(0, 60, 6)])


def test_signed_out_stops_and_signing_in_goes_on(world, two):
    home, uni = two
    home.store.add("a")
    meet(home, uni)
    token, home.account.token = home.account.token, "not valid"
    if isinstance(world.server, PretendServer):
        good, call = token, world.server.call

        def strict(uid, *rest):
            if uid != good:
                raise sync.AccountError("Sign in again.", 401)
            return call(uid, *rest)
        world.server.call = strict
    home.store.add("b")
    home.go()
    assert home.sync.problem == "Sign in again." and not home.account.signed_in and home.sync.on
    assert home.sync.begin(home.account) is None and home.today() == ["a", "b"]
    home.account.token = token
    meet(home, uni)
    assert uni.today() == ["a", "b"] and home.sync.problem == ""


# ── what comes from the server is not trusted ──

GOOD = {"v": 1, "title": ["t", 5], "prio": [1, 5], "end": [None, 5], "pos": [1, 5],
        "days": ["2026-12-28", "1"]}
ENTRY = {"v": 1, "what": [["t", None], 5], "when": [["2026-12-28T09:00:00+00:00", 60], 5]}


def test_good_items_are_read():
    assert read("task", GOOD)["days"] == {"2026-12-28"} and read("entry", ENTRY)
    assert read("estimate", {"minutes": [5, 5]})
    assert read("task", {**GOOD, "days": ["2026-12-28", "b"]})["days"] == {"2026-12-28", "2026-12-29", "2026-12-31"}


@pytest.mark.parametrize("bad", [
    None, 5, "x", [], {}, {**GOOD, "title": ["", 5]}, {**GOOD, "title": [5, 5]}, {**GOOD, "title": "t"},
    {**GOOD, "title": ["t", -1]}, {**GOOD, "title": ["t", 2 ** 60]}, {**GOOD, "title": ["t", True]},
    {**GOOD, "title": ["t", 5.5]}, {**GOOD, "prio": [4, 5]}, {**GOOD, "prio": [True, 5]}, {**GOOD, "prio": [[], 5]},
    {**GOOD, "end": [["2026-13-01", True], 5]}, {**GOOD, "end": [["2026-12-01", 1], 5]},
    {**GOOD, "end": ["2026-12-01", 5]}, {**GOOD, "pos": [float("nan"), 5]}, {**GOOD, "pos": [float("inf"), 5]},
    {**GOOD, "pos": [10 ** 400, 5]}, {**GOOD, "pos": ["1", 5]}, {**GOOD, "days": []},
    {**GOOD, "days": ["2026-12-28", "0"]}, {**GOOD, "days": ["2026-12-28", "f" * 1001]},
    {**GOOD, "days": ["9999-12-28", "1"]}, {**GOOD, "days": ["2199-12-31", "3"]}, {**GOOD, "days": ["20261228", "1"]},
    {**GOOD, "days": ["2026-12-28", "-1"]}, {**GOOD, "days": ["2026-12-28", 1]}, {"gone": -1}, {"gone": None}])
def test_nonsense_is_not_a_task(bad):
    assert read("task", bad) is None


@pytest.mark.parametrize("bad", [
    {**ENTRY, "what": [["", None], 5]}, {**ENTRY, "what": [["t", "../x"], 5]}, {**ENTRY, "what": ["t", 5]},
    {**ENTRY, "when": [["2026-12-28T09:00:00", 60], 5]}, {**ENTRY, "when": [["2026-12-28T09:00:00+00:00", 0], 5]},
    {**ENTRY, "when": [["2026-12-28T09:00:00+00:00", 10 ** 9], 5]},
    {**ENTRY, "when": [["2026-12-28T09:00:00+00:00", True], 5]},
    {**ENTRY, "when": [["0001-01-01T00:00:00+23:00", 60], 5]}, {**ENTRY, "when": [[5, 60], 5]}])
def test_nonsense_is_not_an_entry(bad):
    assert read("entry", bad) is None
    assert read("estimate", {"minutes": [0, 5]}) is None


def test_odd_text_is_cut_and_can_be_saved():
    assert len(read("task", {**GOOD, "title": ["x" * 9999, 5]})["title"][0]) == 500
    title = read("task", {**GOOD, "title": ["\ud800 half", 5]})["title"][0]
    assert title.encode() and "half" in title


def test_a_server_that_talks_nonsense_does_no_harm(tmp_path):
    world = World(tmp_path)
    home, uni = world.computer("home"), world.computer("uni")
    task = home.store.add("a")
    meet(home, uni)
    items = world.server.users["id-ann"]["items"]
    seq = world.server.users["id-ann"]["seq"]
    now = int(world.t * 1000)
    odd = {("task", task["id"]): "[" * 4000, ("task", "x1"): "{", ("task", "x2"): json.dumps({**GOOD, "v": 2}),
           ("entry", "x3"): "null", ("task", "x4"): '{"v":1,"title":["\\ud800",1]}', ("estimate", "x5"): "1e999"}
    for i, (key, text) in enumerate(odd.items()):
        items[key] = (seq + 1 + i, now, text)
    world.server.users["id-ann"]["seq"] = seq + 9
    world.t += 5
    assert home.go() is False and home.today() == ["a"]
    assert '"title":["a",' in world.server.items()["task", task["id"]]      # it knows better
    assert '"v": 2' in world.server.items()["task", "x2"]                   # a newer Day's, left alone
    uni.go()
    assert uni.today() == ["a"]


@pytest.mark.parametrize("answer", [None, [], {}, {"cursor": -1}, {"cursor": "1", "more": False, "changes": []},
                                    {"cursor": 0, "more": True, "changes": []},
                                    {"cursor": 5, "more": False, "changes": [{"kind": "task"}]},
                                    {"cursor": 5, "more": False, "changes": [5]},
                                    {"cursor": 5, "more": False, "changes": [], "now": "x"}])
def test_answers_that_make_no_sense(tmp_path, answer):
    pc = World(tmp_path).computer("home")
    pc.store.add("a")
    pc.go()
    before = pc.sync.cursor
    pc.account.call = lambda *_a, **_k: answer
    pc.go()
    assert pc.sync.problem == sync.NONSENSE and pc.today() == ["a"] and pc.sync.cursor == before


# ── the rules and the files ──

def test_merging_is_the_same_in_any_order_and_twice():
    import itertools
    import random
    rnd = random.Random(1)

    def some():
        return {"title": [rnd.choice("ab"), rnd.randrange(4)], "prio": [rnd.randrange(1, 4), rnd.randrange(4)],
                "pos": [rnd.randrange(3), rnd.randrange(4)],
                "end": [rnd.choice((None, ["2026-12-28", True], ["2026-12-28", False])), rnd.randrange(4)],
                "days": frozenset(rnd.sample(("2026-12-27", "2026-12-28", "2026-12-29"), 2)),
                "from": rnd.choice((None, "2026-12-27"))}
    for _ in range(500):
        items = [some() for _ in range(3)]
        assert len({str(sync.body("task", merge(merge(a, b), c)))
                    for a, b, c in itertools.permutations(items)}) == 1
        a, b = items[0], rnd.choice((items[1], {"gone": rnd.randrange(4)}))
        assert merge(a, b) == merge(b, a) == merge(merge(a, b), b) and merge(a, a) == a


def test_equal_times_keep_the_task():
    item = read("task", GOOD)
    done = {**item, "end": [["2026-12-28", True], 5]}
    dropped = {**item, "end": [["2026-12-28", False], 5]}
    assert merge(item, {"gone": 5}) is item and merge(item, {"gone": 6}) == {"gone": 6}
    assert merge(item, done)["end"][0][1] is True and merge(dropped, item)["end"][0] is None


def test_the_file_is_private_and_settings_stay_here(world, two):
    home, uni = two
    home.store.set("theme", "nightshift")
    home.store.set_position(5, 6)
    home.store.add("a")
    meet(home, uni)
    assert uni.store.settings["theme"] == "desert" and uni.store.position is None
    assert not {"theme", "pos\": [5"} & set(json.dumps(sorted(world.server.items().values(), key=str)))
    if os.name == "posix":
        assert stat.S_IMODE(os.stat(file_of(home, "sync.json")).st_mode) == 0o600


def test_old_tasks_left_behind_are_not_dug_out(world):
    home, uni = world.computer("home", on=False), world.computer("uni")
    home.store.data["days"] = {"2026-11-02": [{"id": "old", "title": "left", "prio": 2, "done": False}],
                               "2026-11-03": [], "2026-11-04": []}
    home.store.add("today")
    home.sync.turn_on()
    meet(home, uni)
    assert uni.today() == ["today"] and states(uni)["old"].state == "dropped"


def test_an_id_written_by_hand_stays_on_its_computer(world, two):
    home, uni = two
    home.store.data["days"]["2026-12-28"] = [{"id": "my id!", "title": "by hand", "prio": 2, "done": False}]
    home.store.add("a")
    meet_first = home.go()
    uni.go()
    assert uni.today() == ["a"] and sorted(home.today()) == ["a", "by hand"] and meet_first is not None


def test_a_year_of_rolling_over_fits(world, two):
    home, uni = two
    home.store.add("never")
    home.go()
    for i in range(400):
        world.t += DAY
        home.store.ensure_today()
        if i % 50 == 0:
            home.go()                                   # a session unused for 90 days ends
            uni.go()
    home.sync.note()
    meet(home, uni)
    chain, = states(uni).values()
    assert len(chain.days) == 401 and max(len(b) for b in world.server.items().values()) < 400


# ── the storm (sync_world.py runs it for longer, by hand) ──

@pytest.mark.parametrize("seed", range(8))
def test_a_storm_loses_nothing(tmp_path, seed):
    storm(str(tmp_path), seed, 300, crashes=seed == 7, travel=seed > 3,
          skews=(0, 5 * HOUR, -4 * HOUR) if seed % 2 else (0, 0, 0),
          zones=(0, 9 * HOUR, 0) if seed % 4 > 1 else (0, 0, 0))


def test_a_storm_at_the_real_server(tmp_path):
    pytest.importorskip("fastapi")
    storm(str(tmp_path), 99, 300, RealServer)
