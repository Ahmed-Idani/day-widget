"""What the focus sessions add up to: today, the week, the daily goal and the story. No UI.

Everything is counted from the time entries each time, nothing is added up in a file, so it
is the same on all computers in sync and right after an entry is corrected.

The story (docs/design/story.md)
    - The place comes from all hours ever, each minute once. Sync can only add minutes, so the
      caravan never goes back by it. A day without focus costs nothing.
    - Whoever deletes an entry, or makes it shorter, has fewer hours, and the caravan stands
      where those hours lead. Keeping the place would need a second, hidden sum that nobody
      could check. It is never explained as a loss: the page simply shows the place.
    - A goal is reached if the day had as many minutes as its goal was then (Store.goal_on), so
      a higher goal takes nothing away. Days are cut at the midnight of the place where the
      entry was made: a journey to another time zone, or another computer, moves no minute to
      another day.
    - Each seventh reached goal is one rare event. How many were shown is written down, so none
      comes twice, and one that sync brings is shown, too.
"""
import datetime as dt
from collections import defaultdict
from dataclasses import dataclass

from day import analytics as an
from day.tracking import tz_of

GOALS_PER_RARE = 7

# (hours, name, line in Day): the desert, as in docs/design/story.md
PLACES = (
    (0, "Sijilmasa",
     "The last town before the sand. We buy camels, and food for four months."),
    (1, "The Open Sand",
     "No road here. The wind takes a hill and puts it somewhere else."),
    (3, "Taghaza",
     "A town built of salt, even the mosque. The roofs are camel skins."),
    (5, "The Salt Mine",
     "The people who cut the salt are not free. I can leave. They cannot."),
    (8, "The Rain Pools",
     "Ten nights without a well. But it rained, and we find water everywhere."),
    (11, "The Lost Man",
     "One of us went away and never came back. Now we stay together."),
    (14, "Tisarahla",
     "Water under the sand. We rest three days and mend our waterskins."),
    (18, "The Messenger",
     "One man rides ahead, alone, to say we are coming. Everything depends on him."),
    (22, "The Guide",
     "Our guide can hardly see. Nobody knows this road better."),
    (26, "The Fires",
     "The seventh night. Fires in the dark! They came to meet us."),
    (30, "Walata",
     "Two months of sand are over. Watermelons grow in the shade of small palms."),
    (35, "The Great Trees",
     "One tree, and our whole caravan rests in its shade."),
    (40, "The Weaver",
     "I look into a hollow tree. A man sits inside, making cloth."),
    (45, "The Great River",
     "That little boat by the river bank is moving. It is a crocodile."),
    (50, "The King's Poets",
     "The king's poets come in, dressed as birds."),
    (56, "The Gift",
     "I hoped for gold. I got three breads, beef and sour milk. I laughed."),
    (62, "The Moonlit River",
     "Moonlight. Sixteen huge animals. Elephants? No. They walk into the river."),
    (68, "Timbuktu",
     "From here I travel by boat, cut out of one single tree."),
    (74, "Takedda",
     "A letter from the Sultan, far away in Fez: come home."),
    (80, "Fez",
     "Snow in the mountains, then home. I tell my story, and somebody writes it."),
)


@dataclass(frozen=True)
class Share:
    title: str
    secs: int
    frac: float                    # of all the time, 0..1


@dataclass(frozen=True)
class FocusDay:
    day: dt.date
    label: str                     # "T"
    secs: int
    reached: bool                  # the goal of that day: a flag on the tower


@dataclass(frozen=True)
class Progress:
    today: int                     # seconds
    goal: int                      # seconds wanted today
    frac: float                    # 0..1
    reached: bool                  # today's goal
    week: int                      # seconds in the seven days
    days: tuple                    # seven FocusDay, today is the last
    shares: tuple                  # Share of the seven days, the longest first


@dataclass(frozen=True)
class Story:
    place: int                     # 1..20
    name: str
    line: str
    hours: float
    next_at: int                   # hours of the next place, 0 at the end of the journey
    frac: float                    # of the way to it, 0..1
    goals: int                     # days whose goal was reached
    rare: bool                     # the rare event is due: show it, then call rare_shown()


def short(secs):
    """The big letters of a page: '45M', '4H', '3H 20'."""
    minutes = int(max(0, secs)) // 60
    if minutes < 60:
        return f"{minutes}M"
    return f"{minutes // 60}H" + (f" {minutes % 60:02d}" if minutes % 60 else "")


def once(entries):
    """The entries without the time that another one, which began earlier, has already: so the
    sum of the names is the total."""
    out, end = [], None
    for e in sorted(entries, key=lambda e: (e.start, e.id)):
        start = e.start if end is None or e.start >= end else end
        secs = int((e.end - start).total_seconds())
        if secs > 0:
            out.append(e._replace(start=start, secs=secs))
        end = e.end if end is None else max(end, e.end)
    return out


def progress(store, log):
    """Today and the seven days that end today, in the time zone of the settings."""
    today = store.clock()
    first = today - dt.timedelta(days=6)
    parts = an.between(an.pieces(once(log.everything()), tz_of(store)), first, today)
    days = tuple(FocusDay(d, f"{d:%a}"[0], int(secs), secs >= 60 * store.goal_on(d))
                 for d, secs in an.per_day(parts, first, today))
    whole, now, goal = an.total(parts), days[-1], 60 * store.goal
    return Progress(now.secs, goal, min(1.0, now.secs / goal), now.reached, int(whole), days,
                    tuple(Share(name, int(secs), secs / whole) for name, secs in an.per_name(parts)))


def covered(spans):
    """Seconds in these (start, end), each moment once."""
    secs, last = 0.0, None
    for start, end in sorted(spans):
        start = start if last is None else max(start, last)
        if end > start:
            secs, last = secs + (end - start).total_seconds(), end
    return secs


def days_where_made(entries):
    """{day: seconds}: each minute once per day, cut at the midnights of the entry's own offset."""
    spans = defaultdict(list)
    for e in entries:
        start = e.start.astimezone(dt.timezone(e.start.utcoffset()))
        end = start + dt.timedelta(seconds=e.secs)
        while start < end:
            day = start.date()
            stop = min(end, dt.datetime.combine(day + dt.timedelta(days=1), dt.time(), start.tzinfo))
            spans[day].append((start, stop))
            start = stop
    return {day: covered(parts) for day, parts in spans.items()}


def story(store, log):
    """Where the caravan is. Reads every entry: call it when a minute has passed, not every frame."""
    entries = log.everything()
    hours = covered((e.start, e.end) for e in entries) / 3600
    place = max(i for i, p in enumerate(PLACES) if p[0] <= hours)
    at, name, line = PLACES[place]
    then = PLACES[place + 1][0] if place + 1 < len(PLACES) else 0
    goals = sum(secs >= 60 * store.goal_on(day) for day, secs in days_where_made(entries).items())
    return Story(place + 1, name, line, hours, then, (hours - at) / (then - at) if then else 1.0,
                 goals, goals // GOALS_PER_RARE > store.data.get("rare", 0))


def rare_shown(store, log):
    """The rare event was seen. The next one comes with seven more goals."""
    store.note_rare(story(store, log).goals // GOALS_PER_RARE)
