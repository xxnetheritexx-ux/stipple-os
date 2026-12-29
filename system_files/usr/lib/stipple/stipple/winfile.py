"""Look at a Windows file and say what it is, without running any of it."""
from __future__ import annotations

import dataclasses
import io
import json
import mmap
import pathlib
import re
import struct
import subprocess

from . import SHARE, one_line

KINDS = {".exe": "exe", ".scr": "exe", ".com": "exe", ".msi": "msi", ".msp": "msi", ".lnk": "lnk", ".bat": "bat", ".cmd": "bat", ".reg": "reg",
         ".msix": "store", ".msixbundle": "store", ".appx": "store", ".appxbundle": "store"}

# what each installer maker leaves in its files
MAKERS = [(b"Inno Setup", "Inno Setup"), (b"NullsoftInst", "NSIS"), (b"Nullsoft.NSIS", "NSIS"), (b".wixburn", "WiX"), (b"InstallShield", "InstallShield"),
          (b"SquirrelSetup", "Squirrel"), (b"Advanced Installer", "Advanced Installer"), (b"7zS.sfx", "7-Zip"), (b"7-Zip SFX", "7-Zip"), (b"WinRAR SFX", "WinRAR")]
SETUP_WORDS = re.compile(r"(?<![a-z])(setup|install|installer|instalador|unpacker|bootstrapper)(?![a-z])", re.I)
NOT_SETUP = re.compile(r"uninstall|unins\d", re.I)
GAME_DLLS = {"d3d8.dll", "d3d9.dll", "d3d10.dll", "d3d11.dll", "d3d12.dll", "dxgi.dll", "vulkan-1.dll", "xinput1_3.dll", "xinput1_4.dll", "xinput9_1_0.dll",
             "steam_api.dll", "steam_api64.dll", "unityplayer.dll", "eossdk-win64-shipping.dll", "galaxy64.dll"}


@dataclasses.dataclass
class WinFile:
    path: str
    kind: str = "other"               # exe, msi, lnk, bat, reg, store, dos, broken, other
    name: str = ""
    publisher: str = ""               # what the file says about itself; guard.signature() says whether that is true
    version: str = ""
    bits: int = 0
    arm: bool = False
    installer: bool = False
    maker: str = ""
    game: bool = False
    size: int = 0

    def dict(self) -> dict:
        return dataclasses.asdict(self)


def inspect(path: str | pathlib.Path) -> WinFile:
    path = pathlib.Path(path)
    info = WinFile(str(path), KINDS.get(path.suffix.lower(), "other"), size=path.stat().st_size)
    with path.open("rb") as f:
        head = f.read(8)
    if head[:2] == b"MZ":
        _exe(path, info)
    elif head == b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1":
        _msi(path, info)
    elif head[:4] == b"L\0\0\0":
        info.kind = "lnk"
    elif info.kind in ("exe", "msi", "lnk"):
        info.kind = "broken"
    info.name = info.name or title(path.stem)
    return info


def title(stem: str) -> str:
    """'My_App-Setup-1.2.3-x64' -> 'My App'"""
    text = re.sub(r"[_+]+", " ", stem)
    text = re.sub(r"(?i)[\s._-]*\(\d+\)$", "", text)
    text = re.sub(r"(?i)(?<![a-z])(setup|installer|install|x64|x86|win64|win32|windows|64bit|32bit|64-bit|32-bit|amd64|portable|latest|stable|release|full)(?![a-z])", " ", text)
    text = re.sub(r"(?i)[\s._-]*(?<![a-z0-9])v?\d+(\.\d+)+[a-z0-9.-]*", " ", text)
    text = re.sub(r"[\s.-]+", " ", text).strip()
    text = re.sub(r"(?<=[a-z0-9])(Setup|Installer)$", "", text)
    return one_line(text or stem, 60)


