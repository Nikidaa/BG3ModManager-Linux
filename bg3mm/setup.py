"""First-run profile selection and per-user startup preferences."""

import os
from html import escape
from pathlib import Path

from PySide6.QtCore import QSettings, QStandardPaths, Qt, Signal
from PySide6.QtWidgets import (
    QComboBox,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPlainTextEdit,
    QSizePolicy,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from .discovery import GAME, PREFIX, discover, mods_directory
from .style import icon
from .widgets import button, label, row


def preferences():
    root = Path(QStandardPaths.writableLocation(QStandardPaths.GenericConfigLocation))
    return QSettings(str(root / "BG3ModManager/settings.ini"), QSettings.IniFormat)


def startup_profile():
    settings = preferences()
    value = settings.value("startup/profile")
    if (
        settings.status() == QSettings.NoError
        and isinstance(value, str)
        and "\0" not in value
        and Path(value).is_absolute()
    ):
        return Path(value)
    return None


def save_startup_profile(path):
    settings = preferences()
    settings.setValue("startup/profile", str(path.absolute()))
    settings.sync()
    return settings.status() == QSettings.NoError


def paragraph(text, style="muted"):
    message = label(text, style)
    message.setWordWrap(True)
    return message


def location_field(name):
    field = QPlainTextEdit()
    field.setReadOnly(True)
    field.setObjectName("location")
    field.setFixedHeight(74)
    field.setTabChangesFocus(True)
    field.setAccessibleName(name)
    return field


class Setup(QWidget):
    check_requested = Signal(object)

    def __init__(self):
        super().__init__()
        self.candidate = None
        self.demo = None
        layout = QHBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        card = QFrame()
        card.setObjectName("panel")
        card.setMaximumWidth(900)
        card.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        layout.addWidget(card)
        columns = QHBoxLayout(card)
        columns.setSpacing(0)
        columns.setContentsMargins(1, 1, 1, 1)
        columns.addWidget(self.brand())
        self.steps = QStackedWidget()
        self.steps.addWidget(self.choose_page())
        self.steps.addWidget(self.review_page())
        columns.addWidget(self.steps, 1)

    def brand(self):
        side = QFrame()
        side.setObjectName("setupBrand")
        side.setFixedWidth(248)
        layout = QVBoxLayout(side)
        layout.setSpacing(10)
        layout.setContentsMargins(25, 38, 25, 30)
        layout.addStretch()
        logo = QLabel()
        logo.setPixmap(icon("die", "#ecc384", 94).pixmap(94, 94))
        layout.addWidget(logo, alignment=Qt.AlignCenter)
        layout.addSpacing(10)
        layout.addWidget(label("BALDUR’S GATE 3", "eyebrow"), alignment=Qt.AlignCenter)
        layout.addWidget(label("Mod Manager", "brand"), alignment=Qt.AlignCenter)
        layout.addStretch()
        return side

    def choose_page(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(32, 32, 32, 30)
        layout.setSpacing(12)
        layout.addWidget(label("SETUP   /   1 OF 2", "eyebrow"))
        layout.addWidget(label("Choose your profile", "welcome"))
        self.hint = paragraph("")
        layout.addWidget(self.hint)
        layout.addSpacing(4)
        self.choices = QComboBox()
        self.choices.setAccessibleName("Detected profiles")
        self.choices.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        self.choices.activated.connect(self.select)
        layout.addWidget(self.choices)
        self.path = QLineEdit()
        self.path.setPlaceholderText("Path to modsettings.lsx")
        self.path.setAccessibleName("Profile settings file")
        self.path.textChanged.connect(self.path_changed)
        self.path.returnPressed.connect(self.check)
        layout.addLayout(row(self.path, button("Browse", self.browse, "open")))
        self.rescan = button("Scan again", lambda: self.scan(), "reload", "link")
        self.choose_folder = button(
            "Choose game folder",
            self.browse_folder,
            "open",
            "link",
            "Select the BG3 user data folder, Mods, or Steam installation",
        )
        layout.addLayout(row(self.rescan, None, self.choose_folder))
        self.error = paragraph("", "gold")
        self.error.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        layout.addWidget(self.error)
        layout.addStretch()
        self.example_title = label("Typical Steam profile on Linux", "muted")
        self.example = location_field(self.example_title.text())
        self.example_path = (
            Path("~/.local/share/Steam") / PREFIX / GAME / "PlayerProfiles/Public/modsettings.lsx"
        )
        layout.addWidget(self.example_title)
        layout.addWidget(self.example)
        layout.addStretch()
        self.sample = button("Try sample profile")
        self.cancel = button("Cancel")
        self.next = button("Continue", self.check, style="primary")
        layout.addLayout(row(self.sample, self.cancel, None, self.next))
        return page

    def review_page(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(32, 32, 32, 30)
        layout.setSpacing(12)
        layout.addWidget(label("SETUP   /   2 OF 2", "eyebrow"))
        layout.addWidget(label("Review your profile", "welcome"))
        self.summary = label("")
        self.summary.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        layout.addWidget(self.summary)
        self.file = location_field("Profile settings")
        self.directory = location_field("Mods folder")
        for field in (self.file, self.directory):
            layout.addWidget(label(field.accessibleName(), "muted"))
            layout.addWidget(field)
        self.notice = paragraph("", "gold")
        layout.addWidget(self.notice)
        layout.addStretch()
        self.reminder = paragraph("")
        layout.addWidget(self.reminder)
        self.back = button("Back", self.choose, "left")
        self.finish = button("Finish setup", style="primary")
        layout.addLayout(row(self.back, None, self.finish))
        return page

    def start(self, preferred=None, can_cancel=False, error="", demo=None):
        self.demo = demo
        self.folder = None
        self.reminder.setText(
            "Demo mode uses temporary files. Changes and backups are deleted when you exit."
            if demo
            else "The manager will open this profile on startup. Setup leaves your game files unchanged."
        )
        self.finish.setText("Preview mods" if demo else "Finish setup")
        self.sample.setVisible(not can_cancel and not demo)
        self.cancel.setVisible(can_cancel)
        self.choose()
        self.scan(preferred)
        if error:
            self.show_error(error)

    def choose(self):
        self.candidate = None
        self.steps.setCurrentIndex(0)
        self.path.setFocus()

    def demo_choices(self, paths, preferred):
        # A manually configured game can live outside the usual Steam libraries.
        saved = startup_profile()
        if saved and saved not in paths and os.path.isfile(saved) and not os.path.islink(saved):
            paths.insert(0, saved)
        # Reopening setup from the fast demo should offer the real game first.
        if paths and (not preferred or preferred in self.demo.paths):
            preferred = saved if saved in paths else paths[0]
        return paths + self.demo.paths, preferred

    def profile_title(self, path):
        if self.demo and path in self.demo.paths:
            return f"Sample   ·   {path.parent.name}"
        if self.demo and path in self.demo.imports:
            return f"Temporary copy   ·   {self.demo.imports[path].parent.name}"
        title = f"{path.parent.name}   ·   {mods_directory(path).parent}"
        return f"Game   ·   {title}" if self.demo else title

    def scan(self, preferred=None):
        paths = discover(self.folder) if self.folder else discover()
        if self.demo and not self.folder:
            paths, preferred = self.demo_choices(paths, preferred)
        if preferred and preferred not in paths:
            paths.insert(0, preferred)
        self.choices.clear()
        for path in paths:
            self.choices.addItem(self.profile_title(path), path)
            self.choices.setItemData(self.choices.count() - 1, escape(str(path)), Qt.ToolTipRole)
        self.choices.setVisible(len(paths) > 1)
        self.example_title.setVisible(not paths or self.folder is not None)
        self.example.setVisible(not paths or self.folder is not None)
        self.example_title.setText(
            "Selected folder" if self.folder else "Typical Steam profile on Linux"
        )
        self.example.setPlainText(str(self.folder or self.example_path))
        self.error.clear()
        self.error.setToolTip("")
        if paths:
            index = paths.index(preferred) if preferred in paths else 0
            self.select(index)
            name = self.fontMetrics().elidedText(paths[0].parent.name, Qt.ElideMiddle, 160)
            self.hint.setText(
                "Select the profile you use in Baldur’s Gate 3, or browse for a different file."
                if len(paths) > 1
                else f"Found the {name} profile. Check the path below or browse for a different file."
            )
        else:
            self.path.clear()
            self.hint.setText(
                "No profiles found. Run Baldur’s Gate 3 once, close it and scan again.\n"
                "You can also browse to PlayerProfiles/Public/modsettings.lsx."
            )
        if self.demo and paths:
            self.hint.setText(
                "Preview installed mods from a game profile or choose a sample. "
                "Demo edits stay in a temporary copy."
                if any(path not in self.demo.paths for path in paths)
                else "No game profile detected. Choose your game folder to find installed mods "
                "or continue with a sample."
            )
        self.next.setEnabled(bool(paths))

    def browse_folder(self):
        chosen = QFileDialog.getExistingDirectory(
            self,
            "Select BG3 user data, Mods or the Steam game folder",
            str(self.folder or Path.home()),
        )
        if chosen:
            self.folder = Path(chosen)
            self.scan()

    def select(self, index):
        self.choices.setCurrentIndex(index)
        self.path.setText(str(self.choices.itemData(index)))
        self.path.end(False)

    def path_changed(self, value):
        self.error.clear()
        self.error.setToolTip("")
        self.next.setEnabled(bool(value.strip()))
        self.path.setToolTip(escape(value))
        if str(self.choices.currentData()) != value:
            self.choices.setCurrentIndex(-1)

    def browse(self):
        start = Path(self.path.text()).parent if self.path.text() else Path.home()
        path, _ = QFileDialog.getOpenFileName(
            self, "Choose a BG3 profile", str(start), "BG3 profile (modsettings.lsx)"
        )
        if path:
            self.choose()
            self.path.setText(path)
            self.check()

    def check(self):
        if not self.path.text().strip():
            return
        try:
            path = Path(self.path.text().strip()).expanduser().absolute()
            if path.is_dir():
                self.folder = path
                self.scan()
                return
        except (RuntimeError, OSError) as error:
            self.show_error(str(error))
            return
        self.check_requested.emit(path)

    def show_error(self, message):
        self.error.setToolTip(escape(message))
        self.error.setText(self.error.fontMetrics().elidedText(message, Qt.ElideMiddle, 440))

    def review(self, profile):
        self.candidate = profile
        self.steps.setCurrentIndex(1)
        directory = profile.directory
        source = self.demo.imports.get(profile.path, profile.path) if self.demo else profile.path
        count = len(profile.active)
        mods = "1 active mod" if count == 1 else f"{count} active mods"
        summary = (
            f"{source.parent.name}   ·   {profile.campaign.folder}   ·   "
            f"{profile.installed_count} installed   ·   {mods}"
        )
        self.summary.setText(
            self.summary.fontMetrics().elidedText(summary, Qt.ElideMiddle, self.summary.width())
        )
        self.summary.setToolTip(escape(summary))
        for field, path in ((self.file, source), (self.directory, directory)):
            field.setPlainText(str(path))
            field.setToolTip(escape(str(path)))
        if directory not in profile.watched:
            self.notice.setText(
                "Mods folder unavailable. Download a mod in BG3 or check the folder permissions."
            )
        elif profile.notes():
            self.notice.setText("Check the scan notes in the editor before saving changes.")
        elif self.demo and profile.path in self.demo.paths:
            self.notice.setText("Sample mods only. Go back to select your game profile.")
        elif self.demo:
            self.notice.setText("You can preview your installed mods without changing the game.")
        else:
            self.notice.setText("The editor will check this folder for in-game downloads.")
        self.finish.setFocus()
