"""Find BG3 player settings, including Steam libraries on secondary drives."""

import os
import re
from pathlib import Path

GAME = Path("Larian Studios") / "Baldur's Gate 3"
PREFIX = Path("steamapps/compatdata/1086940/pfx/drive_c/users/steamuser/AppData/Local")


def steam_libraries(home):
    for base in (
        home / ".local/share/Steam",
        home / ".steam/steam",
        home / ".steam/root",
        home / ".var/app/com.valvesoftware.Steam/.local/share/Steam",
        home / "snap/steam/common/.local/share/Steam",
    ):
        if not base.is_dir():
            continue
        yield base
        try:
            text = (base / "steamapps/libraryfolders.vdf").read_text(errors="replace")
        except OSError:
            continue
        for folder in re.findall(r'"path"\s+"([^"]+)"', text, re.IGNORECASE):
            if Path(folder).is_absolute():
                yield Path(folder)


def discover():
    home = Path.home()
    bases = [Path(os.environ.get("XDG_DATA_HOME") or home / ".local/share")]
    if local := os.environ.get("LOCALAPPDATA"):
        bases.append(Path(local))
    bases.extend(library / PREFIX for library in steam_libraries(home))
    profiles = set()
    for base in bases:
        for path in (base / GAME / "PlayerProfiles").glob("*/modsettings.lsx"):
            if path.is_file() and not path.is_symlink():
                profiles.add(path.resolve())
    return sorted(profiles, key=lambda p: (p.parent.name != "Public", str(p)))
