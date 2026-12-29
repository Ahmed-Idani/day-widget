"""The SETTINGS page. Store.set checks every value; the window rebuilds itself to match."""
from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import QGridLayout, QHBoxLayout, QWidget

import themes
from day import sync, teams
from day import viewmodels as vm
from day.qt.page import Page
from day.qt.widgets import (Button, Clickable, InputBox, muted, px, qcolor, text_label)

SURE_MS = 4000


class SettingsPage(Page):
    name = "settings"

    def fill(self, v):
        look, now = self.look, {**self.store.settings, "theme": self.look.theme_key}
        self.small.set_text(vm.version())
        self.big.set_text("Settings")
        self.asking, self.sure = False, None    # what sync sends is on the page; a first click
        self.chips = {}                         # (setting, value) -> its button
        self.grid = QGridLayout()
        self.grid.setHorizontalSpacing(px(look, 12))
        self.grid.setVerticalSpacing(px(look, 10))
        self.grid.setColumnStretch(1, 1)
        for key, name, options in (
                ("theme", "Theme", [(k, themes.get(k)["short"]) for k in themes.ORDER]), *vm.SETTINGS):
            self._row(name, [(text, lambda k=key, val=value: self._set(k, val), (key, value))
                             for value, text in options])
            for value, _text in options:
                self.chips[key, value].set_kind("strong" if value == now[key] else "soft")
        self._row("Account", [("", self.win.toggle_sign_in, "in")])
        self.in_row = [self._row("Name", [("", self._rename, "name")]),
                       self._row(vm.SAME_EVERYWHERE, [("On", self._sync_on, ("sync", True)),
                                                      ("Off", self._sync_off, ("sync", False))])]
        v.addLayout(self.grid)

        self.form = QWidget()
        inside = QHBoxLayout(self.form)
        inside.setContentsMargins(0, px(look, 10), 0, 0)
        box = InputBox(look, teams.ASK["rename"], self._on_name)
        inside.addWidget(box)
        self.entry = box.entry
        box.row.addWidget(Button(look, teams.GO["rename"], self._on_name))
        self.text = text_label(look, "", 12, qcolor(look.theme["text"]))
        self.text.setWordWrap(True)
        self.text.setContentsMargins(0, px(look, 10), 0, 0)
        self.choice = QWidget()
        row = QHBoxLayout(self.choice)
        row.setContentsMargins(0, px(look, 8), 0, 0)
        row.setSpacing(px(look, 8))
        self.yes = Button(look, "YES, SEND THEM", self._sync_yes)
        self.no = Button(look, "NO", self._sync_off, "soft")
        row.addWidget(self.yes, 1)
        row.addWidget(self.no, 1)
        for widget in (self.form, self.text, self.choice):
            v.addWidget(widget)
        row = QHBoxLayout()
        row.setContentsMargins(0, px(look, 6), 0, 0)
        self.erase = Clickable(look, "", 12, muted(look, 0.6), lambda: self._twice("erase"))
        self.delete = Clickable(look, "", 12, muted(look, 0.6), lambda: self._twice("delete"))
        row.addWidget(self.erase)
        row.addStretch(1)
        row.addWidget(self.delete)
        v.addLayout(row)
        self.form.hide()

    def arrive(self):
        if self.win.account.signed_in and not self.win.club:
            self.win.share()                    # it brings the name

    def _row(self, name, buttons):
        """A line of the grid. buttons: [(text, on_click, its key in self.chips)]"""
        n, label = self.grid.rowCount(), text_label(self.look, name, 13, muted(self.look, 0.8))
        row, widgets = QHBoxLayout(), [label]
        row.setSpacing(px(self.look, 6))
        for text, on_click, key in buttons:
            self.chips[key] = Button(self.look, text, on_click, "soft")
            row.addWidget(self.chips[key], 1)
            widgets.append(self.chips[key])
        self.grid.addWidget(label, n, 0)
        self.grid.addLayout(row, n, 1)
        return widgets

    # ── content ──
    def refresh(self, animate=True):
        signed_in, on = self.win.account.signed_in, self.win.syncing.sync.on
        club = self.win.club if signed_in else None
        self.chips["in"].setText("SIGN OUT" if signed_in else
                                 "CANCEL" if self.win.signing_in else "SIGN IN")
        for widget in sum(self.in_row, []):
            widget.setVisible(signed_in)
        self.chips["name"].setText(teams.groups_view(club).name or "…")
        for value in (True, False):
            self.chips["sync", value].set_kind("strong" if value == on else "soft")
        if not signed_in:
            self.asking = False
            self.form.hide()
        self.text.setText(sync.ASK if self.asking else self.wrong or
                          self.win.syncing.sync.problem if signed_in else self.wrong)
        self.text.setVisible(bool(self.text.text()))
        self.choice.setVisible(self.asking)
        copy = signed_in and not on and not self.asking and self.win.syncing.sync.copy_left
        for name, link, text in (("erase", self.erase, "erase the synced copy" if copy else ""),
                                 ("delete", self.delete, "delete account" if signed_in else "")):
            link.setText(f"sure? {text}" if text and self.sure == name else text)
            link.setVisible(bool(text))
        super().refresh()

    # ── what the user does ──
    def _set(self, key, value):
        # Later: the button that was clicked is rebuilt too.
        QTimer.singleShot(0, self.win, lambda: self.win.set_setting(key, value))

    def _rename(self):
        if self.win.club and self.form.isHidden():
            self.entry.setText(teams.groups_view(self.win.club).name)
            self.form.show()
            self.entry.setFocus()
            self.entry.selectAll()
        else:
            self.form.hide()

    def _on_name(self):
        name = self.entry.text().strip()

        def then(_answer, wrong):
            self.form.setVisible(bool(wrong))
            self.win.share(wrong)
        if name:
            self.win.net.run(lambda: self.win.account.call("PATCH", "/me", {"nickname": name}), then)

    def keyPressEvent(self, e):
        if e.key() == Qt.Key.Key_Escape and self.form.isVisible():
            self.form.hide()
        else:
            super().keyPressEvent(e)

    # ── sync: only after reading what it sends ──
    def _sync_on(self):
        self.asking = not self.win.syncing.sync.on
        self.refresh()

    def _sync_yes(self):
        self.asking, self.wrong = False, ""
        self.win.syncing.turn_on()
        self.refresh()

    def _sync_off(self):
        self.asking = False
        if self.win.syncing.sync.on:
            self.win.syncing.turn_off()
        self.refresh()

    # ── what can't be undone takes a second click within a few seconds ──
    def _twice(self, name):
        if self.sure != name:
            self.sure = name
            QTimer.singleShot(SURE_MS, self, self._not_sure)
        elif name == "erase":
            self.sure, self.wrong = None, ""
            self.win.syncing.erase(self.win.show_problem)
        else:
            self.sure = None
            self.win.leave_account(delete=True)
        self.refresh()

    def _not_sure(self):
        if self.sure:
            self.sure = None
            self.refresh()
