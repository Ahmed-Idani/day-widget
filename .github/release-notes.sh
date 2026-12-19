#!/usr/bin/env bash
# Prints one version's section of CHANGELOG.md (without its heading).
# Exit 1: no such version. Exit 2: the section still says "unreleased".
#   bash .github/release-notes.sh 0.3.0
set -euo pipefail
version="${1:?usage: release-notes.sh X.Y.Z}"
awk -v v="$version" '
  index($0, "## [" v "]") == 1 { on = 1; head = $0; next }
  on && /^## \[/ { exit }
  on && /^\[[^]]+\]: / { next }
  on { print }
  END { if (head == "") exit 1; if (head ~ /unreleased/) exit 2 }
' "$(dirname "$0")/../CHANGELOG.md"
