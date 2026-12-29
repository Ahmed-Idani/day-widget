"""The SETTINGS page. Store.set checks every value; the window rebuilds itself to match."""
import os

from PySide6.QtCore import QPoint, Qt, QTimer
from PySide6.QtWidgets import QGridLayout, QHBoxLayout, QMenu, QVBoxLayout, QWidget

import themes
from day import viewmodels as vm
from day.qt.widgets import Button, PixelText, footer, muted, px, text_label


class SettingsPage(QWidget):
    """win: the DayWindow (store, look, scene)."""

    def __init__(self, win):
        super().__init__()
        self.win, self.look = win, win.look
        self.editing, self.dragging = None, False
        self.chips = {}                           # (setting, value) -> its button
        look, st = self.look, win.store.settings
        v = QVBoxLayout(self)
        v.setContentsMargins(px(look, 20), px(look, 20), px(look, 20), px(look, 12))
        v.setSpacing(0)
        for text, scale, color in (("Preferences", 2, "accent"), ("Settings", 3, "text")):
            self.heading = PixelText(look, scale, color)
            self.heading.set_text(text)
            v.addWidget(self.heading)
            v.addSpacing(5)
        self.gap = QWidget()                      # the scene's strip
        self.gap.setFixedHeight(look.theme["gap"](look.px))
        self.gap.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        v.addWidget(self.gap)

        grid = QGridLayout()
        grid.setHorizontalSpacing(px(look, 12))
        grid.setVerticalSpacing(px(look, 10))
        grid.setColumnStretch(1, 1)
        now = {**st, "theme": look.theme_key}     # an unknown theme shows as the one in use
        rows = [("theme", "Theme", [(k, themes.get(k)["short"]) for k in themes.ORDER]),
                *vm.SETTINGS]
        for i, (key, name, options) in enumerate(rows):
            grid.addWidget(text_label(look, name, 13, muted(look, 0.75)), i, 0)
            grid.addLayout(self._row(key, options, now[key]), i, 1)
        self.zone = Button(look, vm.zone_name(st["tz"]) + " ▾", self._pick_zone, strong=False)
        grid.addWidget(text_label(look, "Time zone", 13, muted(look, 0.75)), len(rows), 0)
        grid.addWidget(self.zone, len(rows), 1)
        self.account = Button(look, "SIGN IN" if not win.account.signed_in else "ACCOUNT AND SYNC",
                              self._account, strong=False)
        grid.addWidget(text_label(look, "Account", 13, muted(look, 0.75)), len(rows) + 1, 0)
        grid.addWidget(self.account, len(rows) + 1, 1)
        v.addLayout(grid)

        path = "~/.local/share/day-widget/data.json" if win.preview else \
            win.store.path.replace(os.path.expanduser("~"), "~", 1)
        note = text_label(look, vm.about(path), 11, muted(look, 0.6))
        note.setWordWrap(True)
        note.setContentsMargins(0, px(look, 14), 0, 0)
        v.addWidget(note)
        v.addLayout(footer(look, [("[ < TODAY ]", lambda: win.show_page("today"))])[0])

    def _row(self, key, options, current):
        row = QHBoxLayout()
        row.setSpacing(px(self.look, 6))
        for value, text in options:
            chip = self.chips[key, value] = Button(
                self.look, text, lambda val=value: self._set(key, val),
                strong=value == current and type(value) is type(current))
            row.addWidget(chip, 1)
        return row

    # ── where the scene draws ──
    def horizon(self, card):
        return self.gap.mapTo(card, QPoint(0, self.gap.height())).y() - 12

    def ring_center(self, card):
        p = self.heading.mapTo(card, self.heading.rect().center())
        return p.x(), p.y()

    # ── content ──
    def refresh(self, animate=True):
        self.win.scene.progress = self.win.store.progress()
        self.win.card.update()

    def tick(self):
        pass

    def _set(self, key, value):
        # Later: the button that was clicked is rebuilt too.
        QTimer.singleShot(0, self.win, lambda: self.win.set_setting(key, value))

    def _pick_zone(self):
        menu = QMenu(self)
        for name in vm.zones(self.win.store.settings["tz"]):
            menu.addAction(vm.zone_name(name)).triggered.connect(
                lambda _on=False, n=name: self._set("tz", n))
        menu.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        menu.popup(self.zone.mapToGlobal(QPoint(0, self.zone.height())))

    def _account(self):
        QTimer.singleShot(0, self.win, self.win.show_account)
