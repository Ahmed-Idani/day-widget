#!/usr/bin/env bash
# Day widget installer for Ubuntu (and other Debian-based GNOME desktops).
#
#   curl -fsSL https://raw.githubusercontent.com/Ahmed-Idani/day-widget/main/install.sh | bash
#
# Options (after `bash -s --` when piping):
#   --new         also set up the new interface, as a second app "Day (new)"
#   --uninstall   remove the app, keep your tasks
#   --purge       remove the app and your tasks
#   --no-start    install without launching it
#
# It installs the latest release. To pick something else:
#   DAY_WIDGET_VERSION=v0.3.0   install that release
#   DAY_WIDGET_BRANCH=main      install a branch (newest code, not a release)
set -euo pipefail

{ # bash reads up to the closing brace before it runs anything: half a download does nothing

REPO="Ahmed-Idani/day-widget"
BRANCH="${DAY_WIDGET_BRANCH:-}"
VERSION="${DAY_WIDGET_VERSION:-}"
APP_ID="io.github.ahmed_idani.DayWidget"

DATA_HOME="${XDG_DATA_HOME:-$HOME/.local/share}"
CONFIG_HOME="${XDG_CONFIG_HOME:-$HOME/.config}"
APP_DIR="$DATA_HOME/day-widget/app"
BIN="$HOME/.local/bin/day-widget"
DESKTOP_FILE="$DATA_HOME/applications/$APP_ID.desktop"
AUTOSTART_FILE="$CONFIG_HOME/autostart/$APP_ID.desktop"
ICON_FILE="$DATA_HOME/icons/hicolor/scalable/apps/$APP_ID.svg"
VENV="$DATA_HOME/day-widget/venv"                                 # only with --new
NEW_DESKTOP_FILE="$DATA_HOME/applications/$APP_ID.New.desktop"    # only with --new
LOCK_FILE="$HOME/.local/share/day-widget/data.json.lock"          # day/onlyone.py

bold() { printf '\033[1m%s\033[0m\n' "$*"; }
info() { printf '  \033[38;5;208m•\033[0m %s\n' "$*"; }
fail() { printf '\033[31merror:\033[0m %s\n' "$*" >&2; exit 1; }

# Asks a running Day to close, and waits: the new interface still saves the
# time it is tracking, which must not happen after its folder was removed.
stop_running() {
  pkill -f "$APP_DIR/day_widget.py" 2>/dev/null || return 0
  for _ in $(seq 50); do
    pgrep -f "$APP_DIR/day_widget.py" >/dev/null 2>&1 || return 0
    sleep 0.1
  done
  pkill -KILL -f "$APP_DIR/day_widget.py" 2>/dev/null || true
}

uninstall() {
  bold "Removing Day widget"
  stop_running
  rm -rf "$APP_DIR" "$VENV"
  rm -f "$BIN" "$DESKTOP_FILE" "$NEW_DESKTOP_FILE" "$AUTOSTART_FILE" "$ICON_FILE" "$LOCK_FILE"
  if [[ "${1:-}" == "purge" ]]; then
    rm -rf "$DATA_HOME/day-widget"
    info "Removed the app and your tasks."
  else
    info "Removed the app. Your tasks are still in $DATA_HOME/day-widget/data.json"
  fi
  exit 0
}

START=1
NEW=0
for arg in "$@"; do
  case "$arg" in
    --uninstall) uninstall ;;
    --purge) uninstall purge ;;
    --no-start) START=0 ;;
    --new) NEW=1 ;;
    -h|--help) sed -n '2,14p' "$0" 2>/dev/null || true; exit 0 ;;
    *) fail "unknown option: $arg" ;;
  esac
done

[[ "$(id -u)" -eq 0 ]] && fail "run this as your normal user, not with sudo (it asks for sudo only to install packages)."
[[ "$(uname -s)" == "Linux" ]] || fail "Day is a Linux desktop widget."

# Before anything is changed: Debian and Ubuntu ship Python without venv.
if [[ "$NEW" -eq 1 ]] && ! python3 -c 'import ensurepip, venv' 2>/dev/null; then
  if command -v apt-get >/dev/null; then
    fail "the new interface needs python3-venv. Run: sudo apt install python3-venv   then run this again."
  fi
  fail "the new interface needs Python's venv and ensurepip modules. Install them, then run this again."
