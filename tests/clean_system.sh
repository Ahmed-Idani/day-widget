#!/usr/bin/env bash
# Parasang on a fresh system, for real: installed, updated, taken back, removed,
# and installed where Day was, as it was called up to 0.4. Run as root in a throwaway container, never on your computer:
#
#   bash tests/clean_system.sh releases DIR       # on your computer: git archives into DIR
#   docker run --rm -v DIR:/releases:ro ubuntu:24.04 bash /releases/clean_system.sh [START …]
#
# START is what was there before: none, day, or itself: this version updating from inside.
# All of them without one. PySide6 comes from PyPI, unless /libs holds a copy of the libs/
# folder from an earlier run.
# shellcheck disable=SC2317,SC2329  # check() calls the functions
set -euo pipefail

RELEASES=/releases
APP_ID="io.github.ahmed_idani.Parasang"

# ── on the computer: what GitHub would serve ───────────────────────────
if [[ "${1:-}" == "releases" ]]; then
  repo="$(cd "$(dirname "$0")/.." && pwd)"
  mkdir -p "$2"
  new="$(python3 -c 'import sys; sys.path.insert(0, sys.argv[1] + "/src"); from parasang.system import updates
print(updates.version_in(updates.HERE))' "$repo")"
  git -C "$repo" archive --format=tar.gz --prefix="parasang-v$new/" -o "$2/parasang-v$new.tar.gz" HEAD
  git -C "$repo" archive --format=tar.gz --prefix=day/ -o "$2/day.tar.gz" v0.4.1
  cp "$repo/install.sh" "$repo/tests/clean_system.sh" "$2/"
  echo "$new" > "$2/latest"
  (cd "$2" && sha256sum ./parasang-*.tar.gz | sed 's|\./||' > SHA256SUMS)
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
D="$HOME/.local/share/parasang"
DAY="$HOME/.local/share/day-widget"
START="$HOME/.local/bin/parasang"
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
version() { grep -rhoP '^__version__ = "\K[^"]+' "$D/app" --include='*.py' 2>/dev/null | head -1; }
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

day_data() {    # what somebody has after some weeks of Day
  python3 - "$DAY" <<'EOF'
import datetime, json, os, sys
folder = sys.argv[1]
os.makedirs(folder, exist_ok=True)
today = datetime.date.today()
days = {str(today - datetime.timedelta(days=d)): [
    {"id": f"t{d}-{i}", "title": f"Aufgabe {i} \u00e9\u00e8 \u2713 from day {d}", "prio": i % 3 + 1, "done": i < 3}
    for i in range(4)] for d in range(1, 40)}
with open(os.path.join(folder, "data.json"), "w") as f:
    json.dump({"days": days, "pos": [40, 60], "settings": {"theme": "nightshift"}}, f)
now = datetime.datetime.now(datetime.timezone.utc).replace(microsecond=0)
with open(os.path.join(folder, "time.json"), "w") as f:
    json.dump({"entries": [{"id": f"e{d}", "title": f"Work {d}", "secs": 1500,
                            "start": (now - datetime.timedelta(days=d)).isoformat()}
                           for d in range(1, 40)]}, f)
EOF
}

# Every task and every minute from day_data is there, read by the code in app/.
history() {
  python3 - "$D" <<'EOF'
import os, sys
folder = sys.argv[1]
sys.path.insert(0, os.path.join(folder, "app", "src"))
from parasang.timer.store import Store
from parasang.timer.timelog import TimeLog
days = Store(os.path.join(folder, "data.json")).data["days"]
titles = {t["title"] for day in days.values() for t in day}
wanted = {f"Aufgabe {i} \u00e9\u00e8 \u2713 from day {d}" for d in range(1, 40) for i in range(4)}
assert wanted <= titles, f"{len(wanted - titles)} tasks are gone"
names = {e.title for e in TimeLog(os.path.join(folder, "time.json")).entries}
assert {f"Work {d}" for d in range(1, 40)} <= names, names
EOF
}

