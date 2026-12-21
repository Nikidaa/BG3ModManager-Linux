"""Coalesce writes from the game before refreshing the open profile."""

from PySide6.QtCore import QFileSystemWatcher, QObject, QTimer, Signal


class GameMonitor(QObject):
    changed = Signal()

    def __init__(self, parent):
        super().__init__(parent)
        self.watcher = QFileSystemWatcher(self)
        self.timer = QTimer(self, singleShot=True, interval=800)
        self.watcher.directoryChanged.connect(self.directory_changed)
        self.watcher.fileChanged.connect(self.schedule)
        self.timer.timeout.connect(self.changed)

    def schedule(self):
        self.timer.start()

    def directory_changed(self, path):
        # The profile directory also contains unrelated game files. Watch it
        # only to recover if a rename or removal drops the settings file watch.
        if path == str(self.settings.parent) and str(self.settings) in self.watcher.files():
            return
        self.schedule()

    def watch(self, profile):
        self.settings = profile.path
        targets = {str(path) for path in profile.watched | {self.settings, self.settings.parent}}
        current = set(self.watcher.files() + self.watcher.directories())
        if removed := current - targets:
            self.watcher.removePaths(list(removed))
        if added := targets - current:
            return self.watcher.addPaths(list(added))
        return []

    def pause_settings(self):
        # Keep listening for downloads while we replace modsettings.lsx ourselves.
        self.watcher.removePaths([str(self.settings), str(self.settings.parent)])

    def stop(self):
        self.timer.stop()
        paths = self.watcher.files() + self.watcher.directories()
        if paths:
            self.watcher.removePaths(paths)
