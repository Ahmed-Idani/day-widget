#!/usr/bin/env bash
# Installs Parasang (it was called Day before), or updates it. For Linux.
#
#   curl -fsSL https://raw.githubusercontent.com/Ahmed-Idani/day-widget/main/install.sh | bash
#
# Options (after `bash -s --` when piping):
#   --uninstall   remove the app; asks if your history should go too
#   --purge       remove the app and your history, without asking
#   --no-start    install without opening it
#
# It installs the latest release. To pick something else:
#   DAY_WIDGET_VERSION=v1.0.0   install that release
#   DAY_WIDGET_BRANCH=main      install a branch (newest code, not a release)
#
# This script downloads the release and checks it. The release then installs
# itself: src/parasang/system/install.py, which changes nothing until the new version was tried.
set -euo pipefail

{ # bash reads up to the closing brace before it runs anything: half a download does nothing

REPO="Ahmed-Idani/day-widget"
BRANCH="${DAY_WIDGET_BRANCH:-}"
VERSION="${DAY_WIDGET_VERSION:-}"
APP_ID="io.github.ahmed_idani.DayWidget"
UNCHANGED="Nothing was changed."
MAIN="day_widget.py"                            # what starts a release (MAIN in src/parasang/system/updates.py)
OLD_MAIN="day_widget.py"                        # the same up to 0.4.1

DATA_HOME="${XDG_DATA_HOME:-$HOME/.local/share}"
CONFIG_HOME="${XDG_CONFIG_HOME:-$HOME/.config}"
ROOT="$DATA_HOME/day-widget"                    # the app; src/parasang/system/install.py says what is in it
DATA="$HOME/.local/share/day-widget"            # the history: the same, unless XDG_DATA_HOME is set
APP_DIR="$ROOT/app"

bold() { printf '\033[1m%s\033[0m\n' "$*"; }
info() { printf '  \033[38;5;208m•\033[0m %s\n' "$*"; }
fail() { printf '\033[31merror:\033[0m %s\n' "$*" >&2; exit 1; }

# ── removing it ────────────────────────────────────────────────────────

# The process ids of the installed program: "python… APP_DIR/MAIN", nothing else.
running() {
  local p words
  for p in /proc/[0-9]*; do
    [[ -O "$p" ]] || continue
    words=()
    { mapfile -d '' -t words < "$p/cmdline"; } 2>/dev/null || continue
    if [[ "${words[0]:-}" == *python* \
          && ( "${words[1]:-}" == "$APP_DIR/$MAIN" || "${words[1]:-}" == "$APP_DIR/$OLD_MAIN" ) ]]; then
      echo "${p#/proc/}"
    fi
  done
}

# Asks it to close, and waits: it still saves the time it is counting.
stop_running() {
  local pid
  for pid in $(running); do kill "$pid" 2>/dev/null || true; done
  for _ in $(seq 100); do
    [[ -n "$(running)" ]] || return 0
    sleep 0.1
  done
  for pid in $(running); do kill -KILL "$pid" 2>/dev/null || true; done
}

uninstall() {
  bold "Removing Parasang"
  local history="keep" answer=""
  if [[ "${1:-}" == "purge" ]]; then
    history="delete"
  elif { exec 3<>/dev/tty; } 2>/dev/null; then       # piped into bash: stdin is this script
    printf '  Delete your history and settings too? They can not be brought back. [y/N] ' >&3
    read -r answer <&3 || true
    exec 3>&-
    [[ ! "$answer" =~ ^[Yy]([Ee][Ss])?$ ]] || history="delete"
  fi
  stop_running
  # Every name that any version, or an update that was cut short, may have left.
  rm -rf "$APP_DIR" "$APP_DIR".* "$ROOT/libs" "$ROOT/venv" "$ROOT/update"
  rm -f "$ROOT/update.lock" "$ROOT/last-check" "$DATA/data.json.lock" "$HOME/.local/bin/day-widget" \
    "$DATA_HOME/applications/$APP_ID.desktop" "$DATA_HOME/applications/$APP_ID.New.desktop" \
    "$CONFIG_HOME/autostart/$APP_ID.desktop" "$DATA_HOME/icons/hicolor/scalable/apps/$APP_ID.svg"
  if [[ "$history" == "delete" ]]; then
    rm -rf "$ROOT" "$DATA"
    info "Removed the app, your history and your settings."
  else
    rmdir "$ROOT" 2>/dev/null || true
    info "Removed the app. Your history is still in $DATA"
  fi
  exit 0
}

START=()
for arg in "$@"; do
  case "$arg" in
    --uninstall) uninstall ;;
    --purge) uninstall purge ;;
    --no-start) START=(--no-start) ;;
    --new) ;;                                   # was the preview in 0.4; now it is the app
    -h|--help) sed -n '2,16p' "$0" 2>/dev/null || true; exit 0 ;;
    *) fail "unknown option: $arg" ;;
  esac
