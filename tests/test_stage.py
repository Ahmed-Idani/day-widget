"""What holds for every scene of the timer page (src/parasang/scenes/stage.py), whatever its theme:
which calls it draws with, when it wants frames, its events, odd input, places and contrast.
What only one theme has is in test_journey.py, test_sea.py and so on. No toolkit, no display."""
import os
import random
import re
import sys
from dataclasses import replace

import pytest

ROOT = os.path.join(os.path.dirname(__file__), "..")
sys.path.insert(0, os.path.join(ROOT, "src"))
from parasang.art.repaint import Recording, changed  # noqa: E402
from parasang.art import pixel  # noqa: E402
from parasang.scenes import digits  # noqa: E402
from parasang.scenes.cells import Sheet, rects  # noqa: E402
from parasang.scenes.hours import STEPS, contrast, luminance, step_of  # noqa: E402
from parasang.scenes.pen import TALL, WIDE  # noqa: E402
from parasang.scenes.stage import (BUSY_MS, GOAL_S, RARE_S, REST_AFTER, STATES, Moment,  # noqa: E402
                              Stage)
from scene_pictures import THEMES, Host, picture, pictures  # noqa: E402
from only_draw_calls import OnlyDrawCalls  # noqa: E402

NOW = Moment("24:13", "Thesis", "running", 0.4, 18.75, 7)
CARD, LOW = (330, 400), (352, 64)
SIZES = [(296, 360), CARD, (380, 460), (540, 636), (540, 1170), (900, 300), (200, 160), (120, 90)]
ODD_SIZES = [(0, 0), (1, 1), (3, 200), (17, 9), (40, 30), (2000, 20), (30, 2000), (3000, 2000)]
SCENES = {f"{theme}-{kind}": (what[i], (CARD, LOW)[i]) for theme, what in THEMES.items()
          for i, kind in enumerate(("card", "mini"))}

every_theme = pytest.mark.parametrize("theme", list(THEMES))
every_scene = pytest.mark.parametrize("which", list(SCENES))


def made(make, moment=NOW, size=CARD, anim=True):
    host = Host(size, anim)
    scene = make(host)
    if anim:                                # as the UI does: animations off, no start()
        scene.start()
    scene.show(moment)
    return scene, host


def card(theme, moment=NOW, size=CARD, anim=True):
    return made(THEMES[theme][0], moment, size, anim)


def drawing(scene):
    cr = Recording()
    scene.draw(cr)
    return [(s.kind, s.colour, tuple(s.rects)) for s in cr.steps]


def layout(scene):
    """Where the scene puts things now."""
    return sys.modules[type(scene).__module__].Layout(*scene._grid(), scene.moment)


# ───────────────────────── the contract ─────────────────────────

@every_scene
@pytest.mark.parametrize("anim", [True, False])
@pytest.mark.parametrize("state", STATES)
def test_only_the_allowed_calls_in_whole_pixels(which, state, anim):
    make, size = SCENES[which]
    for event in ("goal_reached", "rare"):
        scene, host = made(make, replace(NOW, state=state, hour=23), size, anim)
        if anim:
            assert getattr(scene, event)()
        for _ in range(12):
            cr = OnlyDrawCalls()
            scene.draw(cr)
            assert cr.depth == 0 and {"fill", "paint", "clip"} <= set(cr.calls)
            host.t += 0.7
            scene.tick()
        host.t -= 5
        s = scene._grid()[2]
        for _kind, colour, cells in [step for step in drawing(scene) if step[0] == "fill"]:
            assert all(0 <= v <= 1 for v in colour)
            for x, y, w, h in cells:
                assert all(isinstance(v, int) and v % s == 0 for v in (x, y, w, h))
                assert x >= 0 and y >= 0 and w > 0 and h > 0
                assert x < size[0] and y < size[1]


@every_scene
def test_it_has_what_a_ui_calls_on_every_scene(which):
    scene, _host = made(SCENES[which][0], size=SCENES[which][1])
    assert isinstance(scene, Stage) and scene.progress == (0, 0)
    for event in (scene.arrive, scene.noticed, scene.task_done, scene.day_done):
        event()
    scene.stop()
    assert scene.interval() is None


