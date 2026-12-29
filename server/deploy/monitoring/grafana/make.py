"""Writes day.json, the dashboard. Run it after a change: python3 make.py"""
import json
import pathlib

BLUE, AQUA, YELLOW, RED, GREEN = "#3987e5", "#199e70", "#c98500", "#e66767", "#0ca30c"
DS = {"type": "prometheus", "uid": "prometheus"}
E = 'env="$env"'
REAL = E + ', route!="/health"'            # without the container asking itself every 30 s
panels, spot = [], [0, 0, 0]               # x, y, height of the row


def add(kind, title, w, h, queries, unit="short", about="", colors=None, options=None, **defaults):
    x, y, row = spot
    if x + w > 24:
        x, y, row = 0, y + row, 0
    spot[:] = [x + w, y, max(row, h)]
    fixed = [{"matcher": {"id": "byName", "options": n},
              "properties": [{"id": "color", "value": {"mode": "fixed", "fixedColor": c}}]}
             for n, c in (colors or {}).items()]
    panels.append({
        "id": len(panels) + 1, "type": kind, "title": title, "description": about, "datasource": DS,
        "gridPos": {"x": x, "y": y, "w": w, "h": h}, "options": options or {},
        "targets": [{"refId": chr(65 + i), "datasource": DS, "expr": q, "legendFormat": name,
                     "instant": kind in ("stat", "table"), "range": kind not in ("stat", "table"),
                     **({"format": "table"} if kind == "table" else {})}
                    for i, (name, q) in enumerate(queries)],
        "fieldConfig": {"defaults": {"unit": unit, **defaults}, "overrides": fixed}})


def row(title):
    spot[:] = [0, spot[1] + spot[2], 1]
    panels.append({"id": len(panels) + 1, "type": "row", "title": title, "collapsed": False,
                   "gridPos": {"x": 0, "y": spot[1], "w": 24, "h": 1}, "panels": []})
    spot[:] = [0, spot[1] + 1, 0]


def stat(title, query, unit="short", steps=None, about="", w=4, **kw):
    add("stat", title, w, 4, [("", query)], unit, about,
        options={"reduceOptions": {"calcs": ["lastNotNull"]}, "graphMode": "none",
                 "colorMode": "value" if steps else "none"},
        **({"thresholds": {"mode": "absolute", "steps": [{"color": c, "value": v} for c, v in steps]}}
           if steps else {}), **kw)


def lines(title, queries, unit="short", w=12, about="", colors=None, **kw):
    add("timeseries", title, w, 8, queries, unit, about, colors,
        {"legend": {"displayMode": "list", "placement": "bottom", "showLegend": len(queries) > 1},
         "tooltip": {"mode": "multi", "sort": "desc"}},
        custom={"lineWidth": 2, "fillOpacity": 0, "showPoints": "never", "spanNulls": 120000},
        **{"min": 0, **({} if len(queries) > 1 else
                        {"color": {"mode": "fixed", "fixedColor": BLUE}}), **kw})


row("Is it fine?")
UPDOWN = [{"type": "value", "options": {"1": {"text": "UP", "index": 0}, "0": {"text": "DOWN", "index": 1}}}]
stat("Server", f'min(up{{job="day", {E}}})', steps=[(RED, None), (GREEN, 1)], mappings=UPDOWN)
stat("From the internet", f"min(probe_success{{{E}}})", steps=[(RED, None), (GREEN, 1)], mappings=UPDOWN,
     about="Asks for the public address every minute, as a visitor would")
stat("Alerts now", 'count(ALERTS{alertstate="firing"}) or vector(0)', steps=[(GREEN, None), (RED, 1)])
stat("Failed requests, 1 h", f'(sum(rate(day_requests_total{{{REAL}, status=~"5.."}}[1h])) or vector(0)) '
     f"/ (sum(rate(day_requests_total{{{REAL}}}[1h])) > 0) or vector(0)", "percentunit",
     [(GREEN, None), (YELLOW, 0.01), (RED, 0.05)], decimals=2)
