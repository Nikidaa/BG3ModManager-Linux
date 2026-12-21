"""An isolated, in-memory profile for trying the editor without a game install."""

from uuid import UUID
from xml.etree import ElementTree as ET

from .packages import Mod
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


def sample_profile():
    root = ET.fromstring("""
    <save><version major="4" minor="8" revision="0" build="100"/>
    <region id="ModuleSettings"><node id="root"><children>
    <node id="Mods"><children/></node></children></node></region></save>""")
    group = root.find(MODS_PATH)
    campaign = Mod("cb555efe-2d9e-131f-8195-a89329d218ea", "GustavX", "GustavX", 145241946983074840)
    group.append(campaign.descriptor())
    mods = {}
    for i, (name, author, major, minor) in enumerate(SAMPLE, 1):
        uid = str(UUID(int=i))
        folder = name.split()[0]
        mod = Mod(uid, name, folder, major << 55 | minor << 47, author, folder + ".pak")
        mods[uid] = mod
        if i <= 5:
            group.append(mod.descriptor())
    return Profile(None, ET.tostring(root), mods, [])
