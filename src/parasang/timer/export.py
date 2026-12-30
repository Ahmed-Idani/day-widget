"""The time entries as a CSV file for a spreadsheet program. No UI.

UTF-8 with a mark at the start, or Excel shows "é" as "Ã©"; lines end as RFC 4180 says.
Which character separates the columns depends on the country: where a comma is the decimal
sign, Excel expects ";" and would put a whole line into one cell. So the caller asks the
system for the decimal sign and passes separator(sign).
"""
import csv
import io
import os

HEAD = ("Day", "Start", "End", "Minutes", "What")
FORMULA = ("=", "+", "-", "@", "＝", "＋", "－", "＠")


def separator(decimal_sign):
    return ";" if decimal_sign == "," else ","


def cell(text):
    """A name as plain text. A spreadsheet runs what starts like a formula, and other people's
    computers may open the file; the ' in front makes it text."""
    text = "".join(c for c in text if c >= " " or c in "\t\r\n")
    risky = text[:1] in ("\t", "\r", "\n") or text.lstrip().startswith(FORMULA)
    return "'" + text if risky else text


def csv_text(entries, tz=None, sep=","):
    """Every entry on a line, the oldest first. The times are those of the time zone tz (None: the
    system's). An entry over midnight stays one line, on the day it began."""
    out = io.StringIO(newline="")
    lines = csv.writer(out, delimiter=sep, lineterminator="\r\n")
    lines.writerow(HEAD)
    for e in sorted(entries, key=lambda e: e.start):
        a, b = e.start.astimezone(tz), e.end.astimezone(tz)
        lines.writerow((f"{a:%Y-%m-%d}", f"{a:%H:%M}", f"{b:%H:%M}", round(e.secs / 60), cell(e.title)))
    return out.getvalue()


def tasks_text(days, sep=","):
    """The tasks of the versions before 1.0, each on the day it was planned. A task that was
    carried over is there once, on its last day."""
    out = io.StringIO(newline="")
    lines = csv.writer(out, delimiter=sep, lineterminator="\r\n")
    lines.writerow(("Day", "Task", "Priority", "Done"))
    for day in sorted(days):
        for t in days[day]:
            if not t.get("moved"):
                lines.writerow((day, cell(t["title"]), {1: "high", 2: "medium"}.get(t["prio"], "low"),
                                "yes" if t["done"] else "no"))
    return out.getvalue()


def write(path, text):
    """Save a text of csv_text() or tasks_text(). Raises OSError; a file that was there before then stays as it is."""
    tmp = f"{path}.part"
    try:
        with open(tmp, "w", encoding="utf-8-sig", errors="replace", newline="") as f:
            f.write(text)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, path)
    except OSError:
        try:
            os.remove(tmp)
        except OSError:
            pass
        raise
