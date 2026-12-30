"""What the timer page shows and does (src/parasang/pages/desk.py). No screen."""
import json
import os

import pytest

from computer import Computer
from parasang.pages.desk import ASK, DAMAGED, MOVED


@pytest.fixture
def pc(tmp_path):
    return Computer(tmp_path)


def test_a_first_start(pc):
    v = pc.view
    assert (v.main, v.stop, v.names, v.lengths, v.note, v.name) == ("start", "", (), (), None, "")
    assert (v.moment.time, v.moment.state, v.moment.name) == ("0:00", "idle", ASK) and v.naming


def test_it_counts_up(pc):
    pc.do("main")
    assert pc.wait(3 * 3600) == ["goal"] and pc.view.moment.time == "3:00:00"      # no end, no break
    assert pc.view.moment.state == "running"


def test_a_name_before_the_start(pc):
    assert pc.do("rename", "  Thesis ") and (pc.view.name, pc.view.moment.name) == ("Thesis", "Thesis")
    assert pc.log.entries == [] and pc.view.main == "start"
    pc.do("rename", "")
    assert (pc.view.name, pc.view.moment.name) == ("", ASK)
    pc.do("rename", "Reading")
    pc.do("main")
    assert pc.log.running["title"] == "Reading"
    pc.wait(60)
    pc.do("stop")
    assert pc.desk.saved == "Saved: Reading, 1 min"
    assert (pc.view.name, pc.view.moment.name) == ("", ASK)         # the next one is a new one
    pc.do("rename", "Thesis")
    pc.do("start", "Reading")                                       # a click on another name wins
    assert pc.view.name == "Reading"


def test_from_start_to_the_break_and_again(pc):
    pc.do("length", 25)
    assert pc.do("main")
    v = pc.view
    assert (v.main, v.stop, v.name, v.unnamed, v.moment.state) == ("pause", "Stop", "Focus", True, "running")
    pc.do("rename", "Thesis")
    assert (pc.view.name, pc.view.unnamed, pc.view.moment.name) == ("Thesis", False, "Thesis")
    pc.do("main")
    assert (pc.view.main, pc.view.moment.state) == ("play", "paused")
    pc.do("main")
    assert "done" in pc.wait(25 * 60)
    v = pc.view
    assert (v.moment.state, v.moment.name, v.main, v.stop) == ("break", "Break", "play", "End the break")
    pc.do("main")
    assert (pc.view.moment.state, pc.view.name) == ("running", "Thesis")
    pc.do("stop")
    assert pc.view.main == "start"
    assert pc.view.names == ("Thesis",)
    assert pc.do("start", "Thesis") and pc.view.name == "Thesis"


def test_a_double_click_is_one_click(pc):
    pc.desk.do("main")
    for _ in range(5):
        pc.mono += 0.1
        pc.desk.do("main")
        pc.desk.do("stop")
    assert pc.view.main == "pause"


def test_the_length(pc):
    pc.do("choose")
    assert [(n.minutes, n.on) for n in pc.view.lengths] == [(0, True), (25, False), (50, False), (90, False)]
    assert pc.view.names == ()
    pc.do("length", 50)
    assert pc.view.moment.time == "50:00" and not pc.view.lengths
    assert pc.do("length", " 42 ") and pc.view.moment.time == "42:00"
    for wrong in ("", "x", "-3", "601", "2.5"):
        assert not pc.do("length", wrong)
    pc.do("length", 90)
    assert pc.view.moment.time == "1:30:00"
    pc.do("length", 0)
    assert pc.view.moment.time == "0:00"
    pc.do("main")
    pc.wait(65)
    assert pc.view.moment.time == "1:05"
    assert not pc.do("choose")                      # not while something runs
    pc.restart()
    assert pc.store.settings["minutes"] == 0


def test_away(pc):
    pc.do("main")
    pc.wait(3 * 60)
    pc.wait(15 * 60, away=True)
    assert pc.view.note is None
    pc.wait(20)
    note = pc.view.note
    assert (note.what, note.buttons) == ("away", (("KEEP", "keep"), ("REMOVE", "remove")))
    assert note.text == "You were away 15 min. Keep it or remove it?"
    pc.do("remove")
    assert pc.view.note is None and pc.view.moment.time.startswith("3:")


def test_without_the_setting_nobody_asks(pc):
    pc.store.set("away", False)
    pc.do("main")
    pc.wait(20 * 60, away=True)
    pc.wait(20)
    assert pc.view.note is None


def test_the_goal_once_a_day(pc):
    pc.store.set_goal(30)
    pc.do("length", 50)
    pc.do("main")
    news = pc.wait(31 * 60)
    assert news == ["goal"] and pc.view.moment.state == "running" and not pc.view.party
    assert pc.wait(5 * 60) == []
    pc.do("stop")
    v = pc.view
    assert v.party and v.moment.state == "done" and v.moment.time == "36M" and v.main == ""
    pc.do("main")
    assert not pc.view.party and pc.view.main == "start"        # the click only ended the picture
    pc.restart()
    assert not pc.view.party and pc.wait(60) == []


def test_a_day_off(pc):
    assert pc.view.moment.state == "idle"                       # nothing ever: no holiday yet
    pc.did("a", 5, 60)
    assert pc.view.moment.state == "rest"
    pc.did("a", 1, 60)
    assert pc.view.moment.state == "idle"
    pc.sleep(10 * 3600)
    pc.wait(20)
    assert pc.view.moment.state == "rest"


OLD = {"days": {"2026-12-28": [{"id": "a", "title": "Écrire", "prio": 1, "done": False},
                               {"id": "b", "title": "done", "prio": 3, "done": True}]},
       "settings": {"theme": "nightshift"}}


def test_old_tasks_stay_as_they_are(tmp_path):
    path = tmp_path / "data.json"
    path.write_text(json.dumps(OLD))
    pc = Computer(tmp_path)
    note = pc.view.note
    assert (note.what, note.text) == ("tasks", MOVED) and note.buttons[0][1] == "export"
    pc.do("ok", "tasks")
    assert pc.view.note is None
    pc.do("main")
    pc.do("rename", "Écrire")
    pc.wait(26 * 60)
    pc.do("stop")
    pc.sleep(3 * 86400)
    pc.wait(60)
    pc.store.set("size", "l")
    pc.restart()
    assert pc.view.note is None or pc.view.note.what != "tasks"
    assert json.loads(path.read_text())["days"] == OLD["days"]


def test_nobody_without_tasks_hears_of_them(pc):
    assert pc.view.note is None and pc.store.seen("tasks")


def test_a_full_disk(pc, monkeypatch):
    real = os.replace

    def full(*_a):
        raise OSError(28, "No space left on device")
    pc.do("main")
    monkeypatch.setattr(os, "replace", full)
    pc.wait(61)
    assert pc.view.note.what == "problem"
    pc.do("main")
    pc.do("main")
    pc.do("rename", "x")
    assert pc.view.moment.state == "running"
    monkeypatch.setattr(os, "replace", real)
    pc.wait(130)
    assert pc.view.note is None


def test_a_broken_file_is_told(tmp_path):
    (tmp_path / "data.json").write_text("{broken")
    pc = Computer(tmp_path)
    assert pc.view.note.text == DAMAGED
    pc.do("ok", "damaged")
    assert pc.view.note is None
