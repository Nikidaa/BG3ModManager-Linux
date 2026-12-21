"""Read only Mods/<folder>/meta.lsx from BG3 packages. No extraction to disk."""

import os
import re
import struct
import zlib
from dataclasses import dataclass
from pathlib import Path
from uuid import UUID
from xml.etree import ElementTree as ET

import lz4.block
import zstandard as zstd
from defusedxml.ElementTree import fromstring

# On-disk layout from External/lslib/LSLib/LS/PackageFormat.cs.
HEADER = struct.Struct("<4sIQIB")
ENTRY18 = struct.Struct("<256sIHBBII")
ENTRY15 = struct.Struct("<256sQQQIIII")
MAX_INDEX = 64 * 1024**2
MAX_META = 2 * 1024**2


def _read(stream, size):
    data = stream.read(size)
    if len(data) != size:
        raise ValueError("Truncated package")
    return data


def _decode(data, method, size):
    if method == 0:
        return data
    if not 0 < size <= MAX_META:
        raise ValueError("Invalid metadata size")
    if method == 1:
        decoder = zlib.decompressobj()
        result = decoder.decompress(data, size + 1)
        if not decoder.eof:
            raise ValueError("Invalid zlib metadata")
    elif method == 2:
        result = lz4.block.decompress(data, uncompressed_size=size)
    elif method == 3:
        decoder = zstd.ZstdDecompressor(max_window_size=MAX_META)
        with decoder.stream_reader(data) as reader:
            result = reader.read(size + 1)
    else:
        raise ValueError(f"Unknown compression method {method}")
    if len(result) != size:
        raise ValueError("Incorrect metadata size")
    return result


def metadata(stream):
    magic, version, offset, _, flags = HEADER.unpack(_read(stream, HEADER.size))
    if magic != b"LSPK" or version not in (15, 16, 18) or flags & 4:
        raise ValueError("Expected a non-solid LSPK v15, v16 or v18")
    entry = ENTRY18 if version == 18 else ENTRY15
    stream.seek(offset)
    count, compressed = struct.unpack("<II", _read(stream, 8))
    size = count * entry.size
    if not 0 < size <= MAX_INDEX or not 0 < compressed <= MAX_INDEX:
        raise ValueError("Invalid or oversized package index")
    index = lz4.block.decompress(_read(stream, compressed), uncompressed_size=size)
    if len(index) != size:
        raise ValueError("Incorrect package index size")

    found = False
    for record in entry.iter_unpack(index):
        name = record[0].partition(b"\0")[0].replace(b"\\", b"/").lower().split(b"/")
        if len(name) != 3 or name[0] != b"mods" or name[2] != b"meta.lsx":
            continue
        if version == 18:
            _, low, high, part, flags, stored, raw = record
            start = low | (high << 32)
        else:
            _, start, stored, raw, part, flags, _, _ = record
        if part or stored > MAX_META:
            raise ValueError("Multipart or oversized metadata")
        stream.seek(start)
        found = True
        yield _decode(_read(stream, stored), flags & 15, raw)
    if not found:
        raise ValueError("No module metadata (possibly an override)")


def attributes(node):
    return {a.get("id"): a.get("value", "") for a in node.findall("attribute")}


@dataclass(frozen=True)
class Mod:
    uid: str
    name: str
    folder: str
    version: int
    author: str = ""
    package: str = ""
    md5: str = ""
    publish_handle: int = 0
    dependencies: tuple[tuple[str, str], ...] = ()

    @property
    def display_version(self):
        v = self.version
        return f"{v >> 55}.{v >> 47 & 255}.{v >> 31 & 65535}.{v & 0x7FFFFFFF}"

    @classmethod
    def parse(cls, node, package="", dependencies=()):
        values = attributes(node)
        uid = str(UUID(values.get("UUID", "")))
        folder = values.get("Folder", "")
        name = values.get("Name") or folder
        version = int(values.get("Version64", values.get("Version", "0")))
        handle = int(values.get("PublishHandle") or "0")
        if not folder or not 0 <= version < 2**63 or not 0 <= handle < 2**64:
            raise ValueError(f"Invalid module information for {uid}")
        return cls(
            uid,
            name,
            folder,
            version,
            values.get("Author", ""),
            package,
            values.get("MD5", ""),
            handle,
            dependencies,
        )

    def descriptor(self):
        node = ET.Element("node", id="ModuleShortDesc")
        for key, kind, value in (
            ("Folder", "LSString", self.folder),
            ("MD5", "LSString", self.md5),
            ("Name", "LSString", self.name),
            ("PublishHandle", "uint64", self.publish_handle),
            ("UUID", "guid", self.uid),
            ("Version64", "int64", self.version),
        ):
            ET.SubElement(node, "attribute", id=key, type=kind, value=str(value))
        return node


def read_package(path, relative_name=None):
    with path.open("rb") as stream:
        for xml in metadata(stream):
            root = fromstring(xml, forbid_dtd=True)
            node = root.find(".//node[@id='ModuleInfo']")
            if node is None:
                raise ValueError("Missing ModuleInfo")
            if attributes(node).get("Type", "").lower() == "adventure":
                raise ValueError("Custom campaigns are unsupported")
            dependencies = []
            for desc in root.findall(".//node[@id='Dependencies']//node[@id='ModuleShortDesc']"):
                values = attributes(desc)
                if values.get("UUID") and values["UUID"] != "Game":
                    uid = str(UUID(values["UUID"]))
                    dependencies.append((uid, values.get("Name") or values.get("Folder") or uid))
            yield Mod.parse(node, relative_name or path.name, tuple(dependencies))


def package_files(directory, warnings, watched):
    """Walk only the selected Mods tree. A numbered part shares the base pak's index."""

    def on_error(error):
        warnings.append(f"Could not scan {error.filename} — {error.strerror}")

    for root, folders, files in os.walk(directory, onerror=on_error):
        root = Path(root)
        watched.add(root)
        folders[:] = sorted(
            f for f in folders if f.casefold() not in {"localization", "bin", "data"}
        )
        packages = {name.casefold() for name in files if name.casefold().endswith(".pak")}
        for name in sorted(files):
            folded = name.casefold()
            if folded not in packages:
                continue
            base = re.sub(r"_\d+\.pak$", ".pak", folded)
            if base != folded and base in packages:
                continue
            path = root / name
            try:
                if path.is_file():
                    watched.add(path)
                    yield path
            except OSError as error:
                on_error(error)


def scan(directory: Path, *, watched=None):
    mods, warnings = {}, []
    if watched is None:
        watched = set()
    if not os.path.isdir(directory):
        if os.path.isdir(directory.parent / "PlayerProfiles"):
            watched.add(directory.parent)
        return mods, [f"No Mods directory at {directory}"]
    for path in package_files(directory, warnings, watched):
        relative = path.relative_to(directory).as_posix()
        try:
            candidates = list(read_package(path, relative))
        except (
            OSError,
            ValueError,
            OverflowError,
            LookupError,
            ET.ParseError,
            zlib.error,
            zstd.ZstdError,
            lz4.block.LZ4BlockError,
        ) as error:
            warnings.append(f"{relative} — {error}")
            continue
        for mod in candidates:
            existing = mods.get(mod.uid)
            if existing:
                warnings.append(
                    f"Duplicate module in {existing.package} and {relative}. "
                    "Showing the highest version."
                )
                if existing.version >= mod.version:
                    continue
            mods[mod.uid] = mod
    return mods, warnings
