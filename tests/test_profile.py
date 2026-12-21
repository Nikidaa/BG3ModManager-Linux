import os
import struct
from xml.etree import ElementTree as ET

import pytest
from conftest import CAMPAIGN, FIRST, SECOND, SETTINGS

from bg3mm.discovery import GAME, PREFIX, discover
from bg3mm.packages import scan
from bg3mm.profile import MODS_PATH, Profile


@pytest.mark.parametrize("version", [15, 16, 18])
@pytest.mark.parametrize("method", [0, 1, 2, 3])
def test_package_formats(tmp_path, package, version, method):
    (tmp_path / "bard.pak").write_bytes(package(version, method))
    mods, notes = scan(tmp_path)
    assert not notes
    assert mods[SECOND].name == "Lute & Lyre"
    assert mods[SECOND].author == "Äva"
    assert mods[SECOND].display_version == "1.0.0.0"


def test_invalid_packages_do_not_mask_valid_mods(tmp_path, package):
    (tmp_path / "broken.pak").write_bytes(b"oops")
    (tmp_path / "over.pak").write_bytes(struct.pack("<4sIQIBII", b"LSPK", 18, 21, 0, 0, 2**31, 1))
    (tmp_path / "unsupported.pak").write_bytes(package(version=12))
    (tmp_path / "invalid.pak").write_bytes(package(uid="invalid"))
    (tmp_path / "new.pak").write_bytes(package(mod_version=2 << 55))
    (tmp_path / "old.pak").write_bytes(package())
    mods, notes = scan(tmp_path)
    assert len(mods) == 1
    assert mods[SECOND].package == "new.pak"
    assert len(notes) == 5


def test_save_preserves_unavailable_mod_campaign_and_unknown_fields(settings):
    profile = Profile.open(settings)
    assert profile.active == [FIRST]
    assert profile.inactive == [SECOND]
    profile.toggle(SECOND)
    profile.move(SECOND, -1)
    assert settings.read_bytes() == SETTINGS
    backup = profile.save()
    assert backup.read_bytes() == SETTINGS
    assert not profile.dirty
    root = ET.parse(settings)
    assert root.find("./region[@id='Other']") is not None
    assert b"<!-- keep me -->" in settings.read_bytes()
    nodes = root.find(MODS_PATH)
    assert nodes[0].find("attribute[@id='UUID']").get("value") == CAMPAIGN
    assert nodes[1].find("attribute[@id='PublishHandle']").get("value") == "12345"
    assert nodes[1].find("attribute[@id='Name']").get("value") == "Lute & Lyre"
    assert nodes[2].find("attribute[@id='Custom']").get("value") == "keep"
    assert Profile.open(settings).active == [SECOND, FIRST]
    profile.toggle(FIRST)
    assert profile.save() != backup
    assert Profile.open(settings).active == [SECOND]


def test_external_edit_blocks_save(settings):
    p = Profile.open(settings)
    p.toggle(SECOND)
    settings.write_bytes(b"another program")
    with pytest.raises(ValueError, match="changed"):
        p.save()
    assert settings.read_bytes() == b"another program"
    assert p.dirty


def test_failed_replace_leaves_original(settings, monkeypatch):
    def fail(*args):
        raise PermissionError

    monkeypatch.setattr(os, "replace", fail)
    p = Profile.open(settings)
    p.toggle(FIRST)
    with pytest.raises(PermissionError):
        p.save()
    assert settings.read_bytes() == SETTINGS
    assert len(list(settings.parent.iterdir())) == 2
    assert p.dirty


@pytest.mark.parametrize(
    "invalid",
    [
        b"invalid",
        b"<save/>",
        SETTINGS.replace(CAMPAIGN.encode(), SECOND.encode()),
        SETTINGS.replace(b"<save>", b'<save><node id="ModOrder"/>'),
        SETTINGS.replace(FIRST.encode(), CAMPAIGN.encode()),
        SETTINGS.replace(b"<save>", b"<!DOCTYPE save><save>"),
    ],
)
def test_reject_unsafe_settings(settings, invalid):
    settings.write_bytes(invalid)
    with pytest.raises(ValueError):
        Profile.open(settings)
    assert settings.read_bytes() == invalid


def test_discovery_secondary_and_flatpak(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.delenv("LOCALAPPDATA", raising=False)
    monkeypatch.delenv("XDG_DATA_HOME", raising=False)
    steam = tmp_path / ".var/app/com.valvesoftware.Steam/.local/share/Steam"
    external = tmp_path / "external steam"
    for folder in (external, steam):
        profile = folder / PREFIX / GAME / "PlayerProfiles/Public/modsettings.lsx"
        profile.parent.mkdir(parents=True)
        profile.touch()
    (steam / "steamapps/libraryfolders.vdf").write_text(f'"path"  "{external}"')
    assert len(discover()) == 2


def test_dependency_notes_follow_edits(settings, package):
    profile = Profile.open(settings)
    profile.toggle(SECOND)
    assert len(profile.notes()) == 1  # Existing entry without a local package.
    profile.move(SECOND, -1)
    assert "Load Old Mod before Lute & Lyre." in profile.notes()
    profile.toggle(FIRST)
    assert profile.notes() == ["Lute & Lyre requires Old Mod (inactive)."]
    profile.save()
    assert Profile.open(settings).notes() == ["Lute & Lyre requires Old Mod (not found)."]
    (settings.parents[2] / "Mods/bard.PAK").write_bytes(package(dependency=CAMPAIGN))
    assert Profile.open(settings).notes() == []
