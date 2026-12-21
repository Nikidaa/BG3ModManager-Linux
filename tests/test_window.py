from conftest import FIRST, SECOND, SETTINGS
from PySide6.QtCore import QModelIndex, Qt

from bg3mm.window import Window


def test_sample_filter_toggle_move_and_reset(qtbot, monkeypatch):
    w = Window(demo=True, skip_setup=True)
    qtbot.addWidget(w)
    w.show()
    monkeypatch.setattr(w, "alert", lambda *args: True)
    original = list(w.profile.active)
    w.search.setText("sorrel")
    assert w.inactive.list.count() == 1
    assert not w.active.action.isEnabled()
    uid = w.inactive.selected
    qtbot.mouseClick(w.inactive.action, Qt.LeftButton)
    assert w.profile.active[-1] == uid
    assert not w.active.up.isEnabled()
    w.search.clear()
    qtbot.mouseClick(w.active.up, Qt.LeftButton)
    assert w.profile.active[-2] == uid
    assert w.save.isEnabled()
    qtbot.mouseClick(w.reset, Qt.LeftButton)
    assert w.profile.active == original
    assert not w.profile.dirty
    assert not w.grab().isNull()


def test_drag_model_keeps_order(qtbot, monkeypatch):
    w = Window(demo=True, skip_setup=True)
    qtbot.addWidget(w)
    monkeypatch.setattr(w, "alert", lambda *args: True)
    original = list(w.profile.active)
    model = w.active.list.model()
    assert model.moveRow(QModelIndex(), 0, QModelIndex(), 3)
    assert w.profile.active == original[1:3] + [original[0]] + original[3:]
    assert w.profile.dirty


def test_editor_real_files(qtbot, settings, monkeypatch):
    w = Window(path=settings)
    qtbot.addWidget(w)
    w.show()
    qtbot.waitUntil(lambda: w.profile is not None)
    assert w.active.selected == FIRST
    assert w.inactive.selected == SECOND
    qtbot.keyClick(w.inactive.list, Qt.Key_Return)
    assert w.save.isEnabled()
    monkeypatch.setattr(w, "alert", lambda *args: False)
    qtbot.mouseClick(w.save, Qt.LeftButton)
    assert settings.read_bytes() == SETTINGS
    assert not w.close()
    monkeypatch.setattr(w, "alert", lambda *args: True)
    qtbot.mouseClick(w.save, Qt.LeftButton)
    assert not w.save.isEnabled()
    assert settings.read_bytes() != SETTINGS
    previous = w.profile
    w.reload()
    qtbot.waitUntil(lambda: w.profile is not previous)
    assert w.profile.active == [FIRST, SECOND]


def test_load_failure_returns_to_picker(qtbot, tmp_path):
    w = Window(path=tmp_path / "modsettings.lsx")
    qtbot.addWidget(w)
    qtbot.waitUntil(lambda: bool(w.setup.error.text()))
    assert w.stack.currentIndex() == 0


def test_deactivate_last_and_discard(qtbot, settings, monkeypatch):
    w = Window(path=settings)
    qtbot.addWidget(w)
    qtbot.waitUntil(lambda: w.profile is not None)
    monkeypatch.setattr(w, "alert", lambda *args: True)
    w.active.action.click()
    assert not w.profile.active
    assert not w.active.up.isEnabled()
    assert not w.active.down.isEnabled()
    w.reset.click()
    assert w.profile.active == [FIRST]