@every_scene
@pytest.mark.parametrize("state", STATES)
def test_the_same_input_is_the_same_picture(which, state):
    make, size = SCENES[which]
    moment = replace(NOW, state=state)
    one, other = made(make, moment, size)[0], made(make, moment, size)[0]
    other.show(Moment("1:00:00", "Something else", "break", 1, 3, 12))   # it leaves no trace
    other.draw(Recording())
    other.show(moment)
    assert drawing(one) == drawing(one) == drawing(other)


@every_scene
def test_what_was_shown_before_leaves_no_trace(which):
    """Parts of the picture are kept from frame to frame. A used scene draws what a new one does."""
    make, size = SCENES[which]
    rnd = random.Random(3)
    used, _host = made(make, size=size, anim=False)
    for _ in range(60):
        moment = Moment(rnd.choice(["%d:%02d", "1:%02d:%02d"]) % (rnd.randrange(60),
                                                                  rnd.randrange(60)),
                        rnd.choice(["Thesis", "A", "x" * 40, ""]), rnd.choice(STATES),
                        rnd.random(), rnd.choice([1, 6.5, 12, 19]), rnd.choice([None, 3, 7]),
                        rnd.choice([None, 80]))
        used.show(moment)
        assert drawing(used) == drawing(made(make, moment, size, anim=False)[0]), moment


@every_scene
def test_frames_and_events_leave_no_trace(which):
    """The same with things that move: a scene that ran for a while and one that did not."""
    make, size = SCENES[which]
    rnd = random.Random(5)
    used, host = made(make, size=size)
    for _ in range(40):
        moment = replace(NOW, state=rnd.choice(STATES), hour=rnd.choice([1, 12, 19]),
                         time=f"24:{rnd.randrange(60):02}", progress=rnd.random())
        host.t += rnd.choice([0.34, 1, 20])
        used.show(moment)
        event = rnd.choice([None, "goal_reached", "rare"])
        if event:
            getattr(used, event)()
        host.t += rnd.choice([0.2, 2.9])
        fresh, other = made(make, moment, size)
        other.t, fresh.seen, fresh.event = host.t, used.seen, used.event
        assert drawing(used) == drawing(fresh), (moment, event)


@every_theme
def test_show_says_if_the_picture_is_another_one(theme):
    scene, _host = card(theme)
    assert scene.show(NOW) is False
    assert scene.show(replace(NOW, time="24:12")) is True
    assert scene.show(replace(NOW, time="24:12", hour=NOW.hour + 0.001)) is False   # same step


@every_theme
def test_a_new_second_changes_little(theme):
    scene, _host = card(theme)
    before, after = Recording(), Recording()
    scene.draw(before)
    scene.show(replace(NOW, time="24:12"))
    scene.draw(after)
    found = changed(before, after)
    assert found
    assert sum(w * h for _x, _y, w, h in found) < 0.2 * CARD[0] * CARD[1]


@every_theme
@pytest.mark.parametrize("state", STATES)
def test_a_picture_is_not_too_much_work(theme, state):
    """Every rectangle is a call. More of them than this and a frame gets slow."""
    for hour in (6.5, 12, 18.75, 23):
        steps = drawing(card(theme, replace(NOW, state=state, hour=hour))[0])
        assert sum(len(cells) for _k, _c, cells in steps) < 17000, hour


# ───────────────────────── frames ─────────────────────────

@every_scene
def test_frames_only_while_something_moves(which):
    make, size = SCENES[which]
    for state in STATES:
        scene, _host = made(make, replace(NOW, state=state), size)
        if state in ("running", "break", "rest"):
            assert scene.interval() >= 250, state           # a few frames a second
        else:
            assert scene.interval() is None, state


@every_theme
@pytest.mark.parametrize("state", STATES)
def test_animations_off_is_a_complete_still_picture(theme, state):
    scene, host = card(theme, replace(NOW, state=state, hour=23), anim=False)
    assert scene.interval() is None
    scene.start()                                           # even if somebody starts it
    assert scene.interval() is None
    still = drawing(scene)
    host.t += 5
    assert drawing(scene) == still
    assert not scene.goal_reached() and not scene.rare()
    assert drawing(scene) == still
    assert len(still) > 45                                  # sky, digits, people: all there


