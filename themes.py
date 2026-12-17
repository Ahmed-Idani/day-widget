"""Colour themes. Each one is a palette plus the CSS built from it.

Adding a theme: copy an entry, change the colours, give it a new key.
Set "pixel": True to get the pixel-art drawing, and "scene" to pick what is
drawn behind it ("desert" or "nightshift").
"""


def rgb(hex_):
    hex_ = hex_.lstrip("#")
    return tuple(int(hex_[i:i + 2], 16) / 255 for i in (0, 2, 4))


def css_rgba(c, a=1.0):
    return f"rgba({int(c[0]*255)}, {int(c[1]*255)}, {int(c[2]*255)}, {a})"


THEMES = {
    "frosted": {
        "name": "Frosted",
        "short": "Frosted",
        "pixel": False,
        "card": (rgb("#F8F8FA"), 0.84),
        "border": (rgb("#FFFFFF"), 0.55),
        "text": rgb("#1C1C1E"),
        "muted": rgb("#3C3C43"),
        "accent": rgb("#E95420"),
        "done": rgb("#34C759"),
        "track": (rgb("#3C3C43"), 0.10),
        "line": (rgb("#3C3C43"), 0.10),
        "prio": {1: rgb("#E95420"), 2: rgb("#F2A33A"), 3: rgb("#8E8E93")},
        "font": '"Ubuntu Sans", "Ubuntu", "Cantarell", sans-serif',
        "swatch": rgb("#F2F2F5"),
    },
    "midnight": {
        "name": "Midnight",
        "short": "Midnight",
        "pixel": False,
        "card": (rgb("#1C1C1E"), 0.86),
        "border": (rgb("#FFFFFF"), 0.10),
        "text": rgb("#F2F2F7"),
        "muted": rgb("#EBEBF5"),
        "accent": rgb("#FF7A45"),
        "done": rgb("#30D158"),
        "track": (rgb("#FFFFFF"), 0.12),
        "line": (rgb("#FFFFFF"), 0.08),
        "prio": {1: rgb("#FF7A45"), 2: rgb("#FFC145"), 3: rgb("#8E8E93")},
        "font": '"Ubuntu Sans", "Ubuntu", "Cantarell", sans-serif',
        "swatch": rgb("#2C2C2E"),
    },
    "desert": {
        "name": "Deep Desert",
        "short": "Desert",
        "pixel": True,
        "card": (rgb("#1A100A"), 0.0),          # the scene paints the card itself
        "border": (rgb("#000000"), 0.0),
        "text": rgb("#EAD7AE"),
        "muted": rgb("#EAD7AE"),
        "accent": rgb("#F08A24"),               # spice
        "done": rgb("#4FA3FF"),                 # deep-desert blue
        "track": (rgb("#EAD7AE"), 0.16),
        "line": (rgb("#EAD7AE"), 0.10),
        "prio": {1: rgb("#F2662A"), 2: rgb("#F0B13A"), 3: rgb("#9C8B72")},
        "font": '"Ubuntu Mono", "DejaVu Sans Mono", monospace',
        "swatch": rgb("#C8662A"),
        "scene": "desert",
        "gap": lambda px: 44,                   # height of the landscape strip
        "fresh": "The sands are quiet",
        "all_done": "All done. The desert is yours.",
        "empty": "No tasks on the horizon.\nWhat will you take on today?",
        # scene colours
        "sky": [rgb("#140B24"), rgb("#2A1236"), rgb("#4B1A3A"), rgb("#7E2D33"), rgb("#B5502A")],
        "dune_far": rgb("#6B3220"),
        "dune_near": rgb("#3A1C10"),
        "ground": rgb("#1A100A"),
        "grain": rgb("#2A1A10"),
        "moon": rgb("#E9DCC0"),
        "worm": [rgb("#B9814F"), rgb("#8E5C38")],
        "sand": rgb("#D9B47A"),
    },
    "nightshift": {
        "name": "Night Shift",
        "short": "Robot",
        "pixel": True,
        "card": (rgb("#0C1122"), 0.0),          # the scene paints the card itself
        "border": (rgb("#000000"), 0.0),
        "text": rgb("#DDE6F7"),
        "muted": rgb("#DDE6F7"),
        "accent": rgb("#FFB347"),               # terminal amber
        "done": rgb("#5FE08A"),                 # lamp green
        "track": (rgb("#DDE6F7"), 0.16),
        "line": (rgb("#DDE6F7"), 0.10),
        "prio": {1: rgb("#FF6B5E"), 2: rgb("#FFB347"), 3: rgb("#8393B8")},
        "font": '"Ubuntu Mono", "DejaVu Sans Mono", monospace',
        "swatch": rgb("#233066"),
        "scene": "nightshift",
        "gap": lambda px: 23 * px + 12,         # the robot, and the floor under it
        "fresh": "Quiet shift",
        "all_done": "Shift's over.",
        "empty": "Nothing on the rack yet.\nWhat needs doing today?",
        # scene colours
        "sky": [rgb("#080C1C"), rgb("#0D1430"), rgb("#152046"), rgb("#233066"), rgb("#3C4488")],
        "moon": rgb("#F3EBCF"),
        "city": rgb("#10162F"),
        "window": rgb("#FFC978"),
        "wall": rgb("#141B33"),
        "sill": rgb("#2E3A66"),
        "ground": rgb("#0C1122"),
        "rack": rgb("#1D2644"),
        "rack_edge": rgb("#46548A"),
        "rack_unit": rgb("#2B3660"),
        "case": rgb("#D8C9A3"),
        "case_light": rgb("#F2E8CB"),
        "case_shade": rgb("#A08F6C"),
        "metal": rgb("#8A93A8"),
        "metal_dark": rgb("#5A6379"),
        "screen": rgb("#0D211B"),
        "face": rgb("#7CF5A0"),
        "face_dim": rgb("#3F9A60"),
    },
}

