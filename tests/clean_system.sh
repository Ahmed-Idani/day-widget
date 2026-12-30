#!/usr/bin/env bash
# Parasang on a fresh system, for real: installed, updated from every old version,
# taken back, removed. Run as root in a throwaway container, never on your computer:
#
#   bash tests/clean_system.sh releases DIR       # on your computer: git archives into DIR
#   docker run --rm -v DIR:/releases:ro ubuntu:24.04 bash /releases/clean_system.sh [START …]
#
# START is what was there before: none, 0.2.0, 0.3.0, 0.4.0, 0.4.1 or preview (0.4.1
# with "Day (new)"); itself is this version updating from inside. All of them without one. PySide6 comes from PyPI, unless
# /libs holds a copy of the libs/ folder from an earlier run.
# shellcheck disable=SC2329  # check() calls the functions
set -euo pipefail

RELEASES=/releases
APP_ID="io.github.ahmed_idani.DayWidget"

# ── on the computer: what GitHub would serve ───────────────────────────
if [[ "${1:-}" == "releases" ]]; then
  repo="$(cd "$(dirname "$0")/.." && pwd)"
  mkdir -p "$2"
  new="$(python3 -c 'import sys; sys.path.insert(0, sys.argv[1] + "/src"); from parasang.system import updates
print(updates.version_in(updates.HERE))' "$repo")"
  for pair in 57062be:0.2.0 v0.3.0:0.3.0 v0.4.0:0.4.0 v0.4.1:0.4.1 "HEAD:$new"; do
    name="day-widget-v${pair#*:}"
    git -C "$repo" archive --format=tar.gz --prefix="$name/" -o "$2/$name.tar.gz" "${pair%%:*}"
  done
  cp "$repo/install.sh" "$repo/tests/clean_system.sh" "$2/"
  echo "$new" > "$2/latest"
  (cd "$2" && sha256sum ./*.tar.gz | sed 's|\./||' > SHA256SUMS)
  exit 0
fi

# ── in the container, as root ──────────────────────────────────────────
if [[ "$(id -u)" -eq 0 ]]; then
  if command -v apt-get >/dev/null; then
    export DEBIAN_FRONTEND=noninteractive
    apt-get update -qq
    apt-get install -y -qq --no-install-recommends sudo curl ca-certificates python3 xvfb \
      x11-utils procps >/dev/null 2>&1
  else
    dnf install -y -q sudo curl python3 xorg-x11-server-Xvfb xwininfo procps-ng findutils \
      util-linux >/dev/null 2>&1
  fi
  id tester >/dev/null 2>&1 || useradd -m tester
  echo "tester ALL=(ALL) NOPASSWD:ALL" > /etc/sudoers.d/tester
  # GitHub, as far as the installer sees it.
  cat > /usr/local/bin/curl <<'EOF'
#!/bin/bash
out="" url=""
for ((i = 1; i <= $#; i++)); do
  case "${!i}" in -o) j=$((i + 1)); out="${!j}" ;; https://*) url="${!i}" ;; esac
done
case "$url" in
  https://github.com/*/releases/latest) echo "https://github.com/x/releases/tag/v$(cat /releases/latest)" ;;
  https://github.com/*) cp "/releases/$(basename "$url")" "$out" ;;
  *) exec /usr/bin/curl "$@" ;;
esac
EOF
  chmod 755 /usr/local/bin/curl
  exec su - tester -c "PATH=/usr/local/bin:\$PATH bash $RELEASES/clean_system.sh $*"
fi

# ── in the container, as a person ──────────────────────────────────────
D="$HOME/.local/share/day-widget"
START="$HOME/.local/bin/day-widget"
MENU="$HOME/.local/share/applications"
LOGIN="$HOME/.config/autostart/$APP_ID.desktop"
NEW="$(cat $RELEASES/latest)"
export DISPLAY=:77
Xvfb :77 -screen 0 1280x900x24 >/dev/null 2>&1 &
SCREEN=$!
trap 'kill $SCREEN 2>/dev/null || true' EXIT
failed=0

check() {
  local what="$1"; shift
  if "$@" >/tmp/said 2>&1; then
    printf '  ok    %s\n' "$what"
  else
    printf '  FAIL  %s\n' "$what"; failed=1; tail -8 /tmp/said
  fi
}
version() { grep -rhoP '^__version__ = "\K[^"]+' "$D/${1:-app}" --include='*.py' 2>/dev/null | head -1; }
running() { pgrep -f "^[^ ]*python[^ ]* $D/app/" || true; }
# A window of the size of the widget, from the version that should be there.
window() {
  for _ in $(seq 80); do
    if [[ "$(version)" == "$1" && "$(running | wc -l)" -eq 1 ]] \
        && grep -Eq ' [2-9][0-9]{2}x[1-9][0-9]{2,3}\+' <<< "$(xwininfo -root -tree 2>&1)"; then return 0; fi
    sleep 0.25
  done
  echo "version $(version), running: $(running), windows:"; xwininfo -root -tree
  return 1
}
close() {
  local pid
  for pid in $(running); do kill "$pid" || true; done
  for _ in $(seq 60); do [[ -n "$(running)" ]] || return 0; sleep 0.1; done
  return 1
}
login() { setsid "$START" >/tmp/start.log 2>&1 & }
command_line() { bash -s -- "$@" < $RELEASES/install.sh; }

