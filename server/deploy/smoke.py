"""A short walk through a running testing server, before its image may move on.

Runs inside the container (`day promote staging` does it). Makes two throwaway
accounts and deletes them again.
"""
import datetime as dt
import json
import os
import secrets
import urllib.error
import urllib.request

URL = "http://127.0.0.1:8000"


def call(method, path, token=None, body=None, want=200, **headers):
    data = json.dumps(body).encode() if body is not None else (b"" if method != "GET" else None)
    if token:
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(URL + path, data, {"Content-Type": "application/json", **headers},
                                 method=method)
    try:
        with urllib.request.urlopen(req, timeout=5) as r:
            status, text = r.status, r.read()
    except urllib.error.HTTPError as e:
        status, text = e.code, e.read()
    assert status == want, f"{method} {path}: {status}, wanted {want}: {text[:200]!r}"
    return json.loads(text or b"null")


def main():
    names = [f"smoke-{secrets.token_hex(4)}" for _ in range(2)]
    key = {"X-Dev-Key": os.environ["DAY_DEV_KEY"]}
    a, b = (call("POST", f"/dev/login/{n}", **key)["token"] for n in names)
    try:
        today = dt.datetime.now(dt.timezone.utc).date()
        group = call("POST", "/groups", a, {"name": "Smoke test", "goal": 60})
        call("POST", "/groups/join", b, {"invite": group["invite"]})
        call("PUT", "/totals", b, {"totals": [{"day": today.isoformat(), "minutes": 25, "tasks": 1}]})
        monday = (today - dt.timedelta(days=today.weekday())).isoformat()
        board = call("GET", f"/groups/{group['id']}/board?week={monday}", a)
        assert board["minutes"] == 25 and len(board["members"]) == 2, board
        item = {"kind": "task", "id": "t1", "changed": 1, "body": "x"}
        call("POST", "/sync", a, {"since": 0, "changes": [item]})
        assert call("POST", "/sync", b, {"since": 0, "changes": []})["changes"] == []
        call("GET", "/me", want=401)
    finally:
        for token in (a, b):
            call("DELETE", "/me", token)
    call("GET", "/me", a, want=401)
    print("smoke test passed")


if __name__ == "__main__":
    main()
