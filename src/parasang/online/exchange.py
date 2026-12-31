"""The network part of sync: a Job goes in, an Answer comes out. Runs on a thread, and touches
neither Store nor TimeLog. The rules are at the top of sync.py.
"""
import json
import time
from dataclasses import dataclass, field

from parasang.online.account import AccountError
from parasang.online.items import is_id, read_ms, text_of

FULL = "Your sync space is full. Nothing is lost, but the newest changes stay on this computer."
CLOCK = "The clock of this computer is wrong by more than a day. Set it right to sync."
ERASED = "The synced copy was erased, so sync is off here too. Your tasks are all still here."
OTHER = "This is another account than before, so sync is off. Turn it on to sync with this one."
NONSENSE = "The server's answer makes no sense. Try again later."
KINDS = ("task", "estimate", "entry")           # in this order: an entry needs its task
PAGE = 500                                      # the server's limits
MAX_BODY = 4000
MAX_SEND = 900_000
MAX_ROWS = 200_000
CLOCK_OFF = 24 * 3600 * 1000                    # further from the server's time we don't sync
JITTER = 5000                                   # ms: not worth correcting


@dataclass(frozen=True)
class Job:
    """Everything exchange() needs, so that it touches nothing else."""
    cursor: int
    copy: object                    # the number of the server's copy, or None before the first time
    who: object                     # the account it is for, or None
    ask_who: bool
    send: tuple = ()                # changes, most important first
    step: int = 0
    wall: object = time.time


@dataclass
class Answer:
    job: Job
    rows: list = field(default_factory=list)
    cursor: int = 0
    copy: object = None
    who: object = None
    offset: object = None           # the server's clock minus ours, ms
    wrong: str = ""
    status: int = 0
    off: str = ""                   # why sync has to be turned off


def exchange(account, job):
    """Send what changed, get what is new. Waits for the network; never raises AccountError."""
    a = Answer(job, cursor=job.cursor, copy=job.copy, who=job.who)
    try:
        if job.ask_who:
            a.who = text_of(str(account.call("GET", "/me")["id"]))
            if job.who not in (None, a.who):
                a.off = OTHER
                return a
        size, todo = PAGE, list(job.send)
        while True:
            batch = _batch(todo, size)
            try:
                _post(account, a, batch)
            except AccountError as e:
                if e.status == 402 and len(batch) > 1:
                    size = len(batch) // 2      # refused as a whole: maybe a part has room
                    continue
                raise
            del todo[:len(batch)]
            if a.off or a.wrong or not todo:
                return a
    except AccountError as e:
        a.wrong, a.status = str(e), e.status
        if e.status == 409:
            a.wrong, a.off = "", ERASED
        elif e.status == 402:
            a.wrong = FULL
    except (KeyError, TypeError, ValueError):
        a.wrong = NONSENSE
    return a


def _batch(changes, size):
    out, length = [], 0
    for ch in changes[:size]:
        length += len(json.dumps(ch)) + 2
        if out and length > MAX_SEND:
            break
        out.append(ch)
    return out


def _post(account, a, changes):
    """One call, and the pages that follow it. Either all of its rows count, or none."""
    rows, since, call = [], a.cursor, {"changes": changes}
    while True:
        call["since"] = since
        if a.copy is not None:
            call["copy"] = a.copy
        got = account.call("POST", "/sync", call)
        cursor, copy, now = read_ms(got["cursor"]), got.get("copy"), got.get("now")
        if copy is not None and a.copy not in (None, read_ms(copy)):
            a.off = ERASED
            return
        a.copy = copy
        if now is not None:
            offset = read_ms(now) - int(a.job.wall() * 1000)
            a.offset = 0 if abs(offset) < JITTER else offset
            if abs(offset) > CLOCK_OFF:
                a.wrong = CLOCK
                return
        for r in got["changes"]:
            if r["kind"] in KINDS and is_id(r["id"]) and (r["body"] is None or (
                    isinstance(r["body"], str) and len(r["body"]) <= MAX_BODY)):
                rows.append((r["kind"], r["id"], read_ms(r["changed"]), r["body"]))
        if not got["more"]:
            break
        if cursor <= since or len(rows) > MAX_ROWS:
            raise ValueError("it never ends")
        since, call = cursor, {"changes": []}
    a.rows += rows
    a.cursor = max(cursor, since)


def erase(account, who):
    """Delete the server's copy. The user's other computers keep their tasks and turn sync off."""
    if who is not None and account.call("GET", "/me").get("id") != who:
        raise AccountError("That copy belongs to the account you used before.")
    account.call("DELETE", "/sync")
