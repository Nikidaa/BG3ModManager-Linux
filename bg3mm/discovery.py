"""Find the user data shared by BG3's mod downloader and player profiles."""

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
        home / ".steam/debian-installation",
        home / ".var/app/com.valvesoftware.Steam/.local/share/Steam",
        home / ".var/app/com.valvesoftware.Steam/.steam/steam",
        home / "snap/steam/common/.local/share/Steam",
    ):
        if not os.path.isdir(base):
            continue
        yield base
        try:
            text = (base / "steamapps/libraryfolders.vdf").read_text(errors="replace")
        except OSError:
            continue
        for folder in re.findall(r'"path"\s+"([^"]+)"', text, re.IGNORECASE):
            if Path(folder).is_absolute():
                yield Path(folder)


def game_folders():
    home = Path.home()
    bases = [Path(os.environ.get("XDG_DATA_HOME") or home / ".local/share")]
    if local := os.environ.get("LOCALAPPDATA"):
        bases.append(Path(local))
    bases.extend(library / PREFIX for library in steam_libraries(home))
    prefixes = []
    if compat := os.environ.get("STEAM_COMPAT_DATA_PATH"):
        prefixes.append(Path(compat) / "pfx")
    if wine := os.environ.get("WINEPREFIX"):
        prefixes.append(Path(wine))
    for prefix in prefixes:
        bases.extend((prefix / "drive_c/users").glob("*/AppData/Local"))
    roots = set()
    for base in bases:
        folder = base / GAME
        try:
            if folder.is_dir():
                roots.add(folder.resolve(strict=True))
        except OSError:
            continue
    return roots


def _child(parent, name):
    """Proton can reuse Windows paths whose case differs on Linux."""
    exact = parent / name
    if os.path.exists(exact):
        return exact
    try:
        for path in parent.iterdir():
            if path.name.casefold() == name.casefold():
                return path
    except OSError:
        pass
    return exact


def mods_directory(path: Path) -> Path:
    return _child(path.parent.parent.parent, "Mods")


def data_folder(folder: Path) -> Path:
    """Accept BG3 user data, its Mods folder, or the Steam installation."""
    if folder.name.casefold() in {"mods", "playerprofiles"}:
        return folder.parent
    if (
        folder.name.casefold() in {"baldurs gate 3", "baldur's gate 3"}
        and folder.parent.name.casefold() == "common"
        and folder.parent.parent.name.casefold() == "steamapps"
    ):
        return folder.parent.parent.parent / PREFIX / GAME
    return folder


def profiles_in(folder):
    profiles = _child(folder, "PlayerProfiles")
    # Keep the path via the game directory even when PlayerProfiles is a symlink.
    return [
        path
        for child in profiles.glob("*")
        if os.path.isdir(child)
        and os.path.isfile(path := _child(child, "modsettings.lsx"))
        and not os.path.islink(path)
    ]


def discover(folder=None):
    roots = game_folders() if folder is None else [data_folder(folder)]
    profiles = {path for root in roots for path in profiles_in(root)}
    return sorted(profiles, key=lambda p: (p.parent.name.casefold() != "public", str(p)))
