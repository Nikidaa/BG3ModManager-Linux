import os
import struct
import zlib

import lz4.block
import pytest
import zstandard as zstd

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

CAMPAIGN = "cb555efe-2d9e-131f-8195-a89329d218ea"
FIRST = "13ea7832-82aa-4806-a6a2-fac29968ee25"
SECOND = "c132938c-b8ab-430c-9cc3-a9c0a40567d2"

SETTINGS = f"""<?xml version="1.0" encoding="UTF-8"?>
<save><version major="4" minor="8" revision="0" build="100"/>
<region id="ModuleSettings"><node id="root"><children>
<node id="Mods"><children>
<node id="ModuleShortDesc">
 <attribute id="Folder" type="LSString" value="GustavX"/>
 <attribute id="UUID" type="guid" value="{CAMPAIGN}"/>
 <attribute id="Version64" type="int64" value="145241946983074840"/>
</node>
<node id="ModuleShortDesc">
 <attribute id="Name" type="LSString" value="Old Mod"/>
 <attribute id="Folder" type="LSString" value="Old"/>
 <attribute id="UUID" type="guid" value="{FIRST}"/>
 <attribute id="Version64" type="int64" value="36028797018963968"/>
 <attribute id="Custom" value="keep"/>
</node>
</children></node></children></node></region>
<region id="Other"/><!-- keep me --></save>""".encode()


@pytest.fixture
def package():
    def make(version=18, method=2, uid=SECOND, dependency=FIRST, mod_version=36028797018963968):
        xml = f"""<save><region id="Config"><node id="root"><children><node id="ModuleInfo">
        <attribute id="Folder" type="LSString" value="Bard"/>
        <attribute id="Name" type="LSString" value="Lute &amp; Lyre"/>
        <attribute id="Author" type="LSString" value="Äva"/>
        <attribute id="UUID" type="guid" value="{uid}"/>
        <attribute id="PublishHandle" type="uint64" value="12345"/>
        <attribute id="Version64" type="int64" value="{mod_version}"/>
        </node><node id="Dependencies"><children><node id="ModuleShortDesc">
        <attribute id="Name" type="LSString" value="Old Mod"/>
        <attribute id="UUID" type="guid" value="{dependency}"/>
        </node></children></node></children></node></region></save>""".encode()
        stored = [
            xml,
            zlib.compress(xml),
            lz4.block.compress(xml, store_size=False),
            zstd.compress(xml),
        ][method]
        name = b"Mods/Bard/meta.lsx"
        raw = len(xml) if method else 0
        if version == 18:
            entry = struct.pack(
                "<256s6sBBII", name, (64).to_bytes(6, "little"), 0, 0x20 | method, len(stored), raw
            )
        else:
            entry = struct.pack("<256sQQQIIII", name, 64, len(stored), raw, 0, method, 0, 0)
        index = lz4.block.compress(entry, store_size=False)
        header = struct.pack(
            "<4sIQIBB16sH", b"LSPK", version, 64 + len(stored), len(index) + 8, 0, 0, b"", 1
        )
        return header.ljust(64, b"\0") + stored + struct.pack("<II", 1, len(index)) + index

    return make


@pytest.fixture
def settings(tmp_path, package):
    path = tmp_path / "PlayerProfiles/Public/modsettings.lsx"
    path.parent.mkdir(parents=True)
    path.write_bytes(SETTINGS)
    mods = tmp_path / "Mods"
    mods.mkdir()
    (mods / "bard.PAK").write_bytes(package())
    return path
