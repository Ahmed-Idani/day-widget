"""Where the pictures and sounds are. The only place that knows."""
import os

FOLDER = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", "assets"))


def asset(*parts):
    """The path of a file, like asset("sounds", "done.wav")."""
    return os.path.join(FOLDER, *parts)
