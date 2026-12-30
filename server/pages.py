"""The two pages people can read: what this server is, and what it keeps about them."""
from server import NAME

STYLE = ("body{background:#1b1210;color:#f0dfc0;font:16px/1.6 ui-monospace,monospace;max-width:42em;"
         "margin:0 auto;padding:3em 1.2em}h1,h2{color:#f08a24;line-height:1.3}a{color:#ffb347}")
POLICY = "default-src 'none'; style-src 'unsafe-inline'; frame-ancestors 'none'"
_PAGE = ("<!DOCTYPE html><html lang=en><head><meta charset=utf-8><meta name=viewport "
         "content='width=device-width'><title>{title}</title><style>" + STYLE + "</style></head>"
         "<body>{body}</body></html>")

HOME = _PAGE.replace("{title}", NAME).replace("{body}", """
<h1>{app}</h1>
<p>{app} is a free widget for your desktop: today's tasks, a time tracker, and private
groups where friends see who did how much this week.</p>
<p>This server runs the optional account for groups. {app} works without it.</p>
<p><a href="https://github.com/Ahmed-Idani/parasang">Get {app}</a> · <a href="/help">Help, ideas and bugs</a> ·
<a href="/privacy">Privacy</a></p>
""".replace("{app}", NAME))

PRIVACY = _PAGE.replace("{title}", f"{NAME}: privacy").replace("{body}", """
<h1>Privacy</h1>
<p>Last changed on 30 December 2026.</p>
<p>{app} was called Day before. It works without an account, and then this server gets nothing from you. This page is about what
happens when you sign in.</p>
<h2>What is kept</h2>
<ul>
<li><b>From Google:</b> only an id for your account. No email, no name, no picture. It is stored
scrambled (a keyed hash), to recognise you the next time.</li>
<li><b>For groups:</b> your nickname, the groups you are in, and per day your tracked minutes and how
many tasks you finished. The members of your groups see this, but not what your tasks are.</li>
<li><b>For sync, only if you use it:</b> your tasks and time entries, so your computers can share
them. Other users can't see them. They are not end-to-end encrypted: see below who can.</li>
<li><b>For the help pages, only if you write there:</b> the public name you choose, your posts and your
replies. <b>These are public.</b> Everybody can read them, also without an account, and search engines and other
sites can copy them. Your group nickname is not shown there. If you press "me too", people see the number, not
you. If you report something, Ahmed reads what you wrote; his page does not say who it was.</li>
<li><b>Your sessions:</b> when a computer was last signed in, and when a browser signed in to the help pages.</li>
</ul>
<p>If you sign in on the help pages, your browser gets a cookie that keeps you signed in for 30 days, and one for the
ten minutes of signing in. There are no other cookies.</p>
<p>Ahmed can delete posts and block an account from writing on the help pages. A list of what he did is kept: what, when
and on which post, never the text.</p>
<p>Your IP address is used for a minute, in memory, to stop abuse. It is not saved.</p>
<h2>What the person who runs this server can see</h2>
<p>I run it, and I have a private page for it that only I can open. It shows me nicknames, groups, when somebody
was last here and whether {app} is running now, how many computers are signed in, the tracked minutes and finished
tasks per day, and how much somebody syncs. If you use sync, I can also open your tasks and time entries, with
their names. They only load when I ask for them, and every time that happens is written down.</p>
<p>Why: to see that the server works, to help when something is broken, and to stop abuse. If you don't want
this, use {app} without an account, or without sync. Then there is nothing to see.</p>
<h2>What is not done</h2>
<p>No ads, no tracking, no selling, no sharing with anyone. What Google sends is used for signing in
and for nothing else.</p>
<h2>How to get rid of it</h2>
<p>"Delete account" in the settings of {app}, or on <a href="/help/me">your account page</a>, removes everything at once, also
your posts with the replies under them, and your replies to others. Copies that others made of public posts can't be
taken back. You can also delete single posts. Copies made for emergencies are encrypted and
kept for 14 days at most, so it is gone from there within two weeks. Your account page
also gives you a copy of what is stored.</p>
<h2>Who runs this</h2>
<p>Ahmed Idani, who makes {app}. Questions everybody may read: the <a href="/help">help pages</a>. Something private: the
address on Google's sign-in screen. The code is on <a href="https://github.com/Ahmed-Idani/parasang">GitHub</a>.</p>
<p><a href="/">Back</a></p>
""".replace("{app}", NAME))
