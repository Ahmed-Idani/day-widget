"""The colours of Night Shift: the server room and its robot."""


def rgb(hex_):
    hex_ = hex_.lstrip("#")
    return tuple(int(hex_[i:i + 2], 16) / 255 for i in (0, 2, 4))


COLOURS = {
    "text": rgb("#DDE6F7"),
    "accent": rgb("#FFB347"),               # terminal amber
    "done": rgb("#5FE08A"),                 # lamp green
    "prio": {1: rgb("#FF6B5E"), 2: rgb("#FFB347"), 3: rgb("#8393B8")},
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
}