@every_theme
def test_nobody_looks_so_it_rests(theme):
    scene, host = card(theme)
    host.t += REST_AFTER - 1
    scene.tick()
    assert scene.interval() is not None
    host.t += 2
    assert scene.tick() is True                             # one last frame: they stand still
    assert scene.interval() is None and scene.tick() is False
    still = drawing(scene)
    host.t += 0.4
    assert drawing(scene) == still
    assert scene.show(replace(NOW, time="24:12"))           # the time goes on
    scene.noticed()
    assert scene.interval() is not None


@every_theme
def test_the_same_moment_is_no_new_frame(theme):
    scene, host = card(theme)
    scene.tick()
    assert scene.tick() is False
    host.t += 0.4
    assert scene.tick() is True


# ───────────────────────── events ─────────────────────────

@every_scene
@pytest.mark.parametrize("event, long", [("goal_reached", GOAL_S), ("rare", RARE_S)])
def test_an_event_plays_once_and_ends(which, event, long):
    make, size = SCENES[which]
    scene, host = made(make, replace(NOW, state="paused", hour=23), size)
    before = drawing(scene)
    assert getattr(scene, event)() is True
    assert getattr(scene, event)() is False                 # it plays already
    assert scene.interval() == BUSY_MS
    host.t += long / 2
    assert scene.tick() is True
    if which.endswith("card"):
        assert drawing(scene) != before
    host.t += long / 2 + 0.1
    scene.tick()
    assert drawing(scene) == before and scene.interval() is None
    assert long <= 8


@every_theme
@pytest.mark.parametrize("event", ["goal_reached", "rare"])
def test_an_event_can_be_skipped(theme, event):
    scene, host = card(theme, replace(NOW, state="paused", hour=23))
    before = drawing(scene)
    getattr(scene, event)()
    host.t += 2
    assert scene.skip() is True and scene.skip() is False
    assert drawing(scene) == before and scene.interval() is None


# ───────────────────────── odd input ─────────────────────────

ODD = [dict(progress=v) for v in (-3, 7, float("nan"), float("inf"), "x", None, 10 ** 400)] + \
      [dict(hour=v) for v in (-1, 24, 1e9, float("nan"), None, "noon")] + \
      [dict(time=v) for v in ("", None, ":", "::::", "abc", "-3:20", "1234:59:59", "9" * 60, 7,
                              "0:00", "٣:٤٥")] + \
      [dict(name=v) for v in (None, "", "x" * 500, "日本語", "صلاة", "a\nb\tc", "👩‍💻", 5, "\0")] + \
      [dict(state=v) for v in ("", None, "flying", 3)] + \
      [dict(foot=v) for v in (0, -5, 10 ** 6, float("nan"), "x")]


@every_scene
@pytest.mark.parametrize("odd", ODD, ids=lambda o: "%s=%.12r" % next(iter(o.items())))
def test_odd_values_are_repaired(which, odd):
    make, size = SCENES[which]
    for state in ("running", "done"):
        scene, _host = made(make, replace(replace(NOW, state=state), **odd), size)
        assert len(drawing(scene)) > 20


@every_scene
@pytest.mark.parametrize("state", STATES)
@pytest.mark.parametrize("size", ODD_SIZES, ids=str)
def test_tiny_and_huge_sizes(which, size, state):
    scene, host = made(SCENES[which][0], replace(NOW, state=state, hour=23), size)
    for event in (scene.goal_reached, scene.rare):
        event()
        host.t += 3
        drawing(scene)
        scene.skip()
    drawing(scene)


# ───────────────────────── the places ─────────────────────────

@every_theme
@pytest.mark.parametrize("place", ["", "nowhere", 0, 21, -1, 1.5, True, None, [], "tisarahla\0"])
def test_an_unknown_place_is_no_place(theme, place):
    assert THEMES[theme][0].place_number(place) is None
    scene, _host = card(theme, replace(NOW, place=place))
    assert drawing(scene) == drawing(card(theme, replace(NOW, place=None))[0])


@every_theme
def test_the_places_are_those_of_the_story(theme):
    """The tables in docs/design/story*.md, those that are there."""
    name = "story.md" if theme == "desert" else f"story-{theme}.md"
    path = os.path.join(ROOT, "docs", "design", name)
    if not os.path.exists(path):
        pytest.skip(f"{name} is not here yet")
    with open(path, encoding="utf-8") as f:
        names = re.findall(r"^\| (\d+) \| \d+ \| ([^|]+) \|", f.read(), re.M)
    assert len(names) == 20
    for number, name in names:
        assert THEMES[theme][0].place_number(name) == int(number), name


