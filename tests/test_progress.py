"""Today, the week, the goal and the story (src/parasang/timer/progress.py). No screen."""
import datetime as dt
import os
import random
import re
import sys

import pytest

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(ROOT, "src"))
sys.path.insert(0, os.path.join(ROOT, "tests"))
from parasang.timer.focus import Focus  # noqa: E402
from parasang.timer.progress import (covered, days_where_made, once, progress,  # noqa: E402
                          rare_shown, story)
from parasang.timer.stories import DESERT, FOREST, NIGHT_RAIN, SEA, WONDERS  # noqa: E402
from parasang.timer.timelog import Entry, TimeLog  # noqa: E402
from parasang.timer.store import Store  # noqa: E402

UTC = dt.timezone.utc
NOW = dt.datetime(2026, 12, 29, 18, 0, tzinfo=UTC)          # a Tuesday
TODAY = NOW.date()


class World:
    def __init__(self, folder):
        self.now = NOW
        self.store = Store(str(folder / "data.json"), clock=lambda: self.now.date())
        self.store.settings["tz"] = "UTC"
        self.log = TimeLog(str(folder / "time.json"), now=lambda: self.now, mono=lambda: 0.0)

    def did(self, title, days_ago, hour, minutes):
        start = dt.datetime.combine(TODAY - dt.timedelta(days=days_ago), dt.time(hour), UTC)
        entry = self.log.add(title, start, minutes * 60)
        assert entry
        return entry

    progress = property(lambda self: progress(self.store, self.log))
    story = property(lambda self: story(self.store, self.log))


@pytest.fixture
def world(tmp_path):
    return World(tmp_path)


def test_nothing_yet(world):
    p, s = world.progress, world.story
    assert (p.today, p.goal, p.frac, p.reached, p.week, p.shares) == (0, 7200, 0, False, 0, ())
    assert [d.label for d in p.days] == list("WTFSSMT") and not any(d.reached for d in p.days)
    assert (s.place, s.name, s.hours, s.next_at, s.frac, s.goals, s.rare) == \
        (1, "Sijilmasa", 0, 1, 0, 0, False)


