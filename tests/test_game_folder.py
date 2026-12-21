from pathlib import Path

import pytest
from conftest import FIRST, SECOND, SETTINGS
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import QFileDialog

from bg3mm.discovery import GAME, PREFIX, discover
from bg3mm.profile import Profile
from bg3mm.window import Window

THIRD = "7e38921a-7554-4883-abc1-9842840d2458"


@pytest.fixture
def steam_game(tmp_path, monkeypatch, package):
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "config"))
    for name in ("XDG_DATA_HOME", "LOCALAPPDATA", "STEAM_COMPAT_DATA_PATH", "WINEPREFIX"):
        monkeypatch.delenv(name, raising=False)
    library = tmp_path / "Games"
    steam = tmp_path / ".local/share/Steam/steamapps"
    steam.mkdir(parents=True)
    (steam / "libraryfolders.vdf").write_text(f'"path" "{library}"')
    installation = library / "steamapps/common/Baldurs Gate 3"
    (installation / "Data").mkdir(parents=True)
    (installation / "Data/Engine.pak").write_bytes(package(uid=THIRD))
    data = library / PREFIX / GAME
    profile = data / "PlayerProfiles/Public/modsettings.lsx"
    profile.parent.mkdir(parents=True)
    profile.write_bytes(SETTINGS)
    folder = data / "Mods"
    folder.mkdir()
    (folder / "active.pak").write_bytes(package(uid=FIRST))
    return installation, profile, folder


def editor(qtbot, path):
    w = Window(path=path)
    qtbot.addWidget(w)
    w.monitor.timer.setInterval(60)
    w.show()
    qtbot.waitUntil(lambda: w.profile is not None)
    return w


def test_select_installation_or_user_data(steam_game, package):
    installation, profile, folder = steam_game
    for root in (None, installation, folder.parent, folder):
        assert discover(root) == [profile]
    nested = folder / "Downloads"
    nested.mkdir()
    (nested / "Bard.PAK").write_bytes(package())
    (nested / "Bard_1.pak").write_bytes(b"continuation")
    (nested / "temp.pak.part").write_bytes(b"partial")
    (folder / "Localization").mkdir()
    (folder / "Localization/English.pak").write_bytes(b"translation")
    (folder / "loop").symlink_to(folder)
    (folder / "outside").symlink_to(installation / "Data")
    p = Profile.open(profile)
    assert p.directory == folder
    assert p.installed_count == 2
    assert p.active == [FIRST]
    assert p.inactive == [SECOND]
    assert p.mods[SECOND].package == "Downloads/Bard.PAK"
    assert p.mods[SECOND].publish_handle == 12345
    assert p.notes() == []


def test_custom_prefix_and_case_insensitive_paths(steam_game, monkeypatch, tmp_path):
    installation, profile, folder = steam_game
    monkeypatch.setenv("HOME", str(tmp_path / "different"))
    prefix = installation.parents[1] / "compatdata/1086940"
    monkeypatch.setenv("STEAM_COMPAT_DATA_PATH", str(prefix))
    lower = folder.rename(folder.with_name("mods"))
    assert discover() == [profile]
    monkeypatch.delenv("STEAM_COMPAT_DATA_PATH")
    monkeypatch.setenv("WINEPREFIX", str(prefix / "pfx"))
    assert discover() == [profile]
    assert Profile.open(profile).directory == lower


def test_setup_select_folder_and_open_same_directory(qtbot, steam_game, monkeypatch):
    installation, profile, folder = steam_game
    w = Window(setup=True)
    qtbot.addWidget(w)
    w.show()
    monkeypatch.setattr(QFileDialog, "getExistingDirectory", lambda *args: str(installation))
    w.setup.choose_folder.click()
    assert w.setup.path.text() == str(profile)
    w.setup.next.click()
    qtbot.waitUntil(lambda: w.setup.candidate is not None)
    assert "1 installed" in w.setup.summary.text()
    assert w.setup.directory.toPlainText() == str(folder)
    w.setup.finish.click()
    urls = []
    monkeypatch.setattr(QDesktopServices, "openUrl", lambda url: urls.append(url) or True)
    w.folder_button.click()
    assert Path(urls[0].toLocalFile()) == folder
    assert profile.read_bytes() == SETTINGS
    assert len(list(folder.iterdir())) == 1


