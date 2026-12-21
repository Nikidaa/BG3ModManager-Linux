"""Temporary game data for exercising the real profile reader and save workflow."""

import struct
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import UUID
from xml.etree import ElementTree as ET

import lz4.block

from .discovery import mods_directory
from .packages import ENTRY18, Mod
from .profile import MODS_PATH, Profile

SAMPLE = [
    ("Wayfarer’s Wardrobe", "Willow", 2, 1),
    ("Arcane Arsenal", "Starling", 1, 4),
    ("Lanterns of Faerûn", "Westwind", 3, 0),
    ("Expanded Spellbook", "Inkstone", 1, 6),
    ("Campfire Tales", "Foxglove", 2, 3),
    ("Alchemy Satchel", "Sorrel", 1, 0),
    ("Druidic Dyes", "Willow", 1, 7),
    ("Moonrise Armoury", "Starling", 2, 4),
    ("Ranger’s Quiver", "Westwind", 1, 2),
]


def sample_settings(mods):
    """Make a current-format settings file with a fixed campaign."""
    root = ET.fromstring("""
    <save><version major="4" minor="8" revision="0" build="100"/>
    <region id="ModuleSettings"><node id="root"><children>
    <node id="Mods"><children/></node></children></node></region></save>""")
    group = root.find(MODS_PATH)
    campaign = Mod("cb555efe-2d9e-131f-8195-a89329d218ea", "GustavX", "GustavX", 145241946983074840)
    group.append(campaign.descriptor())
    for mod in mods:
        group.append(mod.descriptor())
    return ET.tostring(root, encoding="utf-8", xml_declaration=True)


def sample_package(mod):
    """Minimal LSPK v18 containing a single uncompressed metadata file."""
    info = mod.descriptor()
    info.set("id", "ModuleInfo")
    ET.SubElement(info, "attribute", id="Author", type="LSString", value=mod.author)
    root = ET.Element("save")
    root.append(info)
    xml = ET.tostring(root, encoding="utf-8")
    name = f"Mods/{mod.folder}/meta.lsx".encode()
    entry = ENTRY18.pack(name, 64, 0, 0, 0, len(xml), 0)
    index = lz4.block.compress(entry, store_size=False)
    header = struct.pack("<4sIQIBB16sH", b"LSPK", 18, 64 + len(xml), len(index) + 8, 0, 0, b"", 1)
    return header.ljust(64, b"\0") + xml + struct.pack("<II", 1, len(index)) + index


class DemoSession:
    """All profile writes, including backups, stay inside a single temporary tree."""

    def __init__(self):
        self.temp = TemporaryDirectory(prefix="bg3mm-demo-")
        self.root = Path(self.temp.name)
        directory = self.root / "Mods"
        directory.mkdir()
        mods = []
        for i, (name, author, major, minor) in enumerate(SAMPLE, 1):
            folder = name.split()[0]
            mod = Mod(str(UUID(int=i)), name, folder, major << 55 | minor << 47, author)
            (directory / f"{folder}.pak").write_bytes(sample_package(mod))
            mods.append(mod)
        self.paths = []
        for name, active in (("Public", mods[:5]), ("Alternate", mods[5:])):
            path = self.root / "PlayerProfiles" / name / "modsettings.lsx"
            path.parent.mkdir(parents=True)
            path.write_bytes(sample_settings(active))
            self.paths.append(path)
        self.imports = {}

    def open(self, path):
        if path in self.paths:
            return Profile.open(path)
        if path in self.imports:
            return Profile.open(path, directory=mods_directory(self.imports[path]))
        # Detected and manually chosen profiles are always read-only imports.
        # Only private paths may be edited, including on reload.
        profile = Profile.open(path)
        private = (
            self.root
            / f"Import-{len(self.imports) + 1}"
            / "PlayerProfiles"
            / "Copy"
            / "modsettings.lsx"
        )
        private.parent.mkdir(parents=True)
        private.write_bytes(profile.original)
        self.imports[private] = path
        profile.path = private
        return profile

    def close(self):
        self.temp.cleanup()