ORDER = ["desert", "frosted", "midnight", "nightshift"]
DEFAULT = "desert"


def get(key):
    return THEMES.get(key) or THEMES[DEFAULT]


def css(key):
    """GTK CSS for one theme (colours and fonts only; layout lives in the app)."""
    t = get(key)
    card, a = t["card"]
    border, ba = t["border"]
    line, la = t["line"]
    acc = css_rgba(t["accent"])
    pixel = t["pixel"]
    on_acc = css_rgba(t["ground"]) if pixel else "#ffffff"
    return f"""
* {{ font-family: {t["font"]}; }}
.card {{
  background-color: {css_rgba(card, a)};
  border: 1px solid {css_rgba(border, ba)};
  border-radius: {0 if pixel else 28}px;
}}
.card label {{ color: {css_rgba(t["text"])}; }}
.card .weekday {{ color: {acc}; }}
.card .meta, .card .daycount {{ color: {css_rgba(t["muted"], 0.60)}; }}
.card .streak {{ color: {acc}; }}
.card .task, .card .dayhead {{ border-bottom: 1px solid {css_rgba(line, la)}; }}
.card .task-title.done, .card .hist-task.done {{ color: {css_rgba(t["muted"], 0.40)}; }}
.card .task-sub {{ color: {css_rgba(t["muted"], 0.50)}; }}
.card .task-sub.stale {{ color: {acc}; }}
.card .let-go {{ font-weight: 700; }}
.card .del {{ color: {css_rgba(t["muted"], 0.35)}; }}
.card .empty {{ color: {css_rgba(t["muted"], 0.50)}; }}
.card .hist-moved {{ color: {css_rgba(t["muted"], 0.40)}; }}
.card .plus {{ color: {acc}; }}
.card entry.add, .card entry.edit {{ color: {css_rgba(t["text"])}; caret-color: {acc}; }}
.card entry.edit {{ border-bottom: 1px solid {acc}; }}
.card button.link label {{ color: {acc}; }}
.card button.chip, .card combobox button {{
  background-color: {css_rgba(line, 0.06)};
  border: 1px solid {css_rgba(line, 0.16)};
  border-radius: {0 if pixel else 9}px;
}}
.card button.chip:hover {{ background-color: {css_rgba(line, 0.14)}; }}
.card button.chip label, .card combobox button label {{ color: {css_rgba(t["text"])}; }}
.card button.chip.on {{ background-color: {acc}; border-color: {acc}; }}
.card button.chip.on label {{ color: {on_acc}; font-weight: 700; }}
.card button.chip:disabled {{ opacity: 0.4; }}
.card combobox button cellview {{ color: {css_rgba(t["text"])}; }}
.card combobox arrow {{ color: {css_rgba(t["muted"], 0.6)}; }}
"""
