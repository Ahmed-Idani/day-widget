#!/usr/bin/env bash
# Regenerates docs/*.png from demo data on a virtual screen. Needs xvfb.
#   ./scripts/screenshots.sh
set -euo pipefail
cd "$(dirname "$0")/.."
# no screen (CI, SSH)? run the whole script inside a virtual one
if [[ -z "${DISPLAY:-}" ]]; then exec xvfb-run -a "$0" "$@"; fi
unset WAYLAND_DISPLAY
TMP="$(mktemp -d)"; trap 'rm -rf "$TMP"' EXIT
python3 - "$TMP/demo.json" <<'PY'
import datetime as dt, json, sys
d = dt.date.today()
day = lambda n: (d - dt.timedelta(days=n)).isoformat()
t = lambda i, title, prio, done, **kw: {"id": i, "title": title, "prio": prio, "done": done, **kw}
data = {"days": {
    day(3): [t("a1", "Gym", 2, True)],
    day(2): [t("b1", "Finish slides", 1, True), t("b2", "Call mum", 2, True)],
    day(1): [t("c1", "Send report", 1, True), t("c2", "Fix the login bug", 1, False, moved=True),
             t("c3", "Laundry", 3, True)],
    day(0): [t("d0", "Fix the login bug", 1, False, **{"from": day(1)}),
             t("d1", "Review chapter 4", 1, False), t("d2", "Reply to Sami", 2, False),
             t("d3", "Buy coffee beans", 3, False), t("d4", "30 min walk", 2, True)]},
    "settings": {"tz": "UTC"}}
json.dump(data, open(sys.argv[1], "w"))
PY
shot() {  # out view theme [event]
  cp "$TMP/demo.json" "$TMP/d.json"
  export DAY_WIDGET_DATA="$TMP/d.json" DAY_WIDGET_THEME="$3"
  if [[ -n "${4:-}" ]]; then export DAY_WIDGET_EVENT="$4"; else unset DAY_WIDGET_EVENT; fi
  python3 day_widget.py --snapshot "docs/$1.png" "$2"
  [[ -s "docs/$1.png" ]] || { echo "failed: docs/$1.png" >&2; exit 1; }
}
shot frosted today frosted
shot midnight today midnight
shot desert today desert
shot desert-worm today desert worm
shot desert-done today desert "done"
shot history history frosted
shot settings settings frosted
shot desert-settings settings desert
echo "Wrote docs/*.png"
