"""Load order edits stay in memory until the user applies them."""

import os
import stat
from datetime import UTC, datetime
from pathlib import Path
from tempfile import NamedTemporaryFile
from xml.etree import ElementTree as ET

from defusedxml.ElementTree import DefusedXMLParser

from .discovery import mods_directory
from .packages import Mod, scan

CAMPAIGNS = {
    "991c9c7a-fb80-40cb-8f0d-b92d4e80e9b1",  # Gustav
    "28ac9ce2-2aba-8cda-b3b5-6e922f71b6b8",  # GustavDev
    "cb555efe-2d9e-131f-8195-a89329d218ea",  # GustavX
}
# Base modules and exceptions listed in src/GUI/Resources/IgnoredMods.json.
BUILTINS = {
    *CAMPAIGNS,
    "ed539163-bb70-431b-96a7-f5b2eda5376b",  # Shared
    "3d0c5ff8-c95d-c907-ff3e-34b204f1c630",  # SharedDev
    "9dff4c3b-fda7-43de-a763-ce1383039999",  # Engine
    "e842840a-2449-588c-b0c4-22122cfce31b",  # DiceSet_01
    "b176a0ac-d79f-ed9d-5a87-5c2c80874e10",  # DiceSet_02
    "e0a4d990-7b9b-8fa9-d7c6-04017c6cf5b1",  # DiceSet_03
    "77a2155f-4b35-4f0c-e7ff-4338f91426a4",  # DiceSet_04
    "6efc8f44-cc2a-0273-d4b1-681d3faa411b",  # DiceSet_05
    "ee4989eb-aab8-968f-8674-812ea2f4bfd7",  # DiceSet_06
    "bf19bab4-4908-ef39-9065-ced469c0f877",  # DiceSet_07
    "b77b6210-ac50-4cb1-a3d5-5702fb9c744c",  # Honour
    "767d0062-d82c-279c-e16b-dfee7fe94cdd",  # HonourX
    "ee5a55ff-eb38-0b27-c5b0-f358dc306d34",  # ModBrowser
    "630daa32-70f8-3da5-41b9-154fe8410236",  # MainUI
    "e1ce736b-52e6-e713-e9e7-e6abbb15a198",  # CrossplayUI
    "55ef175c-59e3-b44b-3fb2-8f86acc5d550",  # PhotoMode
}
MODS_PATH = "./region[@id='ModuleSettings']/node[@id='root']/children/node[@id='Mods']/children"


def read_settings(path):
    if path.is_symlink() or not path.is_file():
        raise ValueError(f"Select a regular modsettings.lsx file at {path}")
    with path.open("rb") as stream:
        data = stream.read(8 * 1024**2 + 1)
    if len(data) > 8 * 1024**2:
        raise ValueError("Unexpectedly large settings file")
    return data


def parse_settings(data):
    parser = DefusedXMLParser(target=ET.TreeBuilder(insert_comments=True), forbid_dtd=True)
    try:
        root = ET.fromstring(data, parser=parser)
    except (ET.ParseError, LookupError) as error:
        raise ValueError(f"Invalid settings XML: {error}") from error
    if root.find(".//node[@id='ModOrder']") is not None:
        raise ValueError("Legacy ModOrder detected. Use a current BG3 profile.")
    groups = root.findall(MODS_PATH)
    if root.tag != "save" or len(groups) != 1:
        raise ValueError("Missing or ambiguous ModuleSettings/Mods list")
    return root, groups[0]