def test_today_and_the_week(world):
    world.did("thesis", 0, 9, 90)
    world.did("email", 0, 12, 45)
    world.did("Thesis", 6, 9, 60)
    world.did("old", 7, 9, 600)
    p = world.progress
    assert p.today == 135 * 60 and p.reached and p.frac == 1 and p.week == 195 * 60
    assert [(s.title, s.secs // 60) for s in p.shares] == [("thesis", 150), ("email", 45)]
    assert sum(s.frac for s in p.shares) == pytest.approx(1)
    assert [d.reached for d in p.days] == [False] * 6 + [True]


def test_what_runs_counts_at_once(world):
    ticks = [0.0]
    world.log._mono = lambda: ticks[0]
    focus = Focus(world.store, world.log)
    world.store.set_goal(1)
    focus.start("thesis", 25)
    ticks[0], world.now = 70.0, NOW + dt.timedelta(seconds=70)
    focus.tick()
    assert world.progress.today == 70 and world.progress.reached and world.story.goals == 1


def test_the_names_add_up_to_the_total_when_two_computers_overlap(world):
    world.did("a", 0, 9, 60)
    world.did("b", 0, 9, 120)
    world.did("c", 0, 10, 30)
    p = world.progress
    assert p.today == p.week == sum(s.secs for s in p.shares) == 120 * 60


@pytest.mark.parametrize("seed", range(30))
def test_every_minute_once(seed):
    rnd = random.Random(seed)
    entries = [Entry(str(i), "x", None, NOW + dt.timedelta(seconds=rnd.randrange(4000)), rnd.randrange(1, 900))
               for i in range(rnd.randrange(1, 12))]
    secs = {int((e.start - NOW).total_seconds()) + i for e in entries for i in range(e.secs)}
    assert sum(e.secs for e in once(entries)) == len(secs) \
        == covered((e.start, e.end) for e in entries) == sum(days_where_made(entries).values())


# ── the story ──

@pytest.mark.parametrize("file, places", [
    ("story.md", DESERT), ("story-sea.md", SEA), ("story-forest.md", FOREST), ("story-wonders.md", WONDERS),
    ("story-noir.md", NIGHT_RAIN)])
def test_the_places_are_those_of_the_story(file, places):
    with open(os.path.join(ROOT, "docs", "design", file), encoding="utf-8") as f:
        rows = re.findall(r"^\| (\d+) \| (\d+) \| (.+?) \| (.+?) \|", f.read(), re.M)
    assert [(int(h), name, line) for _n, h, name, line in rows] == list(places)
    assert [int(n) for n, *_ in rows] == list(range(1, 21))


@pytest.mark.parametrize("minutes, place", [(59, 1), (60, 2), (179, 2), (180, 3), (80 * 60 - 1, 19),
                                            (80 * 60, 20), (500 * 60, 20)])
def test_an_hour_of_focus_is_an_hour_of_road(world, minutes, place):
    day = 1
    while minutes:
        some = min(minutes, 600)
        world.did("a", day, 6, some)
        minutes, day = minutes - some, day + 2                  # days without focus cost nothing
    s = world.story
    assert s.place == place and s.name == DESERT[place - 1][1] and 0 <= s.frac <= 1
    assert (s.next_at == 0) == (place == 20)


def test_seven_goals_and_the_rare_event(world):
    for i in range(7):
        assert world.story.goals == i and not world.story.rare
        world.did("a", 40 - i * 3, 9, 120)                      # not in a row
    assert world.story.goals == 7 and world.story.rare
    rare_shown(world.store, world.log)
    assert not world.story.rare
    gone = world.did("a", 1, 9, 120)
    world.log.delete(gone.id)                                   # back to seven: not again
    assert not world.story.rare
    for i in range(8):                                          # sync brings many days at once
        world.did("a", 80 - i, 9, 120)
    assert world.story.goals == 15 and world.story.rare


def test_a_higher_goal_takes_no_reached_day_away(world):
    world.did("a", 1, 9, 130)
    world.did("a", 0, 9, 130)
    assert world.story.goals == 2
    world.store.set_goal(600)
    assert world.story.goals == 2 and world.progress.goal == 36000 and world.progress.frac < 1


def test_deleting_moves_the_caravan_to_where_the_hours_lead(world):
    world.did("a", 3, 9, 60)
    e = world.did("a", 2, 9, 120)
    assert world.story.place == 3
    world.log.delete(e.id)
    assert world.story.place == 2 and world.story.hours == 1


def test_another_time_zone_moves_no_day(world):
    ago = dt.datetime(2026, 12, 20, 23, 0, tzinfo=dt.timezone(dt.timedelta(hours=1)))
    assert world.log.add("a", ago - dt.timedelta(hours=2), 3 * 3600)        # 21:00 to 24:00
    for tz in ("UTC", "Asia/Tokyo", "America/Los_Angeles"):
        world.store.set("tz", tz)
        assert world.story.goals == 1


@pytest.mark.parametrize("seed", range(40))
def test_sync_never_moves_the_story_back(world, seed):
    """Whatever entries of other computers come in, the hours, the place and the goals only grow."""
    rnd = random.Random(seed)
    zones = [dt.timezone(dt.timedelta(hours=h)) for h in (0, 1, 9, -8)]
    before = world.story
    for i in range(40):
        start = (NOW - dt.timedelta(seconds=rnd.randrange(20 * 86400) + 40000)).astimezone(rnd.choice(zones))
        world.log._insert(Entry(f"{seed}-{i}", "a", None, start, rnd.choice((60, 1500, 5400, 20000))))
        after = world.story
        assert after.hours >= before.hours and after.place >= before.place and after.goals >= before.goals
        before = after


def test_sync_brings_the_same_story_to_both(tmp_path):
    from sync_world import HOUR, World as Computers, meet
    w = Computers(tmp_path)
    a, b = w.computer("a"), w.computer("b", tz=9 * HOUR)
    places = []
    for turn in range(6):
        for pc in (a, b):                                       # both at the same time, too
            focus = Focus(pc.store, pc.log)
            focus.start("a", 50)
            for _ in range(50):
                w.t += 60
                focus.tick()
            assert focus.view().state == "break"
        before = [story(pc.store, pc.log).hours for pc in (a, b)]
        meet(a, b)
        now = [story(pc.store, pc.log) for pc in (a, b)]
        assert now[0] == now[1] and all(n.hours >= h for n, h in zip(now, before))
        places.append(now[0].place)
    assert places == sorted(places) and now[0].hours == pytest.approx(10) and places[-1] == 5


def test_five_years_of_entries_are_counted_quickly(world):
    import time
    world.log.entries = [Entry(str(i), f"t{i % 9}", None, NOW - dt.timedelta(hours=2 * i + 2), 3000)
                         for i in range(20_000)]
    began = time.process_time()
    world.progress, world.story
    assert time.process_time() - began < 3