@every_theme
def test_every_place_looks_different_and_stays_in_its_box(theme):
    scene = THEMES[theme][0]
    places, seen = sys.modules[scene.__module__].PLACES, set()
    assert len(places.all) == len({name for name, _draw in places.all}) == 20
    for place, (name, _draw) in enumerate(places.all, 1):
        assert places.number(name.upper()) == places.number(place) == place
        sheet = Sheet(80, 80, 1)
        places.draw(sheet, scene.colours(step_of(12)), place, 25, 60)
        cells = [r for _c, rs in sheet.close().steps for r in rs]
        assert min(y for _x, y, _w, _h in cells) >= 61 - TALL - 2, name     # under the digits
        assert max(x + w for x, _y, w, _h in cells) <= 25 + WIDE + 1, name
        assert min(x for x, _y, _w, _h in cells) >= 25 - 6, name
        assert sum(w * h for _x, _y, w, h in cells) > 60, name
        seen.add(tuple(cells))
    assert len(seen) == 20


# ───────────────────────── the digits ─────────────────────────

@every_theme
@pytest.mark.parametrize("size", SIZES, ids=str)
@pytest.mark.parametrize("text", ["4:38", "24:13", "1:24:13", "100:00:00"])
def test_the_time_fits_and_is_big(theme, size, text):
    for state in STATES[:-1]:
        scene, _host = card(theme, replace(NOW, time=text, state=state), size)
        w, h, s = scene._grid()
        lay = layout(scene)
        assert lay.x >= 0 and lay.x + lay.wide <= w
        assert lay.top > 0 and lay.bottom <= h
        if len(text) < 6 and size[1] >= size[0]:
            assert digits.width("00:00", lay.k) >= 0.7 * w
        assert 5 * lay.k * s >= 0.1 * min(size), "too small to read"


@every_theme
def test_ten_minutes_left_does_not_change_the_size(theme):
    assert layout(card(theme, replace(NOW, time="10:00"))[0]).k == \
        layout(card(theme, replace(NOW, time="9:59"))[0]).k


def bits(mask, w):
    return [(x + i, y + j) for x, y, wide, high in rects(mask, w + 500) for i in range(wide)
            for j in range(high)]


def pixels(bitmap, places):
    return sorted(luminance([v / 255 for v in bitmap.pixel(*p)]) + 0.05 for p in places)


