# BG3 Mod Manager for Linux

This fork is starting a native Linux rewrite in Python and Qt 6. The first
version edits load orders for current Baldur’s Gate 3 main campaign profiles.
It runs independently of the Windows project and requires no .NET runtime.

## Run the Linux app

On a Linux desktop, install [uv](https://docs.astral.sh/uv/getting-started/installation/),
then run these commands from the repository root. The first command installs
the locked dependencies into a local virtual environment.

```sh
uv sync --locked
uv run --locked bg3mm --demo
```

The sample uses fictional mods in memory. Close it and run `uv run --locked bg3mm`
to open a game profile. You can also use
`uv run --locked bg3mm --profile "/path/to/PlayerProfiles/Public/modsettings.lsx"`.
With Python 3.12–3.14 in an activated virtual environment, `python -m pip install .`
and `bg3mm` also work.

## Edit a load order

1. Run BG3 once, then close it. The app searches common Steam, Flatpak and Snap
   locations, including libraries listed in Steam’s `libraryfolders.vdf`.
   For a custom prefix, choose **Browse for profile**. A typical Proton path
   starts at `steamapps/compatdata/1086940/pfx/drive_c/users/steamuser/AppData/Local/Larian Studios/Baldur's Gate 3/`.
2. Put unpacked `.pak` files directly in the `Mods` folder next to `PlayerProfiles`.
   Use **Reload** (F5) to rescan. The app reads metadata without unpacking the
   archive to disk.
3. Double-click a mod or press Enter to activate or deactivate it. Drag active
   rows or use Ctrl+Up and Ctrl+Down to reorder. Ctrl+F filters both lists.
   Clear the filter to resume reordering. The campaign always stays first.
4. Review **Scan notes** for unreadable packages, duplicates, version differences
   and dependency issues. Mods already listed in the profile remain in the
   order even if the package scan cannot find them.
5. Choose **Apply to game** (Ctrl+S) and confirm the target. Each save writes
   a timestamped `modsettings.lsx.*.bak` alongside the original before replacing
   it. If BG3 has changed the file, reload before editing again. To roll back,
   close BG3 and copy the desired backup over `modsettings.lsx`.

### Scope of this first version

- Supports current `Mods` lists with Gustav, GustavDev or GustavX first.
  Older profiles containing a separate `ModOrder` and custom campaigns are unsupported.
- Reads non-solid LSPK v15, v16 and v18 packages with standard
  `Mods/<folder>/meta.lsx` in the first part. Metadata can be uncompressed,
  zlib, LZ4 or Zstandard. The reader limits indexes to 64 MiB and metadata
  to 2 MiB. Overrides without metadata may still load automatically in BG3.
- Dependency notices use declarations in mod metadata. They cannot detect all
  conflicts. Existing profile descriptors are preserved when reordering.
  The app does not download, delete or update mods.
- Tested with generated packages and temporary profiles. In-game verification
  and Windows testing are still pending.

### Development

The Qt UI lives in `bg3mm/window.py`. Profile editing, discovery and the
package reader are independent of Qt. Run the tests without a display or
game install using `uv run --locked pytest -q`. Run
`uv run --locked ruff check bg3mm tests` for lint checks.

---

## Original Windows project

The upstream documentation below describes LaughingLeader’s Windows application.
Its runtime requirements and release links apply to that version.

LaughingLeader's Baldur's Gate 3 Mod Manager
=======

A mod manager for [Baldur's Gate 3](https://store.steampowered.com/app/1086940/Baldurs_Gate_3/).

**This is the only official source for the BG3 Mod Manager.** There is no "official website" beyond this repository.

# Setup

1. Run the game once if you haven't already, so a profile and the mods folders get created.
2. Make sure you have [.NET 8.0](https://dotnet.microsoft.com/en-us/download/dotnet/thank-you/runtime-desktop-8.0.15-windows-x64-installer) and [the latest C++ redistributable](https://aka.ms/vs/17/release/vc_redist.x64.exe) installed.
3. [Grab the latest release.](https://github.com/LaughingLeader/BG3ModManager/releases/latest/download/BG3ModManager_Latest.zip)
4. The BG3 Mod Manager is portable, so extract it to a non-protected folder (don't extract it to your Program Files).
5. Upon running `BG3ModManager.exe`, pathways to the game data and exe should be automatically detected.  
*If this fails, manually set the pathways in Settings -> Preferences, click 'Save', then click the 'Refresh' button so the campaign mod data is loaded.*  
![Preferences Window](/Screenshots/PreferencesWindow_GameDataPath.png?raw=true "Making sure the Game Data Path is set.")
6. Organize your active mods for the profile `Public`, then click the first export button (Export Load Order to Game), or click File -> Export Order to Game, to export your active load order to the game. This updates the `modsettings.lsx` file that the game reads.
 [![Exporting Load Orders](https://i.imgur.com/m9IBQrj.png)](https://i.imgur.com/m9IBQrj.png)

# Important Tips  
* Make sure you don't have any subfolders in your mods folder (`%LOCALAPPDATA%\Larian Studios\Baldur's Gate 3\Mods`). This causes the game to reset your `modsettings.lsx`!
* Ensure the `Game Data Path` is set in Settings -> Preferences to the game's data folder, where all the various .pak files are (Gustav.pak etc).
* Make sure you have a campaign selected (i.e. "Main"). The game must have a campaign exported to the `modsettings.lsx`, or it will fail to load the main menu scene / have other issues.
* If your `modsettings.lsx` still resets when loading into the game, this means that one or more of your mods are encountering an error, and the game is clearing the load order.

# Current Features:

* Reorganize mod load orders with a quick drag-and-drop interface. Allows reordering multiple mods at once.
  * View details about each mod, including the description and dependencies.
* Save your mod load orders to external json files for sharing or backing things up.
* Export your active mod order to various text formats (i.e. a spreadsheet). These formats will include extra data, such as the mod's steam workshop url, if any.
* Filter mods by name and properties (author, mode, etc.).
* Export load order mods to zip files (including editor mods), for easier sharing of a playthrough's mods between friends.
* Import load orders from save files.
* Shortcut buttons to all the various game-related folders (mods folder, workshop folder, game directory, etc).
* Dark and light theme support.

## Features for Mod Authors

* Extract selected mods with a few clicks. Useful for mod authors, or those wanting to study mod files for learning.
* Copy a mod's UUID or FolderName in the right click menu. Useful for if you're setting up Ext.IsModLoaded checks with the script extender, for mod support.
* You can specify custom tags in your project's meta.lsx (the "Tags" property"). Seperate tags with a semi-colon, and the mod manager will display them.
* A "Version Generator" tool is available under the Tools menu, for generating the correct number for major/minor/revision/build numbers.

[![Custom Tags](https://i.imgur.com/bxkVqssl.jpg)](https://i.imgur.com/bxkVqss.png)

# Notes

* Mod projects in the Data folder are highlighted in green. They can be used in the load order like regular mods, and even exported to zip files.
* New profiles must be made in-game. You should also run the game at least once, so all of the game's user folders are created.
* Highlight over mods to see their description and list of dependencies. Red dependencies are missing dependencies.

# Links

* [Latest Release](https://github.com/LaughingLeader/BG3ModManager/releases/latest)
* [Changelog](https://github.com/LaughingLeader/BG3ModManager/wiki/Changelog)
* [Leader's Lair Discord](https://discord.gg/j5gp6MD)

# Support

If you're feeling generous, an easy way to show support is by tipping me a coffee:

[![Tip Me a Coffee](https://i.imgur.com/NkmwXff.png)](https://ko-fi.com/LaughingLeader)

All coffee goes toward fueling future and current development efforts. Thanks!

# Building From Source  
## External Libraries  
* [lslib](https://github.com/Norbyte/lslib)

# Credits

* Thanks to [Norbyte](https://github.com/Norbyte) for creating [LSLib](https://github.com/Norbyte/lslib), which allows various features of the manager (getting data from paks, reading lsb files, just to name a few).
* [Baldur's Gate 3](https://store.steampowered.com/app/1086940/Baldurs_Gate_3/), a wonderful game from [Larian Studios](http://larian.com/)
