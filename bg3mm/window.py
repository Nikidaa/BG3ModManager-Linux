from html import escape
from pathlib import Path

from PySide6.QtCore import Qt, QThread, QUrl, Signal
from PySide6.QtGui import QDesktopServices, QShortcut
from PySide6.QtWidgets import (
    QAbstractItemView,
    QApplication,
    QFileDialog,
    QFrame,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMessageBox,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from .monitor import GameMonitor
from .profile import Profile, read_settings
from .sample import DemoSession
from .setup import Setup, save_startup_profile, startup_profile
from .style import STYLE, ModRow, icon
from .widgets import button, label, row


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
            self.empty.setText("No inactive mods.\nDownload mods in BG3 or add .pak files to Mods.")
        if self.active:
            self.list.setDragDropMode(
                QAbstractItemView.NoDragDrop if query else QAbstractItemView.InternalMove
            )


class Loader(QThread):
    def __init__(self, path, parent):
        super().__init__(parent)
        self.path = path
        self.open_profile = parent.demo.open if parent.demo else Profile.open
        self.result = None
        self.error = "Could not load profile."

    def run(self):
        try:
            self.result = self.open_profile(self.path)
        except (ValueError, OSError) as exc:
            self.error = str(exc)


class Window(QMainWindow):
    def __init__(self, path=None, demo=False, setup=False, skip_setup=False):
        super().__init__()
        self.setWindowTitle("Baldur’s Gate 3 Mod Manager")
        self.setWindowIcon(icon("die", "#ecc384", 64))
        self.setStyleSheet(STYLE)
        self.resize(1100, 750)
        self.setMinimumSize(820, 560)
        self.profile = None
        self.loader = None
        self.monitor = GameMonitor(self)
        self.monitor.changed.connect(self.sync_files)
        self.pending_changes = False
        self.demo = None
        self.setup = Setup()
        self.setup.check_requested.connect(lambda path: self.load(path, review=True))
        self.setup.finish.clicked.connect(self.finish_setup)
        self.setup.sample.clicked.connect(lambda: self.start_demo(skip_setup=True))
        self.setup.cancel.clicked.connect(self.cancel_setup)
        self.stack = QStackedWidget()
        self.setCentralWidget(self.stack)
        self.stack.addWidget(self.setup)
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
            self.start_demo(skip_setup)
        elif path:
            self.load(path)
        elif setup:
            self.start_setup()
        elif saved := startup_profile():
            self.load(saved)
        else:
            self.start_setup()

    def start_demo(self, skip_setup):
        self.demo = DemoSession()
        self.setWindowTitle("Baldur’s Gate 3 Mod Manager · Demo")
        self.save.setText("Apply to demo")
        if skip_setup:
            self.display(self.demo.open(self.demo.paths[0]))
        else:
            self.start_setup()

    def start_setup(self, error=""):
        current = self.profile.path if self.profile else None
        preferred = current if self.demo else current or startup_profile()
        self.setup.start(None if error else preferred, self.profile is not None, error, self.demo)
        self.stack.setCurrentWidget(self.setup)

    def cancel_setup(self):
        self.stack.setCurrentIndex(1)
        if self.pending_changes:
            self.sync_files()

    def finish_setup(self):
        candidate = self.setup.candidate
        if not candidate:
            return
        try:
            if read_settings(candidate.path) != candidate.original:
                raise ValueError("The profile changed on disk. Check it again before continuing.")
        except (ValueError, OSError) as exc:
            self.setup.choose()
            self.setup.show_error(str(exc))
            return
        if not self.can_leave():
            return
        if not self.demo and not save_startup_profile(candidate.path):
            self.alert(
                "Setup",
                "Could not save your startup preference. The profile will open for this session.",
            )
        self.display(candidate)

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
                button("Setup", lambda: self.start_setup(), tip="Change startup profile"),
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
        self.folder_button = button("Mods folder", self.open_mods, "open")
        self.search = QLineEdit()
        self.search.setMaximumWidth(260)
        self.search.setMinimumWidth(140)
        self.search.addAction(icon("search", "#a4acbf"), QLineEdit.LeadingPosition)
        self.search.setPlaceholderText("Find mods or authors")
        self.search.setClearButtonEnabled(True)
        self.search.textChanged.connect(lambda: self.refresh())
        tools = row(shield, self.campaign, self.folder_button, None, self.issues, self.search)
        tools.setStretch(5, 2)
        body.addLayout(tools)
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

    def open_mods(self):
        directory = self.profile.directory
        if not QDesktopServices.openUrl(QUrl.fromLocalFile(str(directory))):
            self.alert("Mods folder", f"Could not open {directory}")

    def sync_files(self):
        if not self.profile:
            return
        if self.loader or QApplication.activeModalWidget():
            self.monitor.schedule()
            return
        if self.stack.currentWidget() == self.setup or self.profile.dirty:
            self.pending_changes = True
            if self.profile.dirty:
                self.update_status()
            return
        self.load(self.profile.path, automatic=True)

    def browse(self):
        if self.stack.currentWidget() == self.loading:
            return
        if self.stack.currentWidget() == self.setup:
            self.setup.browse()
            return
        start = self.profile.path.parent if self.profile and self.profile.path else Path.home()
        path, _ = QFileDialog.getOpenFileName(
            self, "Open BG3 profile", str(start), "BG3 profile (modsettings.lsx)"
        )
        if path and self.can_leave():
            self.load(Path(path))

    def load(self, path, *, review=False, automatic=False):
        if self.loader:
            return
        self.automatic = automatic
        self.reviewing = review
        self.stack.setCurrentWidget(self.loading)
        self.loader = Loader(path, self)
        self.loader.finished.connect(self.loaded)
        self.loader.start()

    def loaded(self):
        loader = self.loader
        self.loader = None
        loader.deleteLater()
        if self.reviewing:
            self.stack.setCurrentWidget(self.setup)
            if loader.result:
                self.setup.review(loader.result)
            else:
                self.setup.show_error(loader.error)
        elif loader.result:
            self.display(loader.result, keep_search=self.automatic)
        elif self.automatic:
            self.stack.setCurrentIndex(1)
            self.status.setText("Could not refresh game files. Press F5 to retry.")
            self.status.setToolTip(escape(loader.error))
        elif self.profile:
            self.stack.setCurrentIndex(1)
            self.alert("Could not open profile", loader.error)
        else:
            self.start_setup(f"Could not open {loader.path.parent.name}. {loader.error}")

    def display(self, profile, *, keep_search=False):
        if self.profile is None or self.profile.path != profile.path:
            self.monitor.stop()
        self.pending_changes = False
        if self.monitor.watch(profile):
            profile.warnings.append(
                "Some game files cannot be watched. Press F5 after downloading mods."
            )
        self.setup.candidate = None
        self.profile = profile
        self.stack.setCurrentIndex(1)
        name = profile.path.parent.name
        if self.demo:
            if profile.path in self.demo.paths:
                name = f"Sample · {name}"
            else:
                name = f"Demo · {self.demo.imports[profile.path].parent.name}"
        self.name.setText(self.name.fontMetrics().elidedText(name, Qt.ElideMiddle, 140))
        self.name.setToolTip(str(profile.path))
        self.campaign.setText(f"Campaign  ·  {profile.campaign.folder[:26]}")
        self.folder_button.setText(f"Mods folder ({profile.installed_count})")
        self.folder_button.setEnabled(profile.directory in profile.watched)
        self.folder_button.setToolTip(escape(str(profile.directory)))
        if not keep_search:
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
        if self.pending_changes and not p.dirty:
            self.monitor.schedule()
        if self.pending_changes and p.dirty:
            self.status.setText("Game files changed. Your edits are unsaved. Press F5 to reload.")
        elif self.demo and p.path in self.demo.paths and not p.dirty:
            self.status.setText("Demo samples only. Open Setup to find installed mods.")
        elif self.demo:
            state = "Unsaved changes" if p.dirty else "Demo mode"
            self.status.setText(f"{state}  ·  Demo files are deleted on exit.")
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
            self.load(self.profile.path)

    def apply_changes(self):
        if self.stack.currentIndex() != 1 or not self.save.isEnabled():
            return
        warning = f"Check the {len(self.notes)} scan note(s) before saving.\n" if self.notes else ""
        prompt = (
            "Back up and replace the temporary demo file?"
            if self.demo
            else "Close BG3 first. Back up and replace this file?"
        )
        if not self.alert(
            "Apply load order",
            f"{warning}{prompt}\n\n{self.profile.path}",
            True,
        ):
            return
        self.monitor.pause_settings()
        try:
            backup = self.profile.save()
        except (OSError, ValueError) as exc:
            self.alert("Save failed", str(exc))
            return
        finally:
            self.monitor.watch(self.profile)
        self.refresh()
        self.status.setText(
            "Demo saved  ·  Backup and changes last until exit."
            if self.demo
            else "Applied  ·  Backup saved beside modsettings.lsx"
        )
        self.status.setToolTip(str(backup))

    def closeEvent(self, event):
        if self.stack.currentWidget() == self.loading or not self.can_leave():
            event.ignore()
        else:
            self.monitor.stop()
            if self.demo:
                self.demo.close()
            event.accept()
