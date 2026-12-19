#!/usr/bin/env bash
# Day widget installer for Ubuntu (and other Debian-based GNOME desktops).
#
#   curl -fsSL https://raw.githubusercontent.com/Ahmed-Idani/day-widget/main/install.sh | bash
#
# Options (after `bash -s --` when piping):
#   --uninstall   remove the app, keep your tasks
#   --purge       remove the app and your tasks
#   --no-start    install without launching it
#
# It installs the latest release. To pick something else:
#   DAY_WIDGET_VERSION=v0.3.0   install that release
#   DAY_WIDGET_BRANCH=main      install a branch (newest code, not a release)
set -euo pipefail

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

bold() { printf '\033[1m%s\033[0m\n' "$*"; }
info() { printf '  \033[38;5;208m•\033[0m %s\n' "$*"; }
fail() { printf '\033[31merror:\033[0m %s\n' "$*" >&2; exit 1; }

stop_running() {
  pkill -f "$APP_DIR/day_widget.py" 2>/dev/null || true
}

uninstall() {
  bold "Removing Day widget"
  stop_running
  rm -rf "$APP_DIR"
  rm -f "$BIN" "$DESKTOP_FILE" "$AUTOSTART_FILE" "$ICON_FILE"
  if [[ "${1:-}" == "purge" ]]; then
    rm -rf "$DATA_HOME/day-widget"
    info "Removed the app and your tasks."
  else
    info "Removed the app. Your tasks are still in $DATA_HOME/day-widget/data.json"
  fi
  exit 0
}

START=1
for arg in "$@"; do
  case "$arg" in
    --uninstall) uninstall ;;
    --purge) uninstall purge ;;
    --no-start) START=0 ;;
    -h|--help) sed -n '2,15p' "$0" 2>/dev/null || true; exit 0 ;;
    *) fail "unknown option: $arg" ;;
  esac
done

[[ "$(id -u)" -eq 0 ]] && fail "run this as your normal user, not with sudo (it asks for sudo only to install packages)."
[[ "$(uname -s)" == "Linux" ]] || fail "Day is a Linux desktop widget."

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
    URL="https://github.com/$REPO/archive/refs/tags/$VERSION.tar.gz"
  else
    info "Downloading $REPO@$BRANCH (a branch, not a release)"
    URL="https://github.com/$REPO/archive/refs/heads/$BRANCH.tar.gz"
  fi
  curl -fsSL "$URL" | tar -xz -C "$TMP" || fail "could not download $URL"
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
write_desktop() {
  cat > "$1" <<EOF
[Desktop Entry]
Type=Application
Name=Day
GenericName=Today's tasks
Comment=A small widget for today's tasks, by priority
Exec=$BIN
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

# ── 4. launch ──────────────────────────────────────────────────────────
if [[ "$START" -eq 1 && -n "${DISPLAY:-}${WAYLAND_DISPLAY:-}" ]]; then
  nohup "$BIN" >/dev/null 2>&1 &
  disown || true
  info "Started. Minimise your windows (Super+D) to see it."
fi

bold "Done ✓"
echo "  Remove it any time with:"
echo "  curl -fsSL https://raw.githubusercontent.com/$REPO/main/install.sh | bash -s -- --uninstall"
