"""day/repaint.py: which rectangles differ between two frames (no Qt, no display).

tests/test_qt_repaint.py checks the same thing on real pixels.
"""
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import pixel  # noqa: E402
from day.repaint import Recording, changed  # noqa: E402
from day.scenes.cells import Sheet  # noqa: E402
from day.scenes.stage import put  # noqa: E402
from scenes import DRAW_CALLS, SCENES  # noqa: E402
from test_scenes import Host  # noqa: E402

RED, BLUE = (1, 0, 0, 1), (0, 0, 1, 1)


def drawing(*fills, clip=(0, 0, 90, 90)):
    """A recording: a clip, a background and the fills [(colour, rects)]."""
    cr = Recording()
    cr.save()
    cr.rectangle(*clip)
    cr.clip()
    cr.set_source_rgb(0, 0, 0)
    cr.paint()
    for colour, rects in fills:
        cr.set_source_rgba(*colour)
        for r in rects:
            cr.rectangle(*r)
        cr.fill()
    cr.restore()
    return cr


def test_the_recording_offers_exactly_the_draw_calls():
    own = {n for n in vars(Recording) if not n.startswith("_")}
    assert own == {*DRAW_CALLS, "again"}            # again(): a kept Sheet, all at once


def test_a_kept_sheet_is_the_same_as_its_calls():
    class Canvas(Recording):
        """One that knows only the calls."""
        again = property()                          # hasattr() says no

    def picture(kind, colour):
        sheet = Sheet(20, 20, 2)
        sheet.rect(1, 1, 5, 5, colour)
        sheet.rect(3, 3, 9, 2, (0, 1, 0), 0.5)
        cr = kind()
        for _ in range(2):
            put(cr, sheet if cr.steps else sheet.close())
        return cr
    for colour in ((1, 0, 0), (0, 0, 1)):
        a, b = picture(Recording, colour), picture(Canvas, colour)
        assert [(x.kind, x.colour, x.rects) for x in a.steps] == [(x.kind, x.colour, x.rects) for x in b.steps]
        assert a.steps[0] is a.steps[2] and changed(a, a) == set()
    assert changed(picture(Recording, (1, 0, 0)), picture(Recording, (0, 0, 1))) \
        == changed(picture(Canvas, (1, 0, 0)), picture(Canvas, (0, 0, 1))) != set()


def test_restore_brings_the_colour_back():
    cr = Recording()
    cr.set_source_rgb(1, 0, 0)
    cr.save()
    cr.set_source_rgb(0, 0, 1)
    cr.restore()
    cr.rectangle(0, 0, 1, 1)
    cr.fill()
    assert cr.steps[-1].colour == RED


def test_filling_nothing_is_no_step():
    cr = Recording()
    cr.fill()
    assert cr.steps == []


def test_the_same_picture_changes_nothing():
    a = drawing((RED, [(0, 0, 3, 3)]))
    assert changed(a, drawing((RED, [(0, 0, 3, 3)]))) == set()


def test_a_moved_cell_repaints_where_it_was_and_where_it_is():
    a = drawing((RED, [(0, 0, 3, 3), (30, 0, 3, 3)]))
    b = drawing((RED, [(0, 0, 3, 3), (33, 0, 3, 3)]))
    assert changed(a, b) == {(30, 0, 3, 3), (33, 0, 3, 3)}


def test_a_new_colour_repaints_the_step():
    a = drawing((RED, [(0, 0, 3, 3)]), (RED, [(9, 9, 3, 3)]))
    b = drawing((RED, [(0, 0, 3, 3)]), (BLUE, [(9, 9, 3, 3)]))
    assert changed(a, b) == {(9, 9, 3, 3)}


def test_something_new_between_two_layers():
    below, above = (RED, [(0, 0, 9, 9)]), (BLUE, [(3, 3, 9, 9)])
    worm = ((0, 1, 0, 1), [(6, 0, 3, 3)])
    assert changed(drawing(below, above), drawing(below, worm, above)) == {(6, 0, 3, 3)}
    assert changed(drawing(below, worm, above), drawing(below, above)) == {(6, 0, 3, 3)}


def test_two_layers_that_swap_repaint_both():
    a, b = (RED, [(0, 0, 9, 9)]), (BLUE, [(3, 3, 9, 9)])
    assert changed(drawing(a, b), drawing(b, a)) == {(0, 0, 9, 9), (3, 3, 9, 9)}


def test_another_clip_or_background_repaints_everything():
    assert changed(drawing(), drawing(clip=(0, 0, 90, 60))) is None
    a, b = Recording(), Recording()
    a.paint()
    b.set_source_rgb(1, 1, 1)
    b.paint()
    assert changed(a, b) is None


def test_many_cells_side_by_side_become_one_box():
    cells = [(x, y, 3, 3) for x in range(30, 45, 3) for y in range(30, 45, 3)]
    assert changed(drawing(), drawing((RED, cells))) == {(30, 30, 15, 15)}
    apart = [(x * 9, x * 9, 3, 3) for x in range(10)]       # as the drifting sand
    assert changed(drawing(), drawing((RED, apart))) == set(apart)


def test_what_the_ui_made_from_a_step_is_kept_while_its_rectangles_stay():
    a = drawing((RED, [(0, 0, 3, 3)]), (RED, [(9, 9, 3, 3)]))
    kept, gone = (s for s in a.steps if s.kind == "fill")
    kept.made, gone.made = "kept", "gone"
    b = drawing((BLUE, [(0, 0, 3, 3)]), (RED, [(12, 9, 3, 3)]))
    changed(a, b)
    assert [s.made for s in b.steps if s.kind == "fill"] == ["kept", None]


@pytest.mark.parametrize("name", list(SCENES))
def test_a_calm_frame_changes_little(name):
    """The reason for all this: at rest pace nearly the whole card stays as it is."""
    host = Host(name)
    scene = SCENES[name](host)
    scene.progress = (1, 3)
    scene.start()
    W, H = host.size()
    before = None
    for _ in range(40):
        host.t += 0.25
        scene.tick()
        now = Recording()
        scene.draw(now)
        if before is not None:
            rects = changed(before, now)
            assert rects is not None
            assert sum(w * h for _x, _y, w, h in rects) < 0.1 * W * H
        before = now


def cells(rects, s):
    """The cells of size s that the rectangles cover."""
    return {(x + i, y + j) for x, y, w, h in rects for i in range(0, w, s) for j in range(0, h, s)}


@pytest.mark.parametrize("s", [2, 3, 4])
def test_joined_cells_cover_the_same_pixels(s):
    """disc(), draw_text() and the dunes join neighbours, so there is less to paint."""
    for r in (4, 7.3, 11, 12.65):
        cr = Recording()
        pixel.disc(cr, 41.7, 39.2, r, s)
        cr.fill()
        rects = cr.steps[0].rects
        assert cells(rects, s) == set(pixel.disc_cells(41.7, 39.2, r, s))
        assert len(rects) == len({y for _x, y, _w, _h in rects})
    text = "16 DECEMBER"
    assert {(c + i, r) for c, r, n in pixel.runs(pixel.text_cells(text)) for i in range(n)} \
        == set(pixel.text_cells(text))
    for t in (0.0, 3.7, 1234.5):
        steps = pixel.dune_steps(330, s, t, 100, 9, seed=1.3)
        line = [y for _x, y, w in steps for _ in range(0, w, s)]
        assert line == [pixel.snap(pixel.dune_y(x, t, 100, 9, seed=1.3), s)
                        for x in range(0, 330 + s, s)]
