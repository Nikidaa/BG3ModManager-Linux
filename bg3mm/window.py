from html import escape
from pathlib import Path

from PySide6.QtCore import Qt, QThread, Signal
from PySide6.QtGui import QShortcut
from PySide6.QtWidgets import (
    QAbstractItemView,
    QComboBox,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from .discovery import discover
from .profile import Profile
from .sample import sample_profile
from .style import STYLE, ModRow, icon


def label(text, style=""):
    widget = QLabel(text)
    widget.setTextFormat(Qt.PlainText)
    widget.setObjectName(style)
    return widget


def button(text, callback, symbol=None, style="", tip=""):
    widget = QPushButton(text)
    widget.setObjectName(style)
    widget.setCursor(Qt.PointingHandCursor)
    widget.clicked.connect(callback)
    if symbol:
        widget.setIcon(icon(symbol))
    if tip:
        widget.setToolTip(tip)
        widget.setAccessibleName(text or tip)
    return widget


def row(*items, margins=(0, 0, 0, 0), spacing=10):
    layout = QHBoxLayout()
    layout.setContentsMargins(*margins)
    layout.setSpacing(spacing)
    for item in items:
        if item is None:
            layout.addStretch()
        else:
            layout.addWidget(item)
    return layout


class Panel(QFrame):
    def __init__(self, active):
        super().__init__()
        self.setObjectName("panel")
        self.active = active
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        self.count = label("0", "count")
        title = "Load order" if active else "Inactive mods"
        head = row(label(title, "heading"), self.count, None, margins=(18, 12, 14, 12))
        if active:
            self.up = button("", lambda: self.step.emit(-1), "up", "small", "Move up (Ctrl+Up)")
            self.down = button(
                "", lambda: self.step.emit(1), "down", "small", "Move down (Ctrl+Down)"
            )
            head.addWidget(self.up)
            head.addWidget(self.down)
        bar = QWidget()
        bar.setLayout(head)
        bar.setFixedHeight(62)
        layout.addWidget(bar)

        self.list = QListWidget()
        self.list.setAccessibleName(title)
        self.list.setMouseTracking(True)
        self.list.setItemDelegate(ModRow(self.list))
        self.list.setUniformItemSizes(True)
        self.list.setVerticalScrollMode(QAbstractItemView.ScrollPerPixel)
        self.list.itemActivated.connect(lambda item: self.toggle.emit())
        self.empty = label("", "muted")
        self.empty.setAlignment(Qt.AlignCenter)
        self.empty.setWordWrap(True)
        self.stack = QStackedWidget()
        self.stack.addWidget(self.list)
        self.stack.addWidget(self.empty)
        layout.addWidget(self.stack, 1)
        self.action = button(
            "Deactivate" if active else "Activate", self.toggle.emit, "right" if active else "left"
        )
        layout.addLayout(row(None, self.action, margins=(14, 12, 14, 12)))

    step = Signal(int)
    toggle = Signal()

    @property
    def selected(self):
        item = self.list.currentItem()
        return item.data(Qt.UserRole)[0].uid if item else None

    def populate(self, profile, query, select=None):
        ids = profile.active if self.active else profile.inactive
        selected = select or self.selected
        old_row = max(0, self.list.currentRow())
        self.list.clear()
        for i, uid in enumerate(ids, 1):
            mod = profile.mods[uid]
            if query not in f"{mod.name} {mod.author} {mod.package} {uid}".casefold():
                continue
            item = QListWidgetItem(mod.name)
            item.setData(Qt.UserRole, (mod, i if self.active else None))
            item.setToolTip(escape(f"{mod.name}\n{mod.package or 'No matching package'}\n{uid}"))
            item.setFlags(item.flags() & ~Qt.ItemIsDropEnabled)
            self.list.addItem(item)
            if uid == selected:
                self.list.setCurrentItem(item)
        count = self.list.count()
        if count and not self.selected:
            self.list.setCurrentRow(min(old_row, count - 1))
        self.stack.setCurrentIndex(0 if count else 1)
        self.count.setText(f"{count} / {len(ids)}" if query else str(count))
        self.action.setEnabled(bool(count))
        if query:
            self.empty.setText("No matches")
        elif self.active:
            self.empty.setText("Activate a mod to add it to the load order.")
        else:
            self.empty.setText("No inactive mods.\nPlace .pak files in Mods and reload.")
        if self.active:
            self.list.setDragDropMode(
                QAbstractItemView.NoDragDrop if query else QAbstractItemView.InternalMove
            )


class Loader(QThread):
    def __init__(self, path, parent):
        super().__init__(parent)
        self.path = path
        self.result = None
        self.error = "Could not load profile."

    def run(self):
        try:
            self.result = Profile.open(self.path)
        except (ValueError, OSError) as exc:
            self.error = str(exc)


class Window(QMainWindow):
    def __init__(self, path=None, demo=False):
        super().__init__()
        self.setWindowTitle("Baldur’s Gate 3 Mod Manager")
        self.setWindowIcon(icon("die", "#ecc384", 64))
        self.setStyleSheet(STYLE)
        self.resize(1100, 750)
        self.setMinimumSize(820, 560)
        self.profile = None
        self.loader = None
        self.paths = discover()
        self.stack = QStackedWidget()
        self.setCentralWidget(self.stack)
        self.stack.addWidget(self.welcome())
        self.stack.addWidget(self.editor())
        self.loading = label("Reading mod packages…", "muted")
        self.loading.setAlignment(Qt.AlignCenter)
        self.stack.addWidget(self.loading)
        for key, action in (
            ("Ctrl+O", self.browse),
            ("Ctrl+S", self.apply_changes),
            ("Ctrl+F", self.search.setFocus),
            ("F5", self.reload),
            ("Ctrl+Up", lambda: self.move(-1)),
            ("Ctrl+Down", lambda: self.move(1)),
        ):
            QShortcut(key, self, activated=action)
        if demo:
            self.display(sample_profile())
        elif path or len(self.paths) == 1:
            self.load(path or self.paths[0])

    def welcome(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setAlignment(Qt.AlignCenter)
        layout.setSpacing(16)
        logo = QLabel()
        logo.setPixmap(icon("die", "#ecc384", 88).pixmap(88, 88))
        layout.addWidget(logo, alignment=Qt.AlignCenter)
        layout.addWidget(label("BALDUR’S GATE 3", "eyebrow"), alignment=Qt.AlignCenter)
        layout.addWidget(label("Mod Manager", "welcome"), alignment=Qt.AlignCenter)
        if self.paths:
            choices = QComboBox()
            choices.setMaximumWidth(660)
            for path in self.paths:
                choices.addItem(str(path), path)
            layout.addWidget(choices)
            layout.addWidget(
                button(
                    "Open selected profile",
                    lambda: self.load(choices.currentData()),
                    style="primary",
                )
            )
        else:
            message = label(
                "Open PlayerProfiles / Public / modsettings.lsx from your BG3 data folder.\n"
                "Run the game once to create it.",
                "muted",
            )
            message.setAlignment(Qt.AlignCenter)
            layout.addWidget(message)
        layout.addSpacing(10)
        layout.addLayout(
            row(
                None,
                button("Browse for profile", self.browse, "open"),
                button("Try sample profile", lambda: self.display(sample_profile())),
                None,
            )
        )
        self.error = label("", "gold")
        self.error.setWordWrap(True)
        self.error.setMaximumWidth(640)
        self.error.setAlignment(Qt.AlignCenter)
        layout.addWidget(self.error, alignment=Qt.AlignCenter)
        return page

    def editor(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        logo = QLabel()
        logo.setPixmap(icon("die", "#ecc384", 54).pixmap(54, 54))
        brand = QWidget()
        titles = QVBoxLayout(brand)
        titles.setContentsMargins(0, 0, 0, 0)
        titles.setSpacing(3)
        titles.addWidget(label("BALDUR’S GATE 3", "eyebrow"))
        titles.addWidget(label("Mod Manager", "brand"))
        header = QFrame()
        header.setObjectName("header")
        self.name = label("", "gold")
        header.setLayout(
            row(
                logo,
                brand,
                None,
                self.name,
                button("Open profile", self.browse, "open"),
                button("Reload", self.reload, "reload"),
                margins=(26, 18, 26, 18),
                spacing=14,
            )
        )
        layout.addWidget(header)

        body = QVBoxLayout()
        body.setContentsMargins(26, 18, 26, 20)
        body.setSpacing(16)
        layout.addLayout(body, 1)
        shield = QLabel()
        shield.setPixmap(icon("shield", "#ecc384").pixmap(18, 18))
        self.campaign = label("")
        self.issues = button("", self.show_issues, style="issues")
        self.search = QLineEdit()
        self.search.setFixedWidth(260)
        self.search.addAction(icon("search", "#a4acbf"), QLineEdit.LeadingPosition)
        self.search.setPlaceholderText("Find mods or authors")
        self.search.setClearButtonEnabled(True)
        self.search.textChanged.connect(lambda: self.refresh())
        body.addLayout(row(shield, self.campaign, None, self.issues, self.search))
        self.active, self.inactive = Panel(True), Panel(False)
        for panel in (self.active, self.inactive):
            panel.toggle.connect(lambda source=panel: self.toggle(source))
        self.active.step.connect(self.move)
        self.active.list.currentRowChanged.connect(self.update_buttons)
        self.active.list.model().rowsMoved.connect(self.reordered)
        body.addLayout(row(self.active, self.inactive, spacing=18), 1)
        self.status = label("", "muted")
        self.status.setWordWrap(True)
        self.reset = button("Discard", self.discard)
        self.save = button("Apply to game", self.apply_changes, style="primary")
        footer = row(self.status, self.reset, self.save)
        footer.setStretch(0, 1)
        body.addLayout(footer)
        return page

    def browse(self):
        if self.stack.currentWidget() == self.loading:
            return
        start = self.profile.path.parent if self.profile and self.profile.path else Path.home()
        path, _ = QFileDialog.getOpenFileName(
            self, "Open BG3 profile", str(start), "BG3 profile (modsettings.lsx)"
        )
        if path and self.can_leave():
            self.load(Path(path))

    def load(self, path):
        self.stack.setCurrentWidget(self.loading)
        self.loader = Loader(path, self)
        self.loader.finished.connect(self.loaded)
        self.loader.start()

    def loaded(self):
        loader = self.loader
        self.loader = None
        loader.deleteLater()
        if loader.result:
            self.display(loader.result)
        else:
            self.failed(loader.error)

    def failed(self, reason):
        if self.profile:
            self.stack.setCurrentIndex(1)
            self.alert("Could not open profile", reason)
        else:
            self.stack.setCurrentIndex(0)
            self.error.setText(reason)

    def display(self, profile):
        self.profile = profile
        self.stack.setCurrentIndex(1)
        name = profile.path.parent.name if profile.path else "Sample · temporary"
        self.name.setText(self.name.fontMetrics().elidedText(name, Qt.ElideMiddle, 180))
        self.name.setToolTip(str(profile.path or "In-memory sample"))
        self.campaign.setText(f"Campaign  ·  {profile.campaign.folder[:26]}")
        self.search.blockSignals(True)
        self.search.clear()
        self.search.blockSignals(False)
        self.refresh()

    def refresh(self, selected=None):
        query = self.search.text().strip().casefold()
        for panel in (self.active, self.inactive):
            panel.populate(self.profile, query, selected)
        self.update_buttons()
        self.update_status()

    def update_status(self):
        p = self.profile
        self.status.setToolTip("")
        self.reset.setEnabled(p.dirty)
        self.save.setEnabled(bool(p.path and p.dirty))
        self.notes = p.notes()
        self.issues.setVisible(bool(self.notes))
        self.issues.setText(f"Scan notes ({len(self.notes)})")
        if not p.path:
            self.status.setText("Sample profile  ·  Changes stay in memory.")
        elif p.dirty:
            self.status.setText("Unsaved changes  ·  Applying creates a backup.")
        else:
            self.status.setText("Double-click to toggle a mod. Drag active mods to reorder.")

    def update_buttons(self):
        uid = self.active.selected
        order = self.profile.active
        can_move = bool(uid and not self.search.text().strip())
        self.active.up.setEnabled(can_move and uid != order[0])
        self.active.down.setEnabled(can_move and uid != order[-1])

    def toggle(self, panel):
        uid = panel.selected
        if uid:
            self.profile.toggle(uid)
            self.refresh(uid)

    def move(self, delta):
        if self.stack.currentIndex() != 1 or self.search.text().strip():
            return
        uid = self.active.selected
        if uid:
            self.profile.move(uid, delta)
            self.refresh(uid)

    def reordered(self):
        widget = self.active.list
        order = []
        for i in range(widget.count()):
            item = widget.item(i)
            mod, _ = item.data(Qt.UserRole)
            order.append(mod.uid)
            item.setData(Qt.UserRole, (mod, i + 1))
        self.profile.active = order
        self.update_buttons()
        self.update_status()

    def alert(self, title, text, question=False):
        box = QMessageBox(self)
        box.setWindowTitle(title)
        box.setTextFormat(Qt.PlainText)
        box.setText(text)
        if question:
            box.setStandardButtons(QMessageBox.Yes | QMessageBox.Cancel)
            box.setDefaultButton(QMessageBox.Cancel)
        return box.exec() == QMessageBox.Yes

    def show_issues(self):
        box = QMessageBox(self)
        box.setWindowTitle("Scan notes")
        box.setTextFormat(Qt.PlainText)
        box.setText("\n\n".join(self.notes[:5]))
        if len(self.notes) > 5:
            box.setDetailedText("\n".join(self.notes))
        box.exec()

    def can_leave(self):
        return (
            not self.profile
            or not self.profile.dirty
            or self.alert("Unsaved changes", "Discard your unsaved changes?", True)
        )

    def discard(self):
        if self.can_leave():
            self.profile.active = self.profile.saved_order.copy()
            self.refresh()

    def reload(self):
        if self.stack.currentIndex() == 1 and self.can_leave():
            if self.profile.path:
                self.load(self.profile.path)
            else:
                self.display(sample_profile())

    def apply_changes(self):
        if self.stack.currentIndex() != 1 or not self.save.isEnabled():
            return
        warning = f"Check the {len(self.notes)} scan note(s) before saving.\n" if self.notes else ""
        if not self.alert(
            "Apply load order",
            f"{warning}Close BG3 first. Back up and replace this file?\n\n{self.profile.path}",
            True,
        ):
            return
        try:
            backup = self.profile.save()
        except (OSError, ValueError) as exc:
            self.alert("Save failed", str(exc))
            return
        self.refresh()
        self.status.setText("Applied  ·  Backup saved beside modsettings.lsx")
        self.status.setToolTip(str(backup))

    def closeEvent(self, event):
        if self.stack.currentWidget() == self.loading or not self.can_leave():
            event.ignore()
        else:
            event.accept()
