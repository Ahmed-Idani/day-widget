#!/usr/bin/env bash
# Puts the install page together in one folder, ready for GitHub Pages.
#
#   bash site/build.sh /tmp/parasang-site
#   python3 -m http.server -d /tmp/parasang-site      # preview at http://localhost:8000
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
OUT="${1:?usage: bash site/build.sh OUT_DIR}"

mkdir -p "$OUT/art"
cp "$ROOT"/site/index.html "$ROOT"/site/day.css "$ROOT"/site/day.js "$OUT/"
cp "$ROOT"/site/art/* "$OUT/art/"
echo "Built the install page in $OUT"
