"""The pages of the card, as plain Python: what they show, where, and what a click does. No UI toolkit.

A page draws itself on a Paper (paper.py): pixel art, and the Spots where something can be
clicked. src/parasang/qt/ puts a real button on each Spot, so keyboard and screen readers work, and
does nothing else. So everything here is tested without a screen.

    timer.py    the time and START, over the living scene; and the small window
    mytime.py   the week, and everything that was done
    groups.py   the groups
    settings.py the settings and the account

`app` is what a page may ask for: store, log, desk, club, account, sync, newer, awake, and the
methods of src/parasang/qt/window.py's App part. tests/fake_app.py is another one.
"""
