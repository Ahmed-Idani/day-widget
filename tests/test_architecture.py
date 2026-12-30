"""The dependency rule from docs/architecture.md, checked by reading the imports.

Only day/qt/ may import PySide6, and nothing below the UI may import a
toolkit. The GTK window (day_widget.py) is the one exception for gi and
cairo until it is removed. No UI, no display needed.
"""
import ast
import os

import pytest

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
UI_TOOLKITS = ("PySide6", "PyQt5", "PyQt6", "gi", "cairo", "tkinter")


def python_files():
    for folder, dirs, files in os.walk(ROOT):
        dirs[:] = [d for d in dirs if not d.startswith(".") and d not in ("tests", "site",
                                                                          "__pycache__")]
        for f in files:
            if f.endswith(".py"):
                yield os.path.relpath(os.path.join(folder, f), ROOT).replace(os.sep, "/")


def imported_modules(path):
    """Every module a file imports, by its full name ("day.qt.widgets", "os")."""
    with open(os.path.join(ROOT, path), encoding="utf-8") as f:
        tree = ast.parse(f.read(), path)
    found = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            found.update(a.name for a in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module and not node.level:
            found.add(node.module)
    return found


def imports(path):
    """The top-level packages a file imports ("day", "os")."""
    return {m.split(".")[0] for m in imported_modules(path)}


def test_the_files_are_found():
    files = set(python_files())
    assert {"day_core.py", "day/viewmodels.py", "day/qt/app.py"} <= files


@pytest.mark.parametrize("path", sorted(python_files()))
def test_only_the_ui_imports_a_toolkit(path):
    used = imports(path) & set(UI_TOOLKITS)
    if path.startswith("day/qt/"):
        assert used <= {"PySide6"}, path
    elif path == "day_widget.py":                    # the GTK UI, until it goes
        assert used <= {"gi", "cairo"}, path
    else:
        assert not used, f"{path} imports {sorted(used)}"


@pytest.mark.parametrize("path", sorted(p for p in python_files()
                                        if p.startswith("day/") and not p.startswith("day/qt/")))
def test_the_plain_layers_do_not_reach_up_into_the_ui(path):
    up = {m for m in imported_modules(path) if m == "day_widget" or m.startswith("day.qt")}
    assert not up, f"{path} imports {sorted(up)}"


def test_the_check_sees_imports_inside_functions():
    # day/qt/window.py imports ctypes inside a function (Windows only)
    assert "ctypes" in imports("day/qt/window.py")


def test_no_timer_calls_into_a_widget_that_is_gone():
    """QTimer.singleShot(0, self.f) fires even when Qt has already deleted self: the call then ends
    in "Internal C++ object already deleted", or crashes. With an object in the middle Qt forgets
    the timer together with that object."""
    for path in python_files():
        if path.startswith("day/qt/"):
            with open(os.path.join(ROOT, path), encoding="utf-8") as f:
                tree = ast.parse(f.read(), path)
            for node in ast.walk(tree):
                if isinstance(node, ast.Call) and getattr(node.func, "attr", "") == "singleShot":
                    assert len(node.args) >= 3, f"{path}:{node.lineno} has no receiver"
