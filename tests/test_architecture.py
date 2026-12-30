"""The dependency rule from docs/agents/architecture.md, checked by reading the imports.

Only src/parasang/qt/ may import PySide6, and nothing below the UI may import a
toolkit. The one exception is the entry point, src/parasang/__main__.py: a timer that
tells whether a new version still answers. No UI, no display needed.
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
    """Every module a file imports, by its full name ("parasang.qt.window", "os")."""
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
    """The top-level packages a file imports ("parasang", "os")."""
    return {m.split(".")[0] for m in imported_modules(path)}


def test_the_files_are_found():
    files = set(python_files())
    assert {"src/parasang/timer/store.py", "src/parasang/pages/desk.py", "src/parasang/qt/app.py"} <= files


@pytest.mark.parametrize("path", sorted(python_files()))
def test_only_the_ui_imports_a_toolkit(path):
    used = imports(path) & set(UI_TOOLKITS)
    if path.startswith("src/parasang/qt/"):
        assert used <= {"PySide6"}, path
    elif path == "src/parasang/__main__.py":
        assert used <= {"PySide6"}, path
    else:
        assert not used, f"{path} imports {sorted(used)}"


@pytest.mark.parametrize("path", sorted(p for p in python_files()
                                        if p.startswith("src/parasang/") and p != "src/parasang/__main__.py"
                                        and not p.startswith("src/parasang/qt/")))
def test_the_plain_layers_do_not_reach_up_into_the_ui(path):
    up = {m for m in imported_modules(path) if m == "parasang.__main__" or m.startswith("parasang.qt")}
    assert not up, f"{path} imports {sorted(up)}"


def test_the_check_sees_imports_inside_functions():
    # src/parasang/qt/window.py imports ctypes inside a function (Windows only)
    assert "ctypes" in imports("src/parasang/qt/window.py")


def test_no_timer_calls_into_a_widget_that_is_gone():
    """QTimer.singleShot(0, self.f) fires even when Qt has already deleted self: the call then ends
    in "Internal C++ object already deleted", or crashes. With an object in the middle Qt forgets
    the timer together with that object."""
    for path in python_files():
        if path.startswith("src/parasang/qt/"):
            with open(os.path.join(ROOT, path), encoding="utf-8") as f:
                tree = ast.parse(f.read(), path)
            for node in ast.walk(tree):
                if isinstance(node, ast.Call) and getattr(node.func, "attr", "") == "singleShot":
                    assert len(node.args) >= 3, f"{path}:{node.lineno} has no receiver"


LAYERS = {      # what each folder may import from the others, besides itself
    "art": {"scenes"},              # look.py asks which themes there are
    "scenes": {"art", "timer"},     # the names of the places are in timer/stories.py
    "timer": set(),
    "online": {"timer"},
    "system": {"timer"},
    "pages": {"art", "online", "scenes", "timer"},
    "qt": {"art", "online", "pages", "scenes", "system", "timer"},
}


@pytest.mark.parametrize("folder", list(LAYERS))
def test_each_folder_imports_only_what_it_may(folder):
    for path in python_files():
        if path.startswith(f"src/parasang/{folder}/"):
            others = {m.split(".")[1] for m in imported_modules(path) if m.startswith("parasang.")}
            assert others - {folder} <= LAYERS[folder], path


def test_every_folder_has_its_rule():
    folders = {p.split("/")[2] for p in python_files() if p.count("/") > 2 and p.startswith("src/parasang/")}
    assert folders == set(LAYERS)