old_data() {    # what somebody has after some weeks, in the form of that version
  mkdir -p "$D"
  python3 - "$D" "$1" <<'EOF'
import datetime, json, os, sys
folder, version = sys.argv[1:]
today = datetime.date.today()
days = {str(today - datetime.timedelta(days=d)): [
    {"id": f"t{d}-{i}", "title": f"Aufgabe {i} \u00e9\u00e8 \u2713 from day {d}", "prio": i % 3 + 1, "done": i < 3}
    for i in range(4)] for d in range(1, 40)}
with open(os.path.join(folder, "data.json"), "w") as f:
    json.dump({"days": days, "pos": [40, 60], "settings": {"theme": "nightshift"}}, f)
with open(os.path.join(folder, "data-before-cleanup.json"), "w") as f:
    f.write("my own copy")
if version >= "0.4":
    now = datetime.datetime.now(datetime.timezone.utc).replace(microsecond=0)
    with open(os.path.join(folder, "time.json"), "w") as f:
        json.dump({"entries": [{"id": f"e{d}", "title": f"Work {d}", "secs": 1500,
                                "start": (now - datetime.timedelta(days=d)).isoformat()}
                               for d in range(1, 40)]}, f)
EOF
}

# Every task and every minute from old_data is there, read by the code in app/.
history() {
  (cd "$D/app" && python3 - "$D" "$1" <<'EOF'
import os, sys
for place in ("src", "."):                 # up to 0.4.1 the modules were beside day_widget.py
    sys.path.insert(0, os.path.join(os.getcwd(), place))
folder, wanted_time = sys.argv[1:]
try:
    from parasang.timer.store import Store
except ImportError:
    from day_core import Store
days = Store(os.path.join(folder, "data.json")).data["days"]
titles = {t["title"] for day in days.values() for t in day}
wanted = {f"Aufgabe {i} \u00e9\u00e8 \u2713 from day {d}" for d in range(1, 40) for i in range(4)}
assert wanted <= titles, f"{len(wanted - titles)} tasks are gone"
assert open(os.path.join(folder, "data-before-cleanup.json")).read() == "my own copy"
if wanted_time != "tasks":
    try:
        from parasang.timer.timelog import TimeLog
    except ImportError:
        from day.timelog import TimeLog
    names = {e.title for e in TimeLog(os.path.join(folder, "time.json")).entries}
    want = {f"Work {d}" for d in range(1, 40)} if "old" in wanted_time else set()
    want |= {"Written by the new one"} if "new" in wanted_time else set()
    assert want <= names, want - names
EOF
  )
}

write_with_the_new_one() {      # it counts time and saves, as somebody would use it
  (cd "$D/app" && python3 - "$D" <<'EOF'
import datetime, os, sys
sys.path.insert(0, os.path.join(os.getcwd(), "src"))
from parasang.timer.store import Store
from parasang.timer.timelog import Entry, TimeLog, new_id
from parasang.timer.focus import Focus
folder = sys.argv[1]
store, log = Store(os.path.join(folder, "data.json")), TimeLog(os.path.join(folder, "time.json"))
store.tasks                             # the day starts: tasks move on
start = datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(minutes=30)
log._insert(Entry(new_id(), "Written by the new one", None, start, 1500))
log.save()
store.set("size", "s")
store.save()
assert Focus(store, log).start("Still running", 25)
EOF
  )
}

install_old() {
  mkdir -p /tmp/old
  tar -xzf "$RELEASES/day-widget-v$1.tar.gz" -C /tmp/old
  DAY_WIDGET_LOCAL=1 bash "/tmp/old/day-widget-v$1/install.sh" --no-start
}

seed() { if [[ -d /libs ]]; then mkdir -p "$D"; cp -R /libs "$D/libs"; fi; }

