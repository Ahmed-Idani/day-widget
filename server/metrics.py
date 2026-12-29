"""Numbers for the owner's dashboard, in Prometheus' text format.

Served on a port of its own that the public web server never forwards to. Only
counts: no names, no ids, nothing about any one person.
"""
import http.server
import os
import pathlib
import threading
import time

from server import db

BUCKETS = (0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1, 2.5)

GAUGES = (
    ("day_users", "Accounts", "SELECT count(*) FROM users"),
    ("day_users_new_7d", "Accounts made in 7 days",
     "SELECT count(*) FROM users WHERE created > :now - 7 * 86400"),
    ("day_users_active_1d", "People who used it in 1 day",
     "SELECT count(DISTINCT user) FROM sessions WHERE used > :now - 86400"),
    ("day_users_active_7d", "People who used it in 7 days",
     "SELECT count(DISTINCT user) FROM sessions WHERE used > :now - 7 * 86400"),
    ("day_groups", "Groups", "SELECT count(*) FROM teams"),
    ("day_groups_shared", "Groups with two people or more",
     "SELECT count(*) FROM (SELECT 1 FROM members GROUP BY team HAVING count(*) > 1)"),
    ("day_items", "Synced items", "SELECT count(*) FROM items WHERE body IS NOT NULL"),
    ("day_minutes_7d", "Minutes tracked in 7 days by everybody",
     "SELECT coalesce(sum(minutes), 0) FROM totals WHERE day > date(:now, 'unixepoch', '-7 days')"),
)


class Metrics:
    def __init__(self, path, clock=time.time):
        self.path, self.clock, self.lock = path, clock, threading.Lock()
        self.requests, self.times, self.total = {}, {}, {}

    def seen(self, route, method, status, secs):
        """route: the pattern ("/groups/{tid}"), never the address somebody typed."""
        with self.lock:
            key = (route, method, status)
            self.requests[key] = self.requests.get(key, 0) + 1
            counts = self.times.setdefault(route, [0] * (len(BUCKETS) + 1))
            for i, top in enumerate(BUCKETS):
                counts[i] += secs <= top
            counts[-1] += 1
            self.total[route] = self.total.get(route, 0.0) + secs

    def text(self):
        out = []

        def head(name, kind, about):
            out.extend((f"# HELP {name} {about}", f"# TYPE {name} {kind}"))
        con = db.connect(self.path)
        try:
            for name, about, sql in GAUGES:
                head(name, "gauge", about)
                now = {"now": int(self.clock())} if ":now" in sql else {}
                out.append(f"{name} {con.execute(sql, now).fetchone()[0]}")
        finally:
            con.close()
        file = pathlib.Path(self.path)
        head("day_db_bytes", "gauge", "Size of the database")
        out.append(f"day_db_bytes {file.stat().st_size}")
        backups = list((file.parent / "backups").glob("day-*.db"))
        head("day_backup_time_seconds", "gauge", "When the last backup was made")
        out.append(f"day_backup_time_seconds {max((b.stat().st_mtime for b in backups), default=0):.0f}")
        try:
            pages = int(pathlib.Path("/proc/self/statm").read_text().split()[1])
            head("day_memory_bytes", "gauge", "Memory of the server process")
            out.append(f"day_memory_bytes {pages * os.sysconf('SC_PAGE_SIZE')}")
        except (OSError, ValueError):
            pass
        with self.lock:
            head("day_requests_total", "counter", "Requests answered")
            for (route, method, status), n in sorted(self.requests.items()):
                out.append(f'day_requests_total{{route="{route}",method="{method}",status="{status}"}} {n}')
            head("day_request_seconds", "histogram", "Time to answer")
            for route, counts in sorted(self.times.items()):
                for top, n in zip((*BUCKETS, "+Inf"), counts):
                    out.append(f'day_request_seconds_bucket{{route="{route}",le="{top}"}} {n}')
                out.append(f'day_request_seconds_sum{{route="{route}"}} {self.total[route]:.6f}')
                out.append(f'day_request_seconds_count{{route="{route}"}} {counts[-1]}')
        return "\n".join(out) + "\n"

    def serve(self, port):
        metrics = self

        class Handler(http.server.BaseHTTPRequestHandler):
            def do_GET(self):
                body = metrics.text().encode() if self.path == "/metrics" else b""
                self.send_response(200 if body else 404)
                self.send_header("Content-Type", "text/plain; version=0.0.4")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, *_a):
                pass
        server = http.server.ThreadingHTTPServer(("", port), Handler)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        return server
