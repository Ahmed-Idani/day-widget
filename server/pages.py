"""The two pages people can read: what this server is, and what it keeps about them."""

STYLE = ("body{background:#1b1210;color:#f0dfc0;font:16px/1.6 ui-monospace,monospace;max-width:42em;"
         "margin:0 auto;padding:3em 1.2em}h1,h2{color:#f08a24;line-height:1.3}a{color:#ffb347}")
POLICY = "default-src 'none'; style-src 'unsafe-inline'; frame-ancestors 'none'"
_PAGE = ("<!DOCTYPE html><html lang=en><head><meta charset=utf-8><meta name=viewport "
         "content='width=device-width'><title>{title}</title><style>" + STYLE + "</style></head>"
         "<body>{body}</body></html>")

HOME = _PAGE.replace("{title}", "Day Widget").replace("{body}", """
<h1>Day Widget</h1>
<p>Day is a free, open source widget for your desktop: today's tasks, a time tracker, and private
groups where friends see who did how much this week.</p>
<p>This server runs the optional account for groups. Day works without it.</p>
<p><a href="https://github.com/Ahmed-Idani/day-widget">Get Day</a> · <a href="/privacy">Privacy</a></p>
""")

PRIVACY = _PAGE.replace("{title}", "Day Widget: privacy").replace("{body}", """
<h1>Privacy</h1>
<p>Last changed on 29 December 2026.</p>
<p>Day works without an account, and then this server gets nothing from you. This page is about what
happens when you sign in.</p>
<h2>What is kept</h2>
<ul>
<li><b>From Google:</b> only an id for your account. No email, no name, no picture. It is stored
scrambled (a keyed hash), to recognise you the next time.</li>
<li><b>For groups:</b> your nickname, the groups you are in, and per day your tracked minutes and how
many tasks you finished. The members of your groups see this, but not what your tasks are.</li>
<li><b>For sync, only if you use it:</b> your tasks and time entries, so your computers can share
them. Other users can't see them. They are not end-to-end encrypted, so the person who runs this
server technically could.</li>
<li><b>Your sessions:</b> when a computer was last signed in.</li>
</ul>
<p>Your IP address is used for a minute, in memory, to stop abuse. It is not saved.</p>
<h2>What is not done</h2>
<p>No ads, no tracking, no selling, no sharing with anyone. What Google sends is used for signing in
and for nothing else.</p>
<h2>How to get rid of it</h2>
<p>"Delete account" on the GROUPS page removes everything at once. Backups are made every night and
only the last 14 are kept, so it is gone from there about two weeks later. You can also ask for a
copy of what is stored.</p>
<h2>Who runs this</h2>
<p>Ahmed Idani, who makes Day. Questions: open an issue on
<a href="https://github.com/Ahmed-Idani/day-widget/issues">GitHub</a>, or write to the address on
Google's sign-in screen.</p>
<p><a href="/">Back</a></p>
""")
