# BG3 Mod Manager for Linux

A native Linux desktop app for managing the load order of Baldur’s Gate 3 mods.
Activate and reorder installed mods, check for missing dependencies, and save
the result to your game profile. The app uses Python and Qt 6 through PySide6.
It runs without .NET or Wine, including when you play BG3 through Proton.

**Version 0.1.0 is an early preview.** Tests cover generated packages and
temporary profiles. In-game verification is still pending. Try the sample
profile first and keep a copy of your settings before editing a real profile.

![Sample profile with five active mods in load order and four inactive mods](Screenshots/LinuxSample.png)

## Try the sample

Install [uv](https://docs.astral.sh/uv/getting-started/installation/) on a Linux
desktop. [Download the source ZIP](https://github.com/Nikidaa/BG3ModManager-Linux/archive/refs/heads/master.zip)
and extract it, or clone this repository. Open a terminal in the folder
containing `pyproject.toml` and run the following commands.

```sh
uv sync --locked
uv run --locked bg3mm --demo
```

The sample uses fictional mods and keeps edits in memory. Try moving a mod
from **Inactive mods** to **Load order**, then drag it into position.
**Apply to game** is disabled while the sample is open.

If you prefer pip, activate a Python 3.12–3.14 virtual environment, run
`python -m pip install .`, then launch with `bg3mm --demo`.

## First launch and profile setup

Run BG3 once to create the profile, then close the game. Place each mod’s
`.pak` file directly in the `Mods` folder. If a download is a ZIP, extract
the `.pak` from it and leave the package itself intact.

```sh
uv run --locked bg3mm
```

On the first normal launch, setup asks you to confirm a profile even if
it finds only one. You can try the sample without completing setup.

1. **Choose your profile.** Select a detected profile, paste the path to
   `modsettings.lsx`, or choose **Browse**. The app searches Steam, Flatpak and
   Snap locations, including libraries listed in Steam’s `libraryfolders.vdf`.
   Use **Scan again** after creating a profile or mounting another drive.
2. **Review your profile.** Check the campaign, active mod count, settings
   file and Mods folder. Choose **Back** to change the selection or **Finish
   setup** to remember it. Setup leaves game files unchanged.

The next launch opens that profile automatically. If it moves or becomes
unreadable, setup opens again. Choose **Setup** in the editor or run
`uv run --locked bg3mm --setup` to change the startup profile. On Linux the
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
