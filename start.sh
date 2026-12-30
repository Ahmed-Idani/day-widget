#!/bin/sh
# Starts Parasang: this is ~/.local/bin/day-widget, written by src/parasang/system/install.py.
#
# An update is on trial (app/trial) until it has run for a minute. A new version
# that crashes, or that never got that far in three starts, is swapped for the
# one before it. This also repairs an update that was cut short.
root=@ROOT@
python=@PYTHON@
app="$root/app"
previous="$root/app.previous"
[ -x "$python" ] || python=python3

# The file that starts the version in a folder. Versions may keep it in other places.
main_in() {
  for name in @MAIN@ @OLD_MAIN@; do
    if [ -f "$1/$name" ]; then echo "$1/$name"; return 0; fi
  done
  return 1
}

tell() {
  echo "$1" >&2
  if command -v notify-send >/dev/null; then notify-send -a Parasang Parasang "$1" || true; fi
}

go_back() {
  main_in "$previous" >/dev/null || return 1
  if [ -e "$app" ]; then
    rm -rf "$root/app.failed"
    mv "$app" "$root/app.failed" || return 1
  fi
  mv "$previous" "$app"
}

# X11 programs end with an error when the desktop goes away at a logout.
screen_is_gone() {
  sleep 2
  case "${DISPLAY:-}" in
    :*) number="${DISPLAY#:}"; [ ! -S "/tmp/.X11-unix/X${number%%.*}" ] ;;
    *) return 1 ;;
  esac
}

if ! main_in "$app" >/dev/null && ! go_back; then
  tell "Parasang is not completely installed. Run the install command again."
  exit 1
fi

# Somebody who clicks the icon five times makes one try, not five: the first holds this lock.
alone() {
  exec 9< "$app/trial"
  ! command -v flock >/dev/null || flock -n 9
}

if [ -f "$app/trial" ] && main_in "$previous" >/dev/null && { [ $# -eq 0 ] || [ "$1" = --new ]; } && alone; then
  starts="$(cat "$app/trial")"
  case "$starts" in [0-9]) ;; *) starts=0 ;; esac
  if [ "$starts" -lt 3 ]; then
    echo $((starts + 1)) > "$app/trial"
    code=0
    "$python" "$(main_in "$app")" "$@" 2> "$app/errors.txt" 9>&- || code=$?
    case "$code" in
      0 | 75)               # closed, or another one is open: says nothing about this version
        [ ! -f "$app/trial" ] || echo "$starts" > "$app/trial"
        exit 0 ;;
      129 | 130 | 137 | 143) exit "$code" ;;       # stopped from outside: this start counts
    esac
    # It ran for a minute, so what broke is not the update.
    [ -f "$app/trial" ] || exit "$code"
    if screen_is_gone; then exit "$code"; fi
  fi
  if go_back; then tell "The new Parasang did not start, so the old one is back. Nothing is lost."; fi
fi

exec "$python" "$(main_in "$app")" "$@" 9>&-