def test_download_replace_enable_remove_and_preserve_missing(qtbot, steam_game, package):
    _, path, folder = steam_game
    w = editor(qtbot, path)
    assert not w.profile.inactive
    w.search.setText("lyre")
    download = folder / "new.pak"
    download.write_bytes(package())
    qtbot.waitUntil(lambda: w.profile.inactive == [SECOND])
    assert w.search.text() == "lyre"
    assert w.inactive.list.count() == 1
    download.write_bytes(package(mod_version=2 << 55))
    qtbot.waitUntil(lambda: w.profile.mods[SECOND].version == 2 << 55)
    # Simulate the in-game manager atomically updating the active order.
    external = Profile.open(path)
    external.toggle(SECOND)
    external.save()
    qtbot.waitUntil(lambda: w.profile.active == [FIRST, SECOND])
    after_game = path.read_bytes()
    download.unlink()
    qtbot.waitUntil(lambda: w.profile.installed_count == 1)
    assert w.profile.active == [FIRST, SECOND]
    assert "no matching package" in w.profile.notes()[0]
    assert path.read_bytes() == after_game


def test_unsaved_edits_survive_download(qtbot, steam_game, package, monkeypatch):
    _, path, folder = steam_game
    w = editor(qtbot, path)
    monkeypatch.setattr(w, "alert", lambda *args: True)
    w.active.action.click()
    assert w.profile.dirty
    (folder / "download.pak").write_bytes(package())
    qtbot.waitUntil(lambda: w.pending_changes)
    assert w.profile.active == []
    assert "unsaved" in w.status.text()
    assert path.read_bytes() == SETTINGS
    w.reset.click()
    qtbot.waitUntil(lambda: SECOND in w.profile.inactive)
    assert w.profile.active == [FIRST]


def test_downloader_creates_first_mod_folder(qtbot, steam_game, package):
    _, path, folder = steam_game
    folder.rename(folder.with_name("old"))
    w = editor(qtbot, path)
    assert not w.folder_button.isEnabled()
    folder.mkdir()
    (folder / "fresh.pak").write_bytes(package())
    qtbot.waitUntil(lambda: SECOND in w.profile.inactive)
    assert w.folder_button.isEnabled()


def test_own_save_keeps_watching_game_without_reloading(qtbot, steam_game, monkeypatch):
    _, path, _ = steam_game
    w = editor(qtbot, path)
    monkeypatch.setattr(w, "alert", lambda *args: True)
    w.active.action.click()
    with qtbot.assertNotEmitted(w.monitor.changed, wait=170):
        w.save.click()
        (path.parent / "unrelated.txt").write_text("game data")
    assert Profile.open(path).active == []
    path.write_bytes(SETTINGS)
    qtbot.waitUntil(lambda: w.profile.active == [FIRST])


def test_dirty_profile_cannot_overwrite_game_changes(qtbot, steam_game, monkeypatch, package):
    _, path, folder = steam_game
    w = editor(qtbot, path)
    w.active.action.click()
    (folder / "new.pak").write_bytes(package())
    external = Profile.open(path)
    external.toggle(SECOND)
    external.save()
    after_game = path.read_bytes()
    qtbot.waitUntil(lambda: w.pending_changes)
    assert w.profile.active == []
    messages = []
    monkeypatch.setattr(w, "alert", lambda title, *args: messages.append(title) or True)
    w.save.click()
    assert messages[-1] == "Save failed"
    assert w.profile.dirty
    assert path.read_bytes() == after_game
    w.reload()
    qtbot.waitUntil(lambda: w.profile.active == [FIRST, SECOND])


@pytest.mark.parametrize("manual", [False, True])
def test_demo_can_scan_real_folder_without_editing_it(
    qtbot, steam_game, package, monkeypatch, manual
):
    _, path, folder = steam_game
    (folder / "inactive.pak").write_bytes(package())
    w = Window(demo=True)
    qtbot.addWidget(w)
    w.monitor.timer.setInterval(60)
    w.show()
    if manual:
        w.setup.path.setText(str(folder))
        w.setup.next.click()
    assert w.setup.path.text() == str(path)
    assert w.setup.choices.currentText().startswith("Game")
    w.setup.next.click()
    qtbot.waitUntil(lambda: w.setup.candidate is not None)
    assert w.setup.file.toPlainText() == str(path)
    assert w.setup.directory.toPlainText() == str(folder)
    assert "2 installed" in w.setup.summary.text()
    w.setup.finish.click()
    assert w.profile.path != path
    assert w.profile.active == [FIRST]
    assert w.profile.inactive == [SECOND]
    assert w.profile.directory == folder
    (folder / "inactive.pak").write_bytes(package(mod_version=2 << 55))
    qtbot.waitUntil(lambda: w.profile.mods[SECOND].version == 2 << 55)
    monkeypatch.setattr(w, "alert", lambda *args: True)
    w.inactive.action.click()
    w.save.click()
    assert Profile.open(w.profile.path).active == [FIRST, SECOND]
    assert list(path.parent.iterdir()) == [path]
    assert path.read_bytes() == SETTINGS
