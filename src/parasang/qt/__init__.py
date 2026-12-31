"""The Qt interface (PySide6): the only part of Parasang that imports Qt.

app.py starts it (single instance, snapshot mode), window.py is the frameless
card and runs the scene, today.py is the today page, widgets.py the small
pieces (ring, checkbox, pixel text, task row), painter.py lets the pixel art
draw with a QPainter. Run it from the repository root:

    python -m parasang.qt.app
"""