done

# ── looking first ──────────────────────────────────────────────────────

[[ "$(id -u)" -ne 0 ]] || fail "run this as your normal user, not with sudo (it asks for sudo only to install packages)."
[[ "$(uname -s)" == "Linux" ]] || fail "this installer is for Linux."

# The system's Python first: another one in the PATH may be gone tomorrow.
PYTHON=""
for p in /usr/bin/python3 python3; do
  if "$p" -c 'import sys, ssl, zipfile, tarfile, fcntl; sys.exit(sys.version_info < (3, 10))' 2>/dev/null; then
    PYTHON="$p"
    break
  fi
done
if [[ -z "$PYTHON" ]]; then
  have="$(python3 -c 'import platform; print("this system has", platform.python_version())' 2>/dev/null \
    || echo "this system has none")"
  fail "Parasang needs Python 3.10 or newer, $have. $UNCHANGED"
fi

bold "Installing Parasang"

# ── getting the release ────────────────────────────────────────────────

# Prints the latest release's tag (e.g. v1.0.0), or nothing without a connection.
# github.com/<repo>/releases/latest redirects to /releases/tag/<tag>. No API token or jq needed.
latest_release() {
  local url tag
  url="$(curl -fsSLI --connect-timeout 20 -o /dev/null -w '%{url_effective}' \
    "https://github.com/$REPO/releases/latest" 2>/dev/null)" || return 0
  [[ "$url" == */releases/tag/* ]] || return 0
  tag="${url##*/releases/tag/}"
  if [[ "$tag" =~ ^[A-Za-z0-9._-]+$ ]]; then
    printf '%s\n' "$tag"
  fi
}

# Gives up on a connection that stands still for 30 seconds.
get() { curl -fsSL --connect-timeout 20 --speed-limit 1 --speed-time 30 "$@"; }

SRC=""
SELF_DIR=""
if [[ -n "${BASH_SOURCE[0]:-}" && -f "${BASH_SOURCE[0]}" ]]; then
  SELF_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
fi
if [[ -n "$SELF_DIR" && -f "$SELF_DIR/$MAIN" && ( -e "$SELF_DIR/.git" || -n "${DAY_WIDGET_LOCAL:-}" ) ]]; then
  SRC="$SELF_DIR"                         # running from a git clone
  info "Using the files in $SRC"
else
  command -v curl >/dev/null || fail "curl is needed (sudo apt install curl). $UNCHANGED"
  [[ -z "$BRANCH" || -z "$VERSION" ]] || fail "set DAY_WIDGET_VERSION or DAY_WIDGET_BRANCH, not both."
  TMP="$(mktemp -d)"
  trap 'rm -rf "$TMP"' EXIT
  if [[ -z "$BRANCH" && -z "$VERSION" ]]; then
    VERSION="$(latest_release)"
    [[ -n "$VERSION" ]] || fail "Could not reach GitHub. $UNCHANGED Check your connection and try again."
  fi
  if [[ -n "$VERSION" ]]; then
    info "Downloading $VERSION"
    # The very archive the release was tested with, and its checksum, as in src/parasang/system/updates.py.
    URL="https://github.com/$REPO/releases/download/$VERSION"
    get -o "$TMP/SHA256SUMS" "$URL/SHA256SUMS" || fail "Could not download $URL/SHA256SUMS. $UNCHANGED"
    LINE="$(grep -E -- "^[0-9a-f]{64}  [A-Za-z0-9._-]+-${VERSION//./[.]}[.]tar[.]gz\$" "$TMP/SHA256SUMS" | head -1)" \
      || fail "the release has no checksum for its files. $UNCHANGED"
    NAME="${LINE:66}"
    get -o "$TMP/$NAME" "$URL/$NAME" || fail "Could not download $URL/$NAME. $UNCHANGED"
    (cd "$TMP" && sha256sum --check --status <<< "$LINE") \
      || fail "the download is damaged: its checksum is wrong. $UNCHANGED Try again."
    tar -xzf "$TMP/$NAME" -C "$TMP" || fail "could not unpack $NAME. $UNCHANGED"
  else
    info "Downloading $REPO@$BRANCH (a branch, not a release)"
    URL="https://github.com/$REPO/archive/refs/heads/$BRANCH.tar.gz"
    get "$URL" | tar -xz -C "$TMP" || fail "Could not download $URL. $UNCHANGED"
  fi
  SRC="$(find "$TMP" -mindepth 1 -maxdepth 1 -type d | head -1)"
  [[ -n "$SRC" && ( -f "$SRC/$MAIN" || -f "$SRC/$OLD_MAIN" ) ]] || fail "the download looks wrong. $UNCHANGED"
fi

# Versions before 1.0 had another way to install, and bring it along.
if grep -qs '^__version__ = "0[.]' "$SRC/$OLD_MAIN"; then
  DAY_WIDGET_LOCAL=1 bash "$SRC/install.sh" ${START[@]+"${START[@]}"}
  exit 0
fi

# ── installing it ──────────────────────────────────────────────────────

# The system libraries Qt needs. The only step that asks for the password.
install_packages() {
  info "Installing the system libraries Qt needs (asks for your password)"
  if command -v apt-get >/dev/null; then
    sudo apt-get update -qq || true
    sudo DEBIAN_FRONTEND=noninteractive apt-get install -y -qq --no-install-recommends \
      libxcb-cursor0 libxcb-icccm4 libxcb-image0 libxcb-keysyms1 libxcb-render-util0 \
      libxcb-shape0 libxcb-xinerama0 libxcb-xkb1 libxkbcommon-x11-0 libegl1 libgl1 \
      libdbus-1-3 libfontconfig1 libgssapi-krb5-2 libglib2.0-0 >/dev/null
  elif command -v dnf >/dev/null; then
    sudo dnf install -y -q xcb-util-cursor xcb-util-wm xcb-util-image xcb-util-keysyms \
      xcb-util-renderutil libxkbcommon-x11 libglvnd-egl libglvnd-glx fontconfig dbus-libs \
      krb5-libs glib2
  elif command -v pacman >/dev/null; then
    sudo pacman -S --needed --noconfirm xcb-util-cursor xcb-util-wm xcb-util-image \
      xcb-util-keysyms xcb-util-renderutil libxkbcommon-x11 libglvnd fontconfig dbus krb5 glib2
  else
    return 1
  fi
}

run_release() { "$PYTHON" "$SRC/$MAIN" --install ${START[@]+"${START[@]}"} </dev/null; }

code=0
run_release || code=$?
if [[ "$code" -eq 3 ]]; then
  install_packages || fail "install them with your package manager and run this again. $UNCHANGED"
  code=0
  run_release || code=$?
fi
[[ "$code" -eq 0 ]] || exit "$code"

if [[ ${#START[@]} -eq 0 && -n "${DISPLAY:-}${WAYLAND_DISPLAY:-}" ]]; then
  info "It is open. Minimise your windows (Super+D) to see it."
else
  info "You find Parasang in your apps."
fi
bold "Done ✓"
echo "  Remove it any time with:"
echo "  curl -fsSL https://raw.githubusercontent.com/$REPO/main/install.sh | bash -s -- --uninstall"
exit 0
}