def time_contrast(theme, m, size):
    """(the lit line against its wall, the whole digit against what is around it), measured
    on real pixels: 1 is the same, 21 is black on white. Big letters need 3."""
    bitmap = picture(m, size, anim=False, make=THEMES[theme][0])
    lay = layout(card(theme, m, size, anim=False)[0])
    walls, lane = digits.shapes(lay.h, m.time, lay.x, lay.top, lay.k)
    lane, walls = bits(lane, lay.w), set(bits(walls, lay.w))
    k = lay.k
    near = {(x + dx, y + dy) for x, y in walls for dx, dy in ((-k, 0), (k, 0), (0, -k), (0, k))
            if 0 <= x + dx < size[0] and lay.top - 2 <= y + dy < lay.bottom} - walls
    near = {(x, y) for x, y in near if not any((x - i, y + j) in walls for i in range(
        digits.gap(k) + 1) for j in range(-digits.gap(k), 1))}              # not its own depth
    line, wall, sky = (pixels(bitmap, q) for q in (lane, walls - set(lane), near))
    solid = pixels(bitmap, walls)

    def mean(v):
        return sum(v) / len(v)

    def ratio(a, b):
        return max(a / b, b / a)
    return ratio(mean(line), mean(wall)), ratio(mean(solid), sky[len(sky) // 2])


@every_theme
@pytest.mark.parametrize("state", STATES[:-1])
@pytest.mark.parametrize("size", [(180, 212), (120, 90)], ids=str)
def test_the_time_can_be_read_at_every_hour(theme, size, state):
    """Either the line in the digits shines, or the digits are dark on a bright sky."""
    for hour in range(24):
        found = time_contrast(theme, replace(NOW, state=state, hour=hour + 0.5), size)
        assert max(found) >= 3, (hour, found)
        if THEMES[theme][0].whole:                      # the digits themselves shine, always
            assert found[1] >= 4.5, (hour, found)
        elif state in ("running", "break"):
            assert found[0] >= 3, (hour, found)


@every_theme
def test_the_name_stands_out_at_every_hour(theme):
    for step in range(STEPS):
        c = THEMES[theme][0].colours(step)
        assert contrast(c.ink, c.shadow) >= 6, step


@every_theme
def test_the_mini_time_stands_out_at_every_hour(theme):
    for hour in range(0, 24, 3):
        for state in ("running", "break"):
            m = replace(NOW, state=state, hour=hour + 0.5)
            bitmap = picture(m, (176, 32), make=THEMES[theme][1])
            area = pixels(bitmap, [(x, y) for x in range(84, 140) for y in range(3, 28)])
            assert max(area) / area[len(area) // 2] >= 4.5, hour


# ───────────────────────── sun and moon ─────────────────────────

@every_theme
@pytest.mark.parametrize("size", [(296, 360), CARD, (540, 1170), (900, 300)], ids=str)
def test_sun_and_moon_go_from_left_to_right_and_keep_away_from_the_name(theme, size):
    """As seen from the northern half of the earth, looking south."""
    scene = THEMES[theme][0]
    for what, long in (("sun_at", 0.075), ("moon_at", 0.058)):
        steps = [s for s in range(STEPS) if getattr(scene.colours(s), what) is not None]
        steps.sort(key=lambda s: getattr(scene.colours(s), what))       # from rising to setting
        if not steps:                                   # never seen: it rains all day
            assert theme == "nightrain"
            continue
        assert len(steps) > 100
        way = []
        for step in steps:
            lay = layout(card(theme, replace(NOW, hour=step / 12), size)[0])
            x, y, r = lay.in_the_sky(getattr(scene.colours(step), what), long)
            way.append(x)
            if lay.name:
                half = pixel.text_size(lay.name, lay.name_k)[0] / 2 + 2
                dx = max(0, abs(x - lay.w / 2) - half)
                dy = max(0, lay.name_y - y, y - lay.name_y - lay.name_h)
                assert max(dx, dy) >= r + 1, (what, step)
        assert way == sorted(way) and way[-1] - way[0] > 0.5 * lay.w, what


@every_theme
def test_the_sky_changes_gently(theme):
    colours = THEMES[theme][0].colours

    def flat(v):
        if isinstance(v, (int, float)):
            return [v]
        return [x for part in v for x in flat(part)] if isinstance(v, (list, tuple)) else []

    def all_colours(step):
        c = vars(colours(step % STEPS))
        return [x for key in sorted(c) if key not in ("hour", "sun_at", "moon_at", "spots", "dark", "light")
                for x in flat(c[key])]
    for step in range(STEPS):
        a, b = all_colours(step), all_colours(step + 1)
        assert len(a) == len(b) > 30
        assert max(abs(p - q) for p, q in zip(a, b)) < 0.08, step


# ───────────────────────── the mini mode and the pictures ─────────────────────────

@every_theme
def test_the_button_of_the_mini_mode_is_in_the_window(theme):
    for size in (LOW, (264, 48), (176, 32), (528, 96), (90, 30), (1, 1)):
        x, y, w, h = made(THEMES[theme][1], size=size)[0].button()
        assert 0 <= x and 0 <= y and w > 0 and h > 0
        if size[0] >= 90:
            assert x + w <= size[0] and y + h <= size[1]


@every_theme
@pytest.mark.parametrize("name", ["focus", "start", "break", "done", "mini", "goal", "rare"])
def test_the_pictures_can_be_made(theme, name):
    bitmap = picture(**pictures(theme)[name])
    assert len({bitmap.pixel(x, y) for x in range(0, bitmap.w, 3)
                for y in range(0, bitmap.h, 3)}) > 40


@every_theme
def test_the_names_are_our_own(theme):
    """No names of people, films or books in what people can see."""
    names = [name for name, _draw in sys.modules[THEMES[theme][0].__module__].PLACES.all]
    assert all(re.fullmatch(r"[a-z' ]{3,24}", name) for name in names), names
