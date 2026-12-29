"""The app's own client (day/account.py) against the real server, over a real socket.

Only Google is pretend: its sign-in page is skipped and its id token is made here.
"""
import datetime as dt
import threading
import time
import urllib.parse

import pytest

pytest.importorskip("fastapi")
import httpx  # noqa: E402
import uvicorn  # noqa: E402

from day.account import Account, AccountError  # noqa: E402
from day.teams import group_view, week_of  # noqa: E402
from server.app import create_app  # noqa: E402
from server.tests.test_server import id_token  # noqa: E402


@pytest.fixture
def server(tmp_path):
    nonce = {}
    app = create_app({"DAY_ENV": "production", "DAY_DB": str(tmp_path / "s.db"), "DAY_URL": "https://day.test",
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
    view = group_view(club["board"], today)
    assert [(m.name, m.you) for m in view.members][0] == ("ann", False) and view.members[1].you
    assert view.together == "2h of 2h" and view.goal == 1.0
    bob.delete()
    assert not bob.signed_in
    assert len(ann.exchange(days, week_of(today))["board"]["members"]) == 1
