"""The CSV file (src/parasang/timer/export.py), read back as a spreadsheet does."""
import csv
import datetime as dt
import io
import os
import sys

import pytest

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(ROOT, "src"))
from parasang.timer.export import cell, csv_text, separator, tasks_text, write  # noqa: E402
from parasang.timer.timelog import Entry  # noqa: E402

UTC = dt.timezone.utc


def entry(title, hour=9, secs=1500, day=29):
    return Entry(f"{title}{hour}", title, None, dt.datetime(2026, 12, day, hour, 14, tzinfo=UTC), secs)


def back(text, sep=","):
    return list(csv.reader(io.StringIO(text, newline=""), delimiter=sep))


def test_a_line_per_entry_oldest_first():
    rows = back(csv_text([entry("b", 12), entry("a", 9, 1530)], UTC))
    assert rows == [["Day", "Start", "End", "Minutes", "What"],
                    ["2026-12-29", "09:14", "09:39", "26", "a"], ["2026-12-29", "12:14", "12:39", "25", "b"]]
    assert back(csv_text([], UTC)) == rows[:1]


def test_midnight_and_the_chosen_time_zone():
    from zoneinfo import ZoneInfo
    text = csv_text([entry("a", 23, 7200)], UTC)
    assert back(text)[1] == ["2026-12-29", "23:14", "01:14", "120", "a"]
    assert back(csv_text([entry("a", 23)], ZoneInfo("Asia/Tokyo")))[1][:2] == ["2026-12-30", "08:14"]


@pytest.mark.parametrize("sep", [",", ";"])
@pytest.mark.parametrize("name", ['a, b; c', 'say "hi"', "two\nlines", "two\r\nlines", "été, naïve ☕ 日本",
                                  "''", "a = b", "50% - half", " x "])
def test_names_come_back_as_they_were(name, sep):
    assert back(csv_text([entry(name)], UTC, sep), sep)[1][4] == name


@pytest.mark.parametrize("name", ["=1+1", "+1", "-1", "@SUM(A1)", " =1+1", "\t=1+1", "\r=1", "\n=1", "\tx",
                                  '=HYPERLINK("http://x.y","z")', "＝1+1", "\x00=1+1", "- call mum"])
def test_no_name_runs_as_a_formula(name):
    got = back(csv_text([entry(name)], UTC))[1][4]
    assert got[0] == "'" and got[1:] == name.replace("\x00", "")


def test_the_separator_follows_the_decimal_sign():
    assert (separator(","), separator("."), separator("٫")) == (";", ",", ",")


def test_the_file_opens_in_excel_with_accents(tmp_path):
    path = str(tmp_path / "day.csv")
    write(path, csv_text([entry("été")], UTC))
    raw = open(path, "rb").read()
    assert raw.startswith(b"\xef\xbb\xbfDay,Start") and "été\r\n".encode() in raw and b"\r\r" not in raw
    write(path, csv_text([entry("half \ud800 a letter")], UTC))            # what no file can hold
    assert os.listdir(tmp_path) == ["day.csv"]


def test_a_full_disk_leaves_the_old_file(tmp_path, monkeypatch):
    path = str(tmp_path / "day.csv")
    write(path, csv_text([entry("a")], UTC))
    before = open(path, "rb").read()

    def full(*_a):
        raise OSError(28, "No space left on device")
    monkeypatch.setattr(os, "fsync", full)
    with pytest.raises(OSError):
        write(path, csv_text([entry("b")], UTC))
    assert open(path, "rb").read() == before and os.listdir(tmp_path) == ["day.csv"]


def test_plain_names_stay_plain():
    assert cell("thesis") == "thesis" and cell("") == ""


def test_old_tasks_once_each():
    days = {"2026-12-02": [{"id": "b", "title": "=1+1", "prio": 3, "done": True, "was": "a"}],
            "2026-12-01": [{"id": "a", "title": "=1+1", "prio": 3, "done": False, "moved": True},
                           {"id": "c", "title": "x, y", "prio": 1, "done": False}]}
    assert tasks_text(days).splitlines() == [
        "Day,Task,Priority,Done", '2026-12-01,"x, y",high,no', "2026-12-02,'=1+1,low,yes"]