stat("Last backup", f"time() - (day_backup_time_seconds{{{E}}} > 0)", "s",
     [(GREEN, None), (YELLOW, 26 * 3600), (RED, 30 * 3600)], noValue="none yet", decimals=0)
stat("Certificate ends in", f"min(probe_ssl_earliest_cert_expiry{{{E}}}) - time()", "s",
     [(RED, None), (YELLOW, 14 * 86400), (GREEN, 21 * 86400)], decimals=0)

row("People")
stat("Accounts", f"day_users{{{E}}}")
stat("New in 7 days", f"day_users_new_7d{{{E}}}")
stat("Active today", f"day_users_active_1d{{{E}}}")
stat("Active in 7 days", f"day_users_active_7d{{{E}}}")
stat("Groups with 2+ people", f"day_groups_shared{{{E}}}")
stat("Tracked in 7 days", f"day_minutes_7d{{{E}}} * 60", "s", about="By everybody together", decimals=0)
lines("Accounts", [("all", f"day_users{{{E}}}"), ("active in 7 days", f"day_users_active_7d{{{E}}}")],
      colors={"all": BLUE, "active in 7 days": AQUA}, decimals=0)
lines("Synced items", [("items", f"day_items{{{E}}}")], decimals=0)

row("Traffic")
lines("Requests per second",
      [(n, f'sum(rate(day_requests_total{{{REAL}, status=~"{s}"}}[5m])) or vector(0)')
       for n, s in (("fine", "[23].."), ("refused", "4.."), ("failed", "5.."))], "reqps",
      colors={"fine": BLUE, "refused": YELLOW, "failed": RED})
lines("Time to answer",
      [(n, f"histogram_quantile({q}, sum by (le) (rate(day_request_seconds_bucket{{{REAL}}}[5m])))")
       for n, q in (("half are faster than", 0.5), ("95% are faster than", 0.95))], "s",
      colors={"half are faster than": BLUE, "95% are faster than": AQUA})
add("table", "By address, 24 h", 24, 8,
    [("", f"sort_desc(sum by (route, method, status) (increase(day_requests_total{{{REAL}}}[24h])) > 0)")],
    decimals=0)
panels[-1]["transformations"] = [{"id": "organize", "options": {
    "excludeByName": {"Time": True}, "renameByName": {"Value": "requests"}}}]

row("Machine")
lines("Processor used", [("cpu", '1 - avg(rate(node_cpu_seconds_total{mode="idle"}[5m]))')], "percentunit",
      8, max=1)
lines("Memory used", [("memory", "1 - node_memory_MemAvailable_bytes / node_memory_MemTotal_bytes")],
      "percentunit", 8, max=1)
lines("Disk used", [("disk", '1 - node_filesystem_avail_bytes{mountpoint="/"} '
                             '/ node_filesystem_size_bytes{mountpoint="/"}')], "percentunit", 8, max=1)
lines("Memory of Day's server (it may use 256 MB)", [("memory", f"day_memory_bytes{{{E}}}")], "bytes")
lines("Size of the database", [("database", f"day_db_bytes{{{E}}}")], "bytes")
add("table", "Alerts", 24, 6, [("", 'ALERTS{alertstate="firing"}')], noValue="Nothing is wrong")
panels[-1]["transformations"] = [{"id": "organize", "options": {"excludeByName": {
    "Time": True, "Value": True, "__name__": True, "job": True, "instance": True}}}]

pathlib.Path(__file__).with_name("day.json").write_text(json.dumps({
    "uid": "day", "title": "Day", "tags": [], "timezone": "browser", "schemaVersion": 41, "editable": False,
    "refresh": "1m", "time": {"from": "now-24h", "to": "now"}, "panels": panels,
    "templating": {"list": [{
        "name": "env", "label": "Environment", "type": "custom", "query": "production,staging,testing",
        "current": {"text": "production", "value": "production"},
        "options": [{"text": e, "value": e, "selected": e == "production"}
                    for e in ("production", "staging", "testing")]}]}}, indent=1) + "\n")