# What happens when somebody clicks update: a program that is open, and a newer release.
updates_itself() {
  printf '%s\n' "── this version updates itself"
  local name="day-widget-v99.0.0"
  mkdir -p /tmp/newer
  tar -xzf "$RELEASES/day-widget-v$NEW.tar.gz" -C /tmp/newer
  mv "/tmp/newer/day-widget-v$NEW" "/tmp/newer/$name"
  grep -rl "^__version__ = \"$NEW\"" "/tmp/newer/$name" --include='*.py' \
    | xargs sed -i "s/^__version__ = .*/__version__ = \"99.0.0\"/"
  tar -czf "/tmp/newer/$name.tar.gz" -C /tmp/newer "$name"
  (cd /tmp/newer && sha256sum "$name.tar.gz" > SHA256SUMS)
  seed
  check "a first installation" command_line
  check "it is open" window "$NEW"
  check "it finds and installs the new version" python3 - "$D/app" <<'EOF'
import os, sys, urllib.error
sys.path.insert(0, os.path.join(sys.argv[1], "src"))
from parasang.system import updates

class GitHub:
    def open(self, request, timeout=None):
        if request.get_method() == "HEAD":
            to = {"Location": "https://github.com/Ahmed-Idani/day-widget/releases/tag/v99.0.0"}
            raise urllib.error.HTTPError(request.full_url, 302, "Found", to, None)
        return open("/tmp/newer/" + os.path.basename(request.full_url), "rb")

try:                                    # the open program may have asked the real GitHub already
    print("asked before:", open(os.path.join(sys.argv[1], "..", "last-check")).read())
    os.remove(os.path.join(sys.argv[1], "..", "last-check"))
except OSError:
    print("not asked before")
updater = updates.Updater(opener=GitHub())
assert updater.check(False) is None
assert updater.check(True) == "99.0.0"
assert updater.install(print) == ""
EOF
  check "the new one is open, the old one is closed" window 99.0.0
  check "it is on trial" test -e "$D/app/trial" -a -e "$D/app.previous"
  close || true
  command_line --purge >/dev/null
}

from() {
  local start="$1" old="$1" entry
  if [[ "$start" == "itself" ]]; then updates_itself; return; fi
  printf '%s\n' "── from $start"
  if [[ "$start" == "none" ]]; then
    seed
    check "a first installation" command_line
    check "it is open" window "$NEW"
    check "it opens at login" grep -q "^Exec=$START" "$LOGIN"
    check "nothing is on trial" test ! -e "$D/app/trial"
    check "a picture" "$START" --snapshot /tmp/shot.png
    check "it closes" close
    check "uninstall" command_line --uninstall
    check "it is gone" test ! -e "$START" -a ! -e "$D/app" -a ! -e "$MENU/$APP_ID.desktop"
    command_line --purge >/dev/null
    return
  fi
  [[ "$start" != "preview" ]] || old=0.4.1
  check "the old installer" install_old "$old"
  old_data "$old"
  seed
  if [[ "$start" == "preview" ]]; then          # as --new left it, without its 265 MB
    mkdir -p "$D/venv/bin"
    ln -s "$(command -v python3)" "$D/venv/bin/python"
    sed "s/^Name=.*/Name=Day (new)/" "$MENU/$APP_ID.desktop" > "$MENU/$APP_ID.New.desktop"
  fi
  case "$start" in                              # the login entry: removed, switched off, on
    0.3.0) rm "$LOGIN" ;;
    0.4.0) sed -i 's/enabled=true/enabled=false/' "$LOGIN" ;;
  esac
  entry="$(grep -E "^(Exec|X-)" "$LOGIN" 2>/dev/null || true)"
  login
  check "Day $old is open" window "$old"

  check "the install command" command_line
  check "the new one is open, Day is closed" window "$NEW"
  if [[ "$old" == 0.[23]* ]]; then
    check "history" history tasks
  else
    check "history" history old
  fi
  check "login entry as before" test "$(grep -E "^(Exec|X-)" "$LOGIN" 2>/dev/null || true)" = "$entry"
  check "one entry in the menu" test "$(grep -l "^Name=Parasang$" "$MENU"/*.desktop | wc -l)" = 1 \
    -a "$(find "$MENU" -name '*.desktop' | wc -l)" = 1
  check "a copy of the data" test -f "$D/backup/before-$NEW/data.json"
  check "it closes" close

  check "the new one writes" write_with_the_new_one
  sed -i '2i raise SystemExit("broken on purpose")' "$D/app/day_widget.py"
  login
  check "back to Day $old by itself" window "$old"
  if [[ "$old" == 0.[23]* ]]; then
    check "Day $old reads what the new one wrote" history tasks
  else
    check "Day $old reads what the new one wrote" history "old new"
  fi
  check "it closes" close

  check "updating again" command_line
  check "the new one is open" window "$NEW"
  check "history, and what was written in between" history new
  if [[ "$start" == "preview" ]]; then
    check "venv/ is still there" test -d "$D/venv"
    sleep 65
    check "after a minute it stays: no way back, no venv" \
      test ! -e "$D/app/trial" -a ! -e "$D/app.previous" -a ! -e "$D/venv"
    check "it is still open" window "$NEW"
  fi
  if [[ "$start" == "0.4.0" ]]; then            # half way through an update
    close || true
    mv "$D/app" "$D/app.new"
  fi
  check "uninstall" command_line --uninstall
  check "closed, and only the data is left" \
    test -z "$(running)$(find "$D" -mindepth 1 -maxdepth 1 ! -name '*.json' ! -name backup)" -a ! -e "$START"
  check "purge" command_line --purge
  check "nothing is left" test ! -e "$D" -a ! -e "$LOGIN" -a ! -e "$MENU/$APP_ID.desktop"
}

grep PRETTY_NAME /etc/os-release
echo "$(python3 --version), $(getconf GNU_LIBC_VERSION)"
[[ $# -gt 0 ]] || set -- none 0.2.0 0.3.0 0.4.0 0.4.1 preview itself
for start in "$@"; do from "$start"; done
exit $failed
