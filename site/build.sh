#!/usr/bin/env bash
# Puts the install page together in one folder, ready for GitHub Pages.
#
#   bash site/build.sh /tmp/day-site
#   python3 -m http.server -d /tmp/day-site      # preview at http://localhost:8000
#
# The page uses the screenshots in docs/, the app icon and the 5×7 font from
# pixel.py as they are, so nothing is stored twice: this script copies them
# next to the page and writes the font out as font.js.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
OUT="${1:?usage: bash site/build.sh OUT_DIR}"

mkdir -p "$OUT/docs"
cp "$ROOT"/site/index.html "$ROOT"/site/style.css "$ROOT"/site/app.js "$OUT/"
cp "$ROOT"/docs/*.png "$ROOT"/docs/*.gif "$OUT/docs/"
cp "$ROOT/assets/day-widget.svg" "$OUT/favicon.svg"
python3 - "$ROOT" > "$OUT/font.js" <<'PY'
import json
import sys

sys.path.insert(0, sys.argv[1])
import pixel

font = {"glyphs": pixel.FONT, "width": pixel.GLYPH_W,
        "height": pixel.GLYPH_H, "advance": pixel.ADVANCE}
print("// Written by site/build.sh from pixel.py. Don't edit.")
print("window.DAY_FONT = " + json.dumps(font, sort_keys=True) + ";")
PY
echo "Built the install page in $OUT"