class Profile:
    def __init__(
        self, path: Path, data: bytes, installed: dict[str, Mod], warnings, directory, watched
    ):
        _, group = parse_settings(data)
        self.path = path
        self.directory = directory
        self.watched = watched
        self.original = data
        self.warnings = list(warnings)
        saved = {}
        for node in group:
            if node.tag is ET.Comment:
                continue
            if node.tag != "node" or node.get("id") != "ModuleShortDesc":
                raise ValueError("Unexpected entry in Mods list")
            mod = Mod.parse(node)
            if mod.uid in saved:
                raise ValueError(f"Repeated module in profile: {mod.name}")
            saved[mod.uid] = mod
        first = next(iter(saved), None)
        if first not in CAMPAIGNS or len(CAMPAIGNS.intersection(saved)) != 1:
            raise ValueError(
                "Expected one main campaign at the start of the order. "
                "Run BG3 once with the main campaign and reopen its profile."
            )
        self.campaign = saved.pop(first)
        self.mods = saved | {uid: mod for uid, mod in installed.items() if uid not in CAMPAIGNS}
        for uid, mod in saved.items():
            package = self.mods[uid]
            if package.version != mod.version:
                self.warnings.append(
                    f"{mod.name} — installed v{package.display_version}, profile v{mod.display_version}. "
                    "Reordering keeps the saved version."
                )
        self.active = list(saved)
        self.saved_order = self.active.copy()

    @classmethod
    def open(cls, path: Path, *, directory=None):
        if path.name.casefold() != "modsettings.lsx":
            raise ValueError("Select the profile’s modsettings.lsx file.")
        data = read_settings(path)
        directory = directory or mods_directory(path)
        watched = set()
        mods, warnings = scan(directory, watched=watched)
        return cls(path, data, mods, warnings, directory, watched)

    @property
    def installed_count(self):
        return sum(bool(mod.package) for mod in self.mods.values())

    @property
    def dirty(self):
        return self.active != self.saved_order

    @property
    def inactive(self):
        return sorted(
            self.mods.keys() - set(self.active), key=lambda uid: self.mods[uid].name.casefold()
        )

    def notes(self):
        notes = self.warnings.copy()
        positions = {uid: i for i, uid in enumerate(self.active)}
        for uid in self.active:
            mod = self.mods[uid]
            if not mod.package and uid not in BUILTINS:
                notes.append(f"{mod.name} — no matching package. Kept in the load order.")
            for dependency, name in mod.dependencies:
                if dependency in BUILTINS:
                    continue
                if dependency not in positions:
                    reason = "inactive" if dependency in self.mods else "not found"
                    notes.append(f"{mod.name} requires {name} ({reason}).")
                elif positions[dependency] > positions[uid]:
                    notes.append(f"Load {name} before {mod.name}.")
        return notes

    def toggle(self, uid):
        if uid in self.active:
            self.active.remove(uid)
        elif uid in self.mods:
            self.active.append(uid)

    def move(self, uid, delta):
        index = self.active.index(uid)
        target = index + delta
        if 0 <= target < len(self.active):
            self.active.insert(target, self.active.pop(index))

    def serialize(self):
        root, group = parse_settings(self.original)
        existing = {}
        for node in group.findall("node"):
            uid = Mod.parse(node).uid
            if uid != self.campaign.uid:
                existing[uid] = node
                group.remove(node)
        for uid in self.active:
            # Keep all fields, including game-specific attributes, on existing nodes.
            group.append(existing[uid] if uid in existing else self.mods[uid].descriptor())
        ET.indent(root, space="    ")
        return ET.tostring(root, encoding="utf-8", xml_declaration=True)

    def save(self):
        if self.path is None or not self.dirty:
            raise ValueError("No profile changes to apply")
        path = self.path
        updated = self.serialize()
        stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%S%fZ")
        backup = path.with_name(f"{path.name}.{stamp}.bak")
        if read_settings(path) != self.original:
            raise ValueError("Settings changed on disk. Reload the profile before applying edits.")
        with backup.open("xb") as stream:
            stream.write(self.original)
            stream.flush()
            os.fsync(stream.fileno())
        with NamedTemporaryFile(dir=path.parent, delete=False) as stream:
            temp = Path(stream.name)
            try:
                stream.write(updated)
                stream.flush()
                os.fsync(stream.fileno())
                stream.close()
                temp.chmod(stat.S_IMODE(path.stat().st_mode))
                if read_settings(path) != self.original:
                    raise ValueError("Settings changed during save. Reload the profile.")
                os.replace(temp, path)
            finally:
                temp.unlink(missing_ok=True)
        self.original = updated
        self.saved_order = self.active.copy()
        self.mods = {
            uid: mod for uid, mod in self.mods.items() if mod.package or uid in self.active
        }
        return backup
