# BG3 Mod Manager for Linux

A native Linux desktop app for managing the load order of Baldur’s Gate 3 mods.
It finds mods installed through BG3’s in-game downloader and manual `.pak`
files in the same folder. Activate and reorder mods, check for missing
dependencies, and save the result to your game profile. The app uses Python
and Qt 6 through PySide6.
It runs without .NET or Wine, including when you play BG3 through Proton.

**Version 0.2.0** adds first-run profile setup, automatic refresh when BG3
downloads mods, and a demo that lets you preview installed mods using a
temporary copy of your profile.

This is an early preview. Tests cover generated packages and temporary
profiles. In-game verification is still pending. Keep a copy of your settings
before editing a real profile.

![Sample profile with five active mods in load order and four inactive mods](Screenshots/LinuxSample.png)

## Install and start

Install [uv](https://docs.astral.sh/uv/getting-started/installation/) on a Linux
desktop. Extract the source ZIP or clone this branch. Open a terminal in the
extracted project folder containing `pyproject.toml` and `uv.lock`.

```sh
uv sync --locked
uv run --locked bg3mm
```

The first launch opens profile setup. To open it again at any time, run
`uv run --locked bg3mm --setup` or click **Setup** in the editor.

If you prefer pip, activate a Python 3.12–3.14 virtual environment, run
`python -m pip install .`, then launch with `bg3mm`.

## Try the demo

| Start with | Command |
| --- | --- |
| The full two-step setup wizard | `uv run --locked bg3mm --demo` |
| The editor with the Public sample profile | `uv run --locked bg3mm --demo --skip-setup` |
| The same editor shortcut | `uv run --locked bg3mm --demo-fast` |

To preview **your installed mods**, run `uv run --locked bg3mm --demo`.
Select **Game · Public** or another game profile, choose **Continue**,
check the Mods folder and installed count, then choose **Preview mods**.
The wizard selects your saved profile if available and also searches for
other installations. If only **Sample** profiles appear, use **Choose game
folder** to locate BG3 or **Browse** to select `modsettings.lsx`.

**Sample · Public** and **Sample · Alternate** contain fictional mods.
Both fast shortcuts go straight to the Public sample. Click **Setup** in
the editor to switch to a game profile.

The demo reads installed packages from the game’s Mods folder and edits
a temporary copy of the profile. Try **Apply to demo** and press **F5**
to reload that copy. Closing the demo removes its settings and backups.
Your game files and startup preference stay unchanged. Launch without
demo flags to save a load order to the game.

## First launch and profile setup

Run BG3 once to create your profile. You can use the in-game mod downloader
before or after setup. Finish any downloads and close the game before
applying a load order.

On the first normal launch, setup asks you to confirm a profile even if
it finds only one. You can try the sample without completing setup.

1. **Choose your profile.** Select a detected profile, paste the path to
   `modsettings.lsx`, or choose **Browse**. The app searches Steam, Flatpak and
   Snap locations, including libraries listed in Steam’s `libraryfolders.vdf`.
   It also checks `STEAM_COMPAT_DATA_PATH` and `WINEPREFIX` when set.
   Use **Choose game folder** to select the Steam installation
   (`steamapps/common/Baldurs Gate 3`), BG3 user data, or its `Mods` folder.
   If your Proton prefix is on another drive, choose the user data folder there.
2. **Review your profile.** Check the campaign, installed and active counts, settings
   file and Mods folder. Choose **Back** to change the selection or **Finish
   setup** to remember it. Setup leaves game files unchanged.

The next launch opens that profile automatically. If it moves or becomes
unreadable, setup opens again. On Linux the
preference is stored in `$XDG_CONFIG_HOME/BG3ModManager/settings.ini`, which
defaults to `~/.config/BG3ModManager/settings.ini`.

**Open profile** (Ctrl+O) in the editor, `--profile`, and `--demo` apply only
to the current session.

For Steam Proton, look under the Steam library that contains BG3.

```text
steamapps/compatdata/1086940/pfx/drive_c/users/steamuser/AppData/Local/
└── Larian Studios/
    └── Baldur's Gate 3/
        ├── Mods/
        │   └── Example.pak
        └── PlayerProfiles/
            └── Public/
                └── modsettings.lsx
```

To open a specific profile for one session, run the following command.

```sh
uv run --locked bg3mm --profile "/path/to/PlayerProfiles/Public/modsettings.lsx"
```

## Use the in-game mod downloader

The manager reads packages directly from the `Mods` folder beside
`PlayerProfiles`. Click **Mods folder** in the editor to open it. The number
on the button counts unique installed mods with readable metadata. The
manager leaves the packages in place and never writes to the game’s `Data`
directory.

Download a mod in BG3 as usual. The editor watches the folder and
`modsettings.lsx` for changes. A new mod appears in **Inactive mods** unless
BG3 already enabled it in your profile. If you have unsaved edits, the
manager waits and shows a notice. **Reload** (**F5**) lets you discard your
edits and load the game’s current settings. You can also use it if a
download finishes without an automatic refresh.

For manual installs, place the `.pak` directly in `Mods`. If you downloaded
a ZIP, extract the `.pak` and leave the package itself intact. The scanner
also checks subfolders, skipping `Data`, `bin`, `Localization` and numbered
parts of split packages with a matching base file.

## Edit and save a load order

| Action | How |
| --- | --- |
| Activate or deactivate a mod | Double-click it or select it and press **Enter**. |
| Change load order | Drag an active mod or use **Ctrl+Up** and **Ctrl+Down**. The campaign stays first. |
| Search both lists | Press **Ctrl+F**. Clear the search to reorder mods again. |
| Rescan packages and settings | Choose **Reload** or press **F5**. |
| Undo all unsaved edits | Choose **Discard**. |
| Save to the current profile | Choose **Apply to game** or press **Ctrl+S** and confirm the file path. |

Review **Scan notes** before saving. The app flags unreadable packages,
duplicate modules, version differences, and missing, inactive or misordered
dependencies. It keeps existing profile entries when a package cannot be found.
Dependency checks rely on mod authors’ metadata and cannot detect every conflict.

### Backups and recovery

Every save creates a timestamped `modsettings.lsx.*.bak` beside the original
before replacing it. If another program changed the file since you opened it,
the app stops the save. Reload the profile and reapply your edits.

To restore an earlier load order, close BG3 and the manager, then copy the
desired backup over `modsettings.lsx`. Reopen the manager to check the order.

## Compatibility

- **Profiles** must use the current `Mods` list with Gustav, GustavDev or
  GustavX first. Custom campaigns and legacy profiles with a separate
  `ModOrder` are unsupported.
- **Packages** must use non-solid LSPK v15, v16 or v18 with
  `Mods/<folder>/meta.lsx` in the first part. The reader supports uncompressed,
  zlib, LZ4 and Zstandard metadata. The limits are 64 MiB per index and
  2 MiB per metadata file.
- **Overrides** without module metadata may load automatically in BG3.
  The editor changes the profile’s load order only. It leaves installed
  packages in place and does not download or update mods.

## Development

The Linux application lives in [bg3mm](bg3mm/). The profile editor, package
reader and discovery code run independently of Qt. The tests use temporary
files and can run without a display or game installation.

```sh
uv run --locked pytest -q
uv run --locked ruff check bg3mm tests
uv run --locked ruff format --check bg3mm tests
```

## Credits and license

This fork builds on [LaughingLeader’s BG3 Mod Manager](https://github.com/LaughingLeader/BG3ModManager).
The original Windows source remains in [src](src/). The package reader follows
the formats documented in [Norbyte’s LSLib](https://github.com/Norbyte/lslib).
Baldur’s Gate 3 is developed by [Larian Studios](https://larian.com/).

See the [MIT license](LICENSE).