def _exe(path: pathlib.Path, info: WinFile) -> None:
    import pefile
    info.kind = "exe"
    try:
        pe = pefile.PE(str(path), fast_load=True)
    except (pefile.PEFormatError, ValueError, struct.error, IndexError):
        with path.open("rb") as f:
            head = f.read(4096)
        at = struct.unpack_from("<I", head, 0x3C)[0] if len(head) >= 64 else 0
        mark = head[at:at + 2] if 0 < at < len(head) - 2 else b""
        info.kind = "dos" if mark in (b"NE", b"LE", b"LX") or (mark != b"PE" and info.size < 2**20) else "broken"
        info.bits = 16 if info.kind == "dos" else 0
        return
    try:
        machine = pe.FILE_HEADER.Machine
        ends = [s.PointerToRawData + s.SizeOfRawData for s in pe.sections if s.SizeOfRawData]
        if len(pe.sections) < pe.FILE_HEADER.NumberOfSections or max(ends, default=0) > info.size:
            info.kind = "broken"                            # half a download
            return
        info.bits = {0x8664: 64, 0xAA64: 64, 0x14C: 32}.get(machine, 0)
        info.arm = machine in (0xAA64, 0x1C4, 0x1C0)
        words = {}
        try:
            pe.parse_data_directories([pefile.DIRECTORY_ENTRY["IMAGE_DIRECTORY_ENTRY_RESOURCE"], pefile.DIRECTORY_ENTRY["IMAGE_DIRECTORY_ENTRY_IMPORT"]])
            for block in getattr(pe, "FileInfo", None) or []:
                for entry in block:
                    for table in getattr(entry, "StringTable", None) or []:
                        for k, v in table.entries.items():
                            words.setdefault(k.decode("utf-8", "replace"), one_line(v.decode("utf-8", "replace")))
        except Exception:                                   # a mangled resource section is the file's problem, not ours
            pass
        dlls = {e.dll.decode("ascii", "replace").lower() for e in getattr(pe, "DIRECTORY_ENTRY_IMPORT", None) or [] if e.dll}
        sections = {s.Name.rstrip(b"\0") for s in pe.sections}
    finally:
        pe.close()
    info.publisher = words.get("CompanyName", "")
    info.version = words.get("ProductVersion", "") or words.get("FileVersion", "")
    product, described = words.get("ProductName", ""), words.get("FileDescription", "")
    said = " ".join((path.stem, product, described, words.get("InternalName", ""), words.get("OriginalFilename", "")))
    info.maker = _maker(path, sections)
    info.installer = not NOT_SETUP.search(said) and bool(info.maker or SETUP_WORDS.search(said))
    name = product if usable(product) else described
    name = re.sub(r"(?i)\s*[-–(]?\s*\b(setup|installer|install|bootstrapper)\b\)?\s*$", "", name).strip()
    info.name = name if usable(name) else ""
    around = {p.name.lower() for p in list(path.parent.iterdir())[:400]} if not info.installer else set()
    info.game = bool(dlls & GAME_DLLS or around & GAME_DLLS or any(n.endswith("_data") and n[:-5] == path.stem.lower() for n in around))


def usable(name: str) -> bool:
    return len(name) > 1 and name.lower() not in {"setup", "installer", "install", "application", "microsoft® windows® operating system", "setup/uninstall", "app", "program"}


def _maker(path: pathlib.Path, sections: set[bytes]) -> str:
    if b".wixburn" in sections: return "WiX"
    if b".ndata" in sections: return "NSIS"
    with path.open("rb") as f, mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ) as m:
        for mark, maker in MAKERS:
            for form in (mark, mark.decode().encode("utf-16-le")):
                if m.find(form, 0, 6_000_000) >= 0:
                    return maker
    return ""


def _msi(path: pathlib.Path, info: WinFile) -> None:
    info.kind, info.installer, info.maker = "msi", True, "Windows Installer"
    try:
        out = subprocess.run(["msiinfo", "export", str(path.absolute()), "Property"], capture_output=True, timeout=20)
        table = dict(line.split("\t", 1) for line in out.stdout.decode("utf-8", "replace").replace("\r", "").split("\n") if "\t" in line)
    except (OSError, subprocess.TimeoutExpired):
        return
    info.name = one_line(table.get("ProductName", ""))
    info.publisher = one_line(table.get("Manufacturer", ""))
    info.version = one_line(table.get("ProductVersion", ""))


# --- pictures -----------------------------------------------------------------------------------------------------------

def icon(path: str | pathlib.Path, target: pathlib.Path) -> bool:
    """Save the file's largest icon as a PNG."""
    from PIL import Image
    try:
        if str(path).lower().endswith(".ico"):
            raw = io.BytesIO(pathlib.Path(path).read_bytes())
        else:
            from icoextract import IconExtractor
            raw = IconExtractor(str(path)).get_icon()
        Image.MAX_IMAGE_PIXELS = 40_000_000
        image = Image.open(raw)
        sizes = image.info.get("sizes") or {image.size}
        image.size = max(sizes)
        image = image.convert("RGBA")
        target.parent.mkdir(parents=True, exist_ok=True)
        image.save(target)
        return True
    except Exception:                                       # no icon, or a broken one: the caller has a stand-in
        return False


# --- shortcuts (.lnk) ----------------------------------------------------------------------------------------------------

@dataclasses.dataclass
class Shortcut:
    target: str = ""                  # C:\Program Files\...
    arguments: str = ""
    folder: str = ""
    icon: str = ""
    description: str = ""


