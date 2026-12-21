from pathlib import Path

import pytest
from conftest import SETTINGS
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QFileDialog, QPushButton

from bg3mm import setup
from bg3mm.window import Window


@pytest.fixture(autouse=True)
def isolated_config(monkeypatch, tmp_path):
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "config"))
    monkeypatch.setattr(setup, "discover", list)
    assert Path(setup.preferences().fileName()).is_relative_to(tmp_path)


def launch(qtbot, **kwargs):
    window = Window(**kwargs)
    qtbot.addWidget(window)
    window.show()
    qtbot.waitUntil(lambda: window.loader is None)
    return window


def check(qtbot, window):
    qtbot.mouseClick(window.setup.next, Qt.LeftButton)
    qtbot.waitUntil(lambda: window.loader is None)


def test_confirm_before_remembering_single_profile(qtbot, settings, monkeypatch):
    monkeypatch.setattr(setup, "discover", lambda: [settings])
    w = launch(qtbot)
    wizard = w.setup
    assert w.stack.currentWidget() == wizard
    assert wizard.path.text() == str(settings)
    check(qtbot, w)
    assert wizard.steps.currentIndex() == 1
    assert wizard.file.toPlainText() == str(settings)
    assert wizard.directory.toPlainText() == str(settings.parents[2] / "Mods")
    assert "GustavX" in wizard.summary.text()
    assert "1 active mod" in wizard.summary.text()
    assert setup.startup_profile() is None
    wizard.back.click()
    assert wizard.steps.currentIndex() == 0
    assert wizard.candidate is None
    check(qtbot, w)
    wizard.finish.click()
    assert w.profile.path == settings
    assert setup.startup_profile() == settings
    assert settings.read_bytes() == SETTINGS
    assert not list(settings.parent.glob("*.bak"))
    w.close()
    monkeypatch.setattr(setup, "discover", lambda: pytest.fail("unnecessary scan"))
    reopened = launch(qtbot)
    assert reopened.profile.path == settings
    assert reopened.stack.currentIndex() == 1


def test_rescan_and_choose_between_profiles(qtbot, settings, monkeypatch):
    w = launch(qtbot)
    assert not w.setup.next.isEnabled()
    other = settings.parents[1] / "Other/modsettings.lsx"
    other.parent.mkdir()
    other.write_bytes(SETTINGS)
    monkeypatch.setattr(setup, "discover", lambda: [settings, other])
    w.setup.rescan.click()
    assert w.setup.choices.isVisible()
    qtbot.keyClick(w.setup.choices, Qt.Key_Down)
    assert w.setup.path.text() == str(other)
    check(qtbot, w)
    w.setup.finish.click()
    assert setup.startup_profile() == other


def test_invalid_manual_location_then_browse(qtbot, settings, tmp_path, monkeypatch):
    w = launch(qtbot)
    bad = tmp_path / "modsettings.lsx"
    bad.write_bytes(b"<broken")
    w.setup.path.setText(str(bad))
    check(qtbot, w)
    assert "Invalid settings XML" in w.setup.error.text()
    assert setup.startup_profile() is None
    assert w.stack.currentWidget() == w.setup
    monkeypatch.setattr(QFileDialog, "getOpenFileName", lambda *args: (str(settings), ""))
    qtbot.keyClick(w, Qt.Key_O, Qt.ControlModifier)
    qtbot.waitUntil(lambda: w.setup.candidate is not None)
    assert not w.setup.error.text()
    w.setup.finish.click()
    assert setup.startup_profile() == settings


def test_missing_startup_profile_returns_to_setup(qtbot, settings, monkeypatch):
    missing = settings.parent / "moved/modsettings.lsx"
    assert setup.save_startup_profile(missing)
    monkeypatch.setattr(setup, "discover", lambda: [settings])
    w = launch(qtbot)
    assert w.profile is None
    assert w.setup.error.text()
    assert setup.startup_profile() == missing
    check(qtbot, w)
    w.setup.finish.click()
    assert setup.startup_profile() == settings


def test_changed_during_review(qtbot, settings):
    w = launch(qtbot)
    w.setup.path.setText(str(settings))
    check(qtbot, w)
    settings.write_bytes(b"edited")
    w.setup.finish.click()
    assert "changed" in w.setup.error.text()
    assert w.setup.steps.currentIndex() == 0
    assert setup.startup_profile() is None
    assert settings.read_bytes() == b"edited"


def test_sample_skips_setup_for_one_session(qtbot):
    w = launch(qtbot)
    w.setup.sample.click()
    assert w.profile.path.is_relative_to(w.demo.root)
    assert w.stack.currentIndex() == 1
    w.close()
    assert launch(qtbot).stack.currentIndex() == 0


def test_overrides_and_cancel_keep_original_preference(qtbot, settings, tmp_path, monkeypatch):
    original = tmp_path / "another/Public/modsettings.lsx"
    original.parent.mkdir(parents=True)
    original.write_bytes(SETTINGS)
    assert setup.save_startup_profile(original)
    assert launch(qtbot, demo=True).setup.isVisible()
    assert launch(qtbot, setup=True).setup.path.text() == str(original)
    w = launch(qtbot, path=settings)
    assert w.profile.path == settings
    w.inactive.action.click()
    w.start_setup()
    assert w.setup.cancel.isVisible()
    check(qtbot, w)
    with monkeypatch.context() as m:
        m.setattr(w, "alert", lambda *args: False)
        w.setup.finish.click()
        assert w.stack.currentWidget() == w.setup
    w.setup.back.click()
    w.setup.cancel.click()
    assert w.profile.dirty
    assert w.stack.currentIndex() == 1
    assert setup.startup_profile() == original
    monkeypatch.setattr(w, "alert", lambda *args: True)
    w.start_setup()
    check(qtbot, w)
    w.setup.finish.click()
    assert setup.startup_profile() == settings


def test_config_failure_still_opens_profile(qtbot, settings, monkeypatch):
    w = launch(qtbot)
    w.setup.path.setText(str(settings))
    check(qtbot, w)
    alerts = []
    monkeypatch.setattr(w, "alert", lambda title, message: alerts.append(message))
    monkeypatch.setattr("bg3mm.window.save_startup_profile", lambda path: False)
    w.setup.finish.click()
    assert "session" in alerts[0]
    assert w.profile.path == settings
    assert setup.startup_profile() is None


def test_unreadable_saved_profile_can_be_replaced(qtbot, settings, monkeypatch):
    old = settings.parent / "inaccessible/modsettings.lsx"
    assert setup.save_startup_profile(old)
    original = Path.is_file

    def inaccessible(path):
        if path == old:
            raise PermissionError("Permission denied")
        return original(path)

    monkeypatch.setattr(Path, "is_file", inaccessible)
    w = launch(qtbot)
    assert "Permission denied" in w.setup.error.text()
    assert not w.setup.next.isEnabled()
    w.setup.path.setText(str(settings))
    check(qtbot, w)
    w.setup.finish.click()
    assert setup.startup_profile() == settings


def test_fast_demo_can_open_setup_without_restarting(qtbot):
    w = launch(qtbot, demo=True, skip_setup=True)
    assert w.profile.path.is_relative_to(w.demo.root)
    assert "Demo" in w.status.text()
    button = next(b for b in w.findChildren(QPushButton) if b.text() == "Setup")
    qtbot.mouseClick(button, Qt.LeftButton)
    assert w.setup.isVisible()
    assert w.setup.steps.currentIndex() == 0
    assert setup.startup_profile() is None