fi

bold "Installing Day widget"

# ── 1. system packages: Python GTK 3 bindings ──────────────────────────
have_deps() {
  python3 - <<'PY' 2>/dev/null
import gi
gi.require_version("Gtk", "3.0")
gi.require_version("PangoCairo", "1.0")
from gi.repository import Gtk, PangoCairo
import cairo
PY
}

if have_deps; then
  info "GTK bindings already installed"
else
  PKGS=(python3 python3-gi python3-gi-cairo gir1.2-gtk-3.0)
  if command -v apt-get >/dev/null; then
    info "Installing ${PKGS[*]} (needs your password)"
    sudo apt-get update -qq
    sudo DEBIAN_FRONTEND=noninteractive apt-get install -y -qq "${PKGS[@]}" >/dev/null
  elif command -v dnf >/dev/null; then
    info "Installing GTK bindings with dnf (needs your password)"
    sudo dnf install -y -q python3-gobject python3-cairo gtk3
  elif command -v pacman >/dev/null; then
    info "Installing GTK bindings with pacman (needs your password)"
    sudo pacman -S --needed --noconfirm python-gobject python-cairo gtk3
  else
    fail "install Python GObject + GTK 3 + pycairo with your package manager, then rerun."
  fi
  have_deps || fail "GTK bindings still missing after install."
fi