def shortcut(path: str | pathlib.Path) -> Shortcut | None:
    raw = pathlib.Path(path).read_bytes()[:200_000]
    try:
        return _shortcut(raw)
    except (struct.error, IndexError, UnicodeDecodeError):
        return None


def _shortcut(raw: bytes) -> Shortcut | None:
    if raw[:4] != b"L\0\0\0": return None
    flags = struct.unpack_from("<I", raw, 20)[0]
    at, out = 76, Shortcut()
    if flags & 1:                                           # list of shell items: a second way to find the target
        size = struct.unpack_from("<H", raw, at)[0]
        items = raw[at + 2:at + 2 + size]
        at += 2 + size
    else:
        items = b""
    if flags & 2:                                           # link info
        size, head, bits, _, local, _, suffix = struct.unpack_from("<7I", raw, at)
        if bits & 1:
            if head >= 0x24:
                wide = struct.unpack_from("<I", raw, at + 28)[0]
                out.target = _wide(raw, at + wide)
            if not out.target:
                out.target = _narrow(raw, at + local) + _narrow(raw, at + suffix)
        at += size
    for bit, field in ((4, "description"), (8, "relative"), (16, "folder"), (32, "arguments"), (64, "icon")):
        if not flags & bit: continue
        n = struct.unpack_from("<H", raw, at)[0]
        at += 2
        if flags & 0x80:
            text = raw[at:at + n * 2].decode("utf-16-le", "replace"); at += n * 2
        else:
            text = raw[at:at + n].decode("cp1252", "replace"); at += n
        if field != "relative": setattr(out, field, text.split("\0")[0])
    while at + 8 <= len(raw):                               # extra blocks; one can hold the target with variables such as %ProgramFiles%
        size, mark = struct.unpack_from("<II", raw, at)
        if size < 8: break
        if mark == 0xA0000001 and not out.target:
            out.target = _wide(raw, at + 8 + 260)
        at += size
    if not out.target and items:
        out.target = _from_items(items)
    out.target = _expand(out.target); out.folder = _expand(out.folder); out.icon = _expand(out.icon)
    return out


def _narrow(raw: bytes, at: int) -> str:
    return raw[at:raw.index(b"\0", at)].decode("cp1252", "replace")


def _wide(raw: bytes, at: int) -> str:
    end = at
    while end + 1 < len(raw) and raw[end:end + 2] != b"\0\0": end += 2
    return raw[at:end].decode("utf-16-le", "replace")


def _from_items(items: bytes) -> str:
    parts, at = [], 0
    while at + 2 < len(items):
        size = struct.unpack_from("<H", items, at)[0]
        if size < 3: break
        item = items[at + 2:at + size]
        at += size
        kind = item[0]
        if kind & 0x70 == 0x20:                             # a drive
            parts.append(item[1:3].decode("ascii", "replace"))
        elif kind & 0x70 == 0x30:                           # a folder or file; the long name sits in an extension block
            name = item[12:item.index(b"\0", 12)].decode("cp1252", "replace")
            mark = item.find(b"\x04\0\xef\xbe")
            if mark >= 0:
                version = struct.unpack_from("<H", item, mark - 2)[0]
                start = mark + 4 + {3: 12, 7: 30, 8: 34, 9: 38}.get(version, 38)
                name = _wide(item, start) or name
            parts.append(name)
    return "\\".join(parts)


def _expand(text: str) -> str:
    for name, value in (("ProgramFiles(x86)", r"C:\Program Files (x86)"), ("ProgramFiles", r"C:\Program Files"), ("ProgramW6432", r"C:\Program Files"), ("ProgramData", r"C:\ProgramData"),
                        ("SystemRoot", r"C:\windows"), ("windir", r"C:\windows"), ("SystemDrive", "C:"), ("LocalAppData", r"C:\users\steamuser\AppData\Local"),
                        ("AppData", r"C:\users\steamuser\AppData\Roaming"), ("UserProfile", r"C:\users\steamuser")):
        text = re.sub(re.escape(f"%{name}%"), lambda _: value, text, flags=re.I)
    return text


# --- games that cannot work here --------------------------------------------------------------------------------------------

def blocked_by_anticheat(name: str) -> str:
    """The name of the anti-cheat, if this is a game that its makers do not let run on Linux."""
    want = re.sub(r"[^a-z0-9]", "", name.lower())
    if len(want) < 4: return ""
    try:
        table = json.loads((SHARE / "anticheat.json").read_text())
    except (OSError, ValueError):
        return ""
    return table.get(want, "")
