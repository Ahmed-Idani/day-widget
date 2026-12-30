#!/usr/bin/env bash
# Decides if CI must run the slow jobs (GUI tests on a virtual screen and the
# fresh install check). Prints "true" or "false".
#
#   git diff --name-only HEAD^1 HEAD | bash .github/needs-gui.sh pull_request
#
# Only a pull request can skip them, and only when every changed file is known
# to be docs. Any other file, including a new kind of file, runs everything.
# Pushes to main, releases (workflow_call) and manual runs always run everything.
set -euo pipefail

event="${1:?usage: needs-gui.sh EVENT_NAME < changed-files}"
if [ "$event" != "pull_request" ]; then
  echo true
  exit 0
fi

gui=false
seen=0
while IFS= read -r f; do
  [ -n "$f" ] || continue
  seen=1
  case "$f" in
    *.md | LICENSE | LICENSE-MIT | docs/* | site/* | .github/ISSUE_TEMPLATE/* | .github/CODEOWNERS | .github/workflows/pages.yml) ;;
    *) gui=true ;;
  esac
done

# No file list at all means the diff did not work: run everything to be safe.
if [ "$seen" = 0 ]; then
  gui=true
fi
echo "$gui"
