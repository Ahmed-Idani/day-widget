"""The pictures of the app on the install page: python site/pictures.py

They come from the real app (--snapshot, through docs/design/app/make.py). One pixel here is one
pixel of the art; the page makes them bigger.
"""
import os
import sys
import tempfile

from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "docs", "design", "app"))
import make  # noqa: E402

PAGE = (0x15, 0x0C, 0x15)
APP = {"focus": "running", "break": "break", "week": "time", "group": "groups"}
THEMES = {"desert": "desert", "sea": "sea", "forest": "forest", "wonders": "wonders",
          "rain": "nightrain", "shift": "nightshift"}


def art(path):
    """The card without the desktop around it, one pixel for each two of the picture."""
    im = Image.open(path).convert("RGB").crop((40, 40, 400, 464))
    return im.resize((180, 212), Image.Resampling.NEAREST)


def save(im, name):
    im.quantize(128, dither=Image.Dither.NONE).save(os.path.join(HERE, "art", name), optimize=True)


def main():
    with tempfile.TemporaryDirectory() as tmp:
        for name, theme in THEMES.items():
            view, hour, before, _ = make.PICTURES["running"]
            make.PICTURES["theme"] = (view, hour, before, {"DAY_WIDGET_THEME": theme})
            make.make("theme", tmp)
            top = 40 if name == "wonders" else 26       # below the name of what is running
            save(art(os.path.join(tmp, "theme.png")).crop((0, top, 180, top + 128)), f"theme-{name}.png")
        for name, picture in APP.items():
            if picture == "groups":
                make.deeper("groups", tmp, clicks=("groups",))
            else:
                make.make(picture, tmp)
            im = art(os.path.join(tmp, f"{picture}.png"))
            for x, y in ((x, y) for x in range(4) for y in range(4 - x)):   # the cut corners
                for at in ((x, y), (179 - x, y), (x, 211 - y), (179 - x, 211 - y)):
                    if im.getpixel(at)[0] > 90:                             # the desktop behind it
                        im.putpixel(at, PAGE)
            save(im, f"app-{name}.png")


if __name__ == "__main__":
    main()