# ── 2. app files ───────────────────────────────────────────────────────
# Prints the latest release's tag (e.g. v0.3.0), or nothing if there is none.
# github.com/<repo>/releases/latest redirects to /releases/tag/<tag>, or to
# /releases when there is no release yet. No API token or jq needed.
latest_release() {
  local url tag
  url="$(curl -fsSLI -o /dev/null -w '%{url_effective}' \
    "https://github.com/$REPO/releases/latest" 2>/dev/null)" || return 0
  [[ "$url" == */releases/tag/* ]] || return 0
  tag="${url##*/releases/tag/}"
  if [[ "$tag" =~ ^[A-Za-z0-9._-]+$ ]]; then
    printf '%s\n' "$tag"
  fi
}

SRC=""
SELF_DIR=""
if [[ -n "${BASH_SOURCE[0]:-}" && -f "${BASH_SOURCE[0]}" ]]; then
  SELF_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
fi
if [[ -n "$SELF_DIR" && -f "$SELF_DIR/day_widget.py" && -f "$SELF_DIR/day_core.py" && -d "$SELF_DIR/.git" || -n "${DAY_WIDGET_LOCAL:-}" ]]; then
  SRC="$SELF_DIR"                         # running from a git clone
  info "Using files from $SRC"
else
  command -v curl >/dev/null || fail "curl is needed (sudo apt install curl)."
  TMP="$(mktemp -d)"
  trap 'rm -rf "$TMP"' EXIT
  [[ -n "$BRANCH" && -n "$VERSION" ]] && fail "set DAY_WIDGET_VERSION or DAY_WIDGET_BRANCH, not both."
  if [[ -z "$BRANCH" && -z "$VERSION" ]]; then
    VERSION="$(latest_release)"
    if [[ -z "$VERSION" ]]; then
      info "No release found, installing the main branch instead"
      BRANCH="main"
    fi
  fi
  if [[ -n "$VERSION" ]]; then
    info "Downloading Day $VERSION"
    # The very archive the release was tested with, and its checksum, as in updates.py.
    NAME="day-widget-$VERSION.tar.gz"
    URL="https://github.com/$REPO/releases/download/$VERSION"
    for f in "$NAME" SHA256SUMS; do
      curl -fsSL -o "$TMP/$f" "$URL/$f" || fail "could not download $URL/$f"
    done
    SUM="$(sha256sum "$TMP/$NAME" | cut -d' ' -f1)"
    grep -qFx "$SUM  $NAME" "$TMP/SHA256SUMS" \
      || fail "the download is damaged: its checksum is wrong. Nothing was changed. Try again."
    tar -xzf "$TMP/$NAME" -C "$TMP" || fail "could not unpack $NAME"
  else
    info "Downloading $REPO@$BRANCH (a branch, not a release)"
    URL="https://github.com/$REPO/archive/refs/heads/$BRANCH.tar.gz"
    curl -fsSL "$URL" | tar -xz -C "$TMP" || fail "could not download $URL"
  fi
  SRC="$(find "$TMP" -mindepth 1 -maxdepth 1 -type d | head -1)"
  [[ -f "$SRC/day_widget.py" ]] || fail "download looks wrong (no day_widget.py)."
fi

# Copies the files MANIFEST.txt lists (one path or glob per line) into a fresh
# app folder. The in-app updater (updates.py) reads the same list. Releases
# without a MANIFEST.txt (0.3.0 and older) install their top-level *.py files.
# Only app/ is replaced: data.json and venv/ next to it are left alone.
install_app_files() {
  local src="$1" dest="$2" line f
  shopt -s globstar nullglob
  rm -rf "$dest"
  mkdir -p "$dest"
  if [[ -f "$src/MANIFEST.txt" && ! -L "$src/MANIFEST.txt" ]]; then
    while IFS= read -r line || [[ -n "$line" ]]; do
      line="${line%%#*}"
      line="${line//[[:space:]]/}"
      [[ -z "$line" ]] && continue
      if [[ ! "$line" =~ ^[A-Za-z0-9_*?-][A-Za-z0-9._*?/-]*$ \
            || "$line" == *"/."* || "$line" == *"//"* || "$line" == */ ]]; then
        fail "MANIFEST.txt has a line that is not a safe relative path: $line"
      fi
      # $line is a glob on purpose: it must stay unquoted.
      for f in "$src"/$line; do
        [[ -f "$f" && ! -L "$f" ]] || continue
        install -D -m 644 "$f" "$dest/${f#"$src"/}"
      done
    done < "$src/MANIFEST.txt"
    install -m 644 "$src/MANIFEST.txt" "$dest/MANIFEST.txt"
  else
    for f in "$src"/*.py; do
      [[ -f "$f" && ! -L "$f" ]] || continue
      install -m 644 "$f" "$dest/"
    done
  fi
  shopt -u globstar nullglob
  [[ -f "$dest/day_widget.py" ]] || fail "download looks wrong (no day_widget.py)."
  chmod 755 "$dest/day_widget.py"
}

stop_running
mkdir -p "$(dirname "$BIN")" "$(dirname "$DESKTOP_FILE")" \
         "$(dirname "$AUTOSTART_FILE")" "$(dirname "$ICON_FILE")"
install_app_files "$SRC" "$APP_DIR"
install -m 644 "$SRC/assets/day-widget.svg" "$ICON_FILE"

cat > "$BIN" <<EOF
#!/bin/sh
exec /usr/bin/env python3 "$APP_DIR/day_widget.py" "\$@"
EOF
chmod 755 "$BIN"

# ── 3. app menu entry + start at login ─────────────────────────────────
write_desktop() {   # FILE [NAME ARGUMENT]
  cat > "$1" <<EOF
[Desktop Entry]
Type=Application
Name=${2:-Day}
GenericName=Today's tasks
Comment=A small widget for today's tasks, by priority
Exec=$BIN${3:+ $3}
Icon=$APP_ID
Terminal=false
Categories=Utility;
Keywords=todo;tasks;widget;planner;
StartupNotify=false
EOF
}
write_desktop "$DESKTOP_FILE"
write_desktop "$AUTOSTART_FILE"
echo "X-GNOME-Autostart-enabled=true" >> "$AUTOSTART_FILE"
if command -v update-desktop-database >/dev/null; then
  update-desktop-database -q "$(dirname "$DESKTOP_FILE")" || true
fi
if command -v gtk-update-icon-cache >/dev/null; then
  gtk-update-icon-cache -q -t "$DATA_HOME/icons/hicolor" 2>/dev/null || true
fi

info "Added \"Day\" to your apps and to startup"

# ── 4. the new interface (only with --new, or when it is there already) ──
# Libraries PySide6 needs from the system and doesn't find, one per line.
missing_libraries() {
  local qt
  qt="$(echo "$VENV"/lib/python3*/site-packages/PySide6)"
  ldd "$qt"/QtWidgets.abi3.so "$qt"/QtNetwork.abi3.so "$qt"/Qt/plugins/platforms/libqxcb.so \
    2>/dev/null | awk '/not found/ { print $1 }' | sort -u
}

