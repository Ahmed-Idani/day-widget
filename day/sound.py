"""Three quiet sounds: "done", "rested" and "goal". Off until the user turns them on. No UI.

They are played by a program of the system, so nothing has to be installed. Without one it stays
silent. The files are made by assets/sounds/make.py.
"""
import os
import shutil
import subprocess
import sys

FOLDER = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets", "sounds")
PLAYERS = {"linux": (("pw-play",), ("paplay",), ("aplay", "-q")), "darwin": (("afplay",),)}
NAMES = ("done", "rested", "goal")


def player(system=None, find=shutil.which):
    """The command that plays a file, or None."""
    system = sys.platform if system is None else system
    for command in PLAYERS.get("linux" if system.startswith("linux") else system, ()):
        if find(command[0]):
            return command
    return None


def play(name, start=subprocess.Popen):
    """Start a sound and go on at once. False if there is no way to play it."""
    path = os.path.join(FOLDER, f"{name}.wav")
    if name not in NAMES or not os.path.isfile(path):
        return False
    if sys.platform == "win32":
        import winsound
        winsound.PlaySound(path, winsound.SND_FILENAME | winsound.SND_ASYNC | winsound.SND_NODEFAULT)
        return True
    command = player()
    if command is None:
        return False
    try:
        start([*command, path], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
              stderr=subprocess.DEVNULL, start_new_session=True)
    except OSError:
        return False
    return True