seed() { if [[ -d /libs ]]; then mkdir -p "$D"; cp -R /libs "$D/libs"; fi; }

# What happens when somebody clicks update: a program that is open, and a newer release.
updates_itself() {
  printf '%s\n' "── this version updates itself"
  local name="parasang-v99.0.0"
  mkdir -p /tmp/newer
  tar -xzf "$RELEASES/parasang-v$NEW.tar.gz" -C /tmp/newer
  mv "/tmp/newer/parasang-v$NEW" "/tmp/newer/$name"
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
            to = {"Location": "https://github.com/Ahmed-Idani/parasang/releases/tag/v99.0.0"}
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
  check "it closes" close
  sed -i '2i raise SystemExit("broken on purpose")' "$D/app/src/parasang/__main__.py"
  login
  check "it breaks: back to $NEW by itself" window "$NEW"
  check "it closes" close
  check "installing again" command_line
  check "it is open" window "$NEW"
  sleep 65
  check "after a minute it stays: no way back" test ! -e "$D/app/trial" -a ! -e "$D/app.previous"
  check "it is still open" window "$NEW"
  close || true
  mv "$D/app" "$D/app.new"                      # as if an update was cut short
  check "uninstall" command_line --uninstall
  check "closed, and only the data is left" \
    test -z "$(running)$(find "$D" -mindepth 1 -maxdepth 1 ! -name '*.json' ! -name backup)" -a ! -e "$START"
  command_line --purge >/dev/null
}

first_installation() {
  printf '%s\n' "── nothing was there"
  seed
  check "a first installation" command_line
  check "it is open" window "$NEW"
  check "it opens at login" grep -q "^Exec=$START" "$LOGIN"
  check "nothing is on trial" test ! -e "$D/app/trial"
  check "a picture" "$START" --snapshot /tmp/shot.png
  check "it closes" close
  check "uninstall" command_line --uninstall
  check "it is gone" test ! -e "$START" -a ! -e "$D/app" -a ! -e "$MENU/$APP_ID.desktop"
  check "purge" command_line --purge
  check "nothing is left" test ! -e "$D" -a ! -e "$LOGIN" -a ! -e "$MENU/$APP_ID.desktop"
}

day_was_there() {
  printf '%s\n' "── Day 0.4.1 was there"
  tar -xzf "$RELEASES/day.tar.gz" -C /tmp
  check "the installer of Day" env DAY_WIDGET_LOCAL=1 bash /tmp/day/install.sh --no-start
  day_data
  setsid "$HOME/.local/bin/day-widget" >/tmp/day.log 2>&1 &
  check "Day is open" bash -c "for _ in \$(seq 80); do pgrep -f '$DAY/app/' && exit; sleep 0.25; done; exit 1"
  seed
  check "the install command" command_line
  check "the new one is open" window "$NEW"
  check "Day is closed" test -z "$(pgrep -f "$DAY/app/")"
  check "the history came along" history
  check "Day's program is gone, its files are not" test ! -e "$DAY/app" -a ! -e "$HOME/.local/bin/day-widget" \
    -a -f "$DAY/data.json" -a -f "$DAY/time.json"
  check "one entry in the menu, one at login" test "$(find "$MENU" "$(dirname "$LOGIN")" -name '*.desktop' | wc -l)" = 2
  check "it closes" close
  command_line --purge >/dev/null
  check "purge keeps the files of Day" test ! -e "$D" -a -f "$DAY/data.json"
}

grep PRETTY_NAME /etc/os-release
echo "$(python3 --version), $(getconf GNU_LIBC_VERSION)"
[[ $# -gt 0 ]] || set -- none day itself
for start in "$@"; do
  case "$start" in
    none) first_installation ;;
    day) day_was_there ;;
    itself) updates_itself ;;
    *) echo "there is none, day and itself, not $start"; exit 2 ;;
  esac
done
exit $failed