install_libraries() {
  [[ -n "$(missing_libraries)" ]] || return 0
  if command -v apt-get >/dev/null; then
    info "Installing the system libraries Qt needs (needs your password)"
    sudo apt-get update -qq || true
    sudo DEBIAN_FRONTEND=noninteractive apt-get install -y -qq --no-install-recommends \
      libxcb-cursor0 libxcb-icccm4 libxcb-image0 libxcb-keysyms1 libxcb-render-util0 \
      libxcb-shape0 libxcb-xinerama0 libxcb-xkb1 libxkbcommon-x11-0 libegl1 libgl1 \
      libdbus-1-3 libfontconfig1 libgssapi-krb5-2 >/dev/null || true
  elif command -v dnf >/dev/null; then
    info "Installing the system libraries Qt needs (needs your password)"
    sudo dnf install -y -q xcb-util-cursor xcb-util-wm xcb-util-image xcb-util-keysyms \
      xcb-util-renderutil libxkbcommon-x11 libglvnd-egl libglvnd-glx || true
  elif command -v pacman >/dev/null; then
    info "Installing the system libraries Qt needs (needs your password)"
    sudo pacman -S --needed --noconfirm xcb-util-cursor xcb-util-wm xcb-util-image \
      xcb-util-keysyms xcb-util-renderutil libxkbcommon-x11 libglvnd || true
  fi
  local missing
  missing="$(missing_libraries | paste -sd ' ')"
  [[ -z "$missing" ]] || { info "Qt still misses these system libraries: $missing"; return 1; }
}

# Installs exactly what requirements.txt pins, checksums included. A copy of the
# file stays in the venv, so Day can tell when an update wants other versions.
fill_venv() {
  local wanted="$APP_DIR/requirements.txt"
  if cmp -s "$wanted" "$VENV/requirements.txt" \
      && "$VENV/bin/python" -c 'import PySide6' 2>/dev/null; then
    return 0
  fi
  info "Downloading what the new interface runs on (PySide6, about 85 MB)"
  "$VENV/bin/python" -m pip install -q --disable-pip-version-check --only-binary :all: \
    --require-hashes -r "$wanted" || return 1
  cp "$wanted" "$VENV/requirements.txt"
}

setup_new() {
  if [[ ! -f "$APP_DIR/day/preview.py" || ! -f "$APP_DIR/requirements.txt" ]]; then
    info "This version of Day does not have the new interface yet."
    rm -f "$NEW_DESKTOP_FILE"
    return 1
  fi
  # Missing, or made by a Python that is gone (a new Ubuntu version): make it afresh.
  if ! "$VENV/bin/python" -m pip --version >/dev/null 2>&1; then
    python3 -m venv --clear "$VENV" || { rm -rf "$VENV"; return 1; }
  fi
  fill_venv || { info "Could not download them. Check your connection and run this again."; return 1; }
  install_libraries || return 1
  write_desktop "$NEW_DESKTOP_FILE" "Day (new)" --new
  info "Added \"Day (new)\" to your apps. Same tasks; opening one Day closes the other."
}

NEW_FAILED=0
if [[ "$NEW" -eq 1 ]]; then
  setup_new || NEW_FAILED=1
elif [[ -e "$NEW_DESKTOP_FILE" ]]; then
  # Set up earlier: a plain update keeps it working. It must not break the update.
  if [[ ! -f "$APP_DIR/day/preview.py" ]]; then
    info "This version of Day does not have the new interface: removing \"Day (new)\""
    rm -f "$NEW_DESKTOP_FILE"
  elif ! fill_venv 2>/dev/null; then
    info "\"Day (new)\" could not be updated. Run this again with --new to repair it."
  fi
fi

# ── 5. launch ──────────────────────────────────────────────────────────
if [[ "$START" -eq 1 && -n "${DISPLAY:-}${WAYLAND_DISPLAY:-}" ]]; then
  nohup "$BIN" >/dev/null 2>&1 &
  disown || true
  info "Started. Minimise your windows (Super+D) to see it."
fi

if [[ "$NEW_FAILED" -eq 1 ]]; then
  fail "the new interface is not set up (see above). Day itself is installed and works as before."
fi

bold "Done ✓"
echo "  Remove it any time with:"
echo "  curl -fsSL https://raw.githubusercontent.com/$REPO/main/install.sh | bash -s -- --uninstall"
exit 0
}
