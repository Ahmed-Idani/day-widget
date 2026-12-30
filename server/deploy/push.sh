#!/usr/bin/env bash
# From your computer: send the committed server code and put it on testing.
#   DAY_SSH="ubuntu@host" DAY_KEY=~/.ssh/key server/deploy/push.sh
set -euo pipefail
cd "$(git rev-parse --show-toplevel)"
: "${DAY_SSH:?set DAY_SSH=user@host}"
SSH=(ssh -o BatchMode=yes); [[ -n "${DAY_KEY:-}" ]] && SSH+=(-i "$DAY_KEY" -o IdentitiesOnly=yes)
version="$(git rev-parse --short HEAD)"
git diff --quiet HEAD -- server || { echo "error: commit your changes in server/ first" >&2; exit 1; }
git archive HEAD server site docs assets pixel.py | "${SSH[@]}" "$DAY_SSH" "
  set -e; mkdir -p -m 700 ~/day; cd ~/day; rm -rf src; mkdir src; tar -x -C src
  install -m 755 src/server/deploy/day day; install -m 644 src/server/deploy/compose.yml compose.yml
  mkdir -p monitoring; cp -r src/server/deploy/monitoring/. monitoring/
  ./day build $version"
