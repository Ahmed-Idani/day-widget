"""The app's own client (src/parasang/online/account.py) against the real server, over a real socket.

Only Google is pretend: its sign-in page is skipped and its id token is made here.
"""
import datetime as dt
import os
import sys
import threading
import time
import urllib.parse

import pytest

pytest.importorskip("fastapi")
import httpx  # noqa: E402
import uvicorn  # noqa: E402

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "src")))
from parasang.online.account import Account, AccountError  # noqa: E402
from parasang.online.sync import Sync, erase, exchange  # noqa: E402
from parasang.online.teams import groups_view, week_of  # noqa: E402
from parasang.timer.timelog import TimeLog  # noqa: E402
from parasang.timer.store import Store  # noqa: E402
from server.app import create_app  # noqa: E402
from server.tests import pg  # noqa: E402
from server.tests.test_server import id_token  # noqa: E402


@pytest.fixture
def server(tmp_path):
    nonce = {}
    app = create_app({"DAY_ENV": "production", "DAY_DB": pg.fresh(), "DAY_URL": "https://day.test",
                      "DAY_SECRET": "s" * 40, "GOOGLE_CLIENT_ID": "client", "GOOGLE_CLIENT_SECRET": "x"},
                     exchange=lambda _c, _s, _r, code: id_token(
                         iss="https://accounts.google.com", aud="client", sub=code,
                         exp=time.time() + 60, nonce=nonce["is"]))
    run = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=0, log_level="error"))
    thread = threading.Thread(target=run.run, daemon=True)
    thread.start()
    while not run.started:
        time.sleep(0.01)
    url = f"http://127.0.0.1:{run.servers[0].sockets[0].getsockname()[1]}"

    def browser(person):
        def visit(start):
            def go():
                first = httpx.get(start)
                q = urllib.parse.parse_qs(urllib.parse.urlsplit(first.headers["location"]).query)
                nonce["is"] = q["nonce"][0]
                back = httpx.get(f"{url}/auth/callback", params={"state": q["state"][0], "code": person},
                                 headers={"Cookie": f"__Host-day={q['state'][0]}"})
                httpx.get(back.headers["location"])
            threading.Thread(target=go, daemon=True).start()
        return visit

    def user(person):
        account = Account(str(tmp_path / f"{person}.json"), url)
        account.sign_in(browser(person))
        return account
    yield user
    run.should_exit = True
    thread.join(5)


def test_two_people_and_a_week(server):
    today = dt.datetime.now(dt.timezone.utc).date()
    days = [{"day": today.isoformat(), "minutes": 90, "tasks": 2}]
    ann, bob = server("ann"), server("bob")
    ann.call("PATCH", "/me", {"nickname": "ann"})
    group = ann.call("POST", "/groups", {"name": "Exam", "goal": 120})
    with pytest.raises(AccountError, match="No group has this code."):
        bob.call("POST", "/groups/join", {"invite": "wrong"})
    bob.call("POST", "/groups/join", {"invite": group["invite"]})
    ann.exchange(days, week_of(today))
    club = bob.exchange([{**days[0], "minutes": 30}], week_of(today))
    view = groups_view(club).groups[0]
    assert [(m.name, m.you) for m in view.members][0] == ("ann", False) and view.members[1].you
    assert view.together == "2h of 2h" and view.goal == 1.0
    bob.delete()
    assert not bob.signed_in
    assert len(ann.exchange(days, week_of(today))["boards"][0]["members"]) == 1


def test_two_computers_of_one_person(server, tmp_path):
    """The whole way once; tests/test_sync.py has the many cases."""
    pcs = []
    for name in ("home", "uni"):
        folder = tmp_path / name
        store, log = Store(str(folder / "data.json")), TimeLog(str(folder / "time.json"))
        pcs.append((server("ann"), store, log, Sync(str(folder / "sync.json"), store, log)))

    def go(pc):
        account, _store, _log, sync = pc
        job = sync.begin(account)
        while job:
            _changed, job = sync.finish(exchange(account, job))
        assert sync.problem == ""
    home, uni = pcs
    task = home[1].add("l\u00e4uft \U0001f41b")
    home[2].add("read", dt.datetime.now().astimezone() - dt.timedelta(hours=1), 600, task["id"])
    for pc in pcs:
        pc[3].turn_on()
        go(pc)
    assert [t["title"] for t in uni[1].tasks] == ["l\u00e4uft \U0001f41b"]
    assert uni[2].entries[0].task == task["id"]
    uni[1].toggle(uni[1].tasks[0]["id"])
    go(uni)
    go(home)
    assert home[1].tasks[0]["done"]
    erase(home[0], home[3].who)
    assert home[0].call("GET", "/me/export")["items"] == []
    stopped = uni[3].finish(exchange(uni[0], uni[3].begin(uni[0])))
    assert stopped == (False, None) and not uni[3].on and len(uni[1].tasks) == 1
