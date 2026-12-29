"""The animated pictures behind the card, and how a UI drives them. No GTK, no Qt.

A theme names its scene (themes.THEMES[key]["scene"]); SCENES maps that name
to the class, so a new theme with a new scene needs no change in the UI.

The host: what the UI gives a scene
    host.look()         the current look.Look (theme palette, px, anim, ...)
    host.size()         (width, height) of the card, in screen pixels
    host.horizon()      y of the horizon (where the picture strip ends)
    host.ring_center()  (x, y) of the progress ring, for effects that start there
    host.now()          a monotonic clock, in seconds

The scene: what the UI calls
    Scene(host)         made once per window; it keeps its state across settings changes
    scene.progress      (done, total) today; the UI sets it
    scene.start()       the scene is shown and animations are on
    scene.stop()        hidden, or animations off: it wants no more frames
    scene.interval()    milliseconds until the next frame, or None for no timer.
                        The UI asks after start(), after every tick() and after
                        every event, and moves its timer when the answer changes.
    scene.tick()        advance one frame; True if the card needs a redraw
    scene.draw(cr)      paint the whole card background
    scene.noticed()     the pointer came over the card: somebody is looking. A scene
                        rests (interval() is None) REST_AFTER seconds after that,
                        so a widget behind other windows costs nothing
    scene.arrive()      events: the theme was just picked,
    scene.task_done()     a task was finished,
    scene.day_done()      the last task of the day was finished

A scene never starts a timer or asks for a redraw itself: the UI owns both
(GLib.timeout_add and queue_draw in GTK, a QTimer and update() in Qt). With
animations off the UI never calls start(), so no timer runs at all.

Drawing: draw(cr) may only use the calls in DRAW_CALLS, all from cairo's
Context. A UI that is not cairo (QPainter) implements just these.
tests/test_scenes.py draws every scene through a context that has nothing else.
draw() paints the whole picture every time. The Qt UI finds out by itself which
part of it changed and repaints only that (day/repaint.py).
"""
from desert import DesertScene
from nightshift import NightScene

DRAW_CALLS = ("rectangle", "fill", "set_source_rgb", "set_source_rgba",
              "save", "restore", "paint", "clip")

SCENES = {
    "desert": DesertScene,
    "nightshift": NightScene,
}
