"""What is this Linux file? Reads AppImages, .deb, .rpm, programs, scripts and archives without running anything in them."""
from __future__ import annotations

import io
import os
import pathlib
import re
import shutil
import stat
import struct
import subprocess
import tarfile
import tempfile
import zipfile
from dataclasses import dataclass, field

from . import one_line, winfile

MACHINES = {3: "x86", 62: "x86_64", 40: "arm", 183: "arm64", 243: "riscv64"}
WINDOW_LIBRARIES = re.compile(rb"lib(?:X11|xcb|wayland-client|GL|EGL|vulkan|SDL2?(?:-2\.0)?|SDL3|gtk-[34]|gtk-x11-2\.0|Qt[56]Gui|glfw|QtGui)\.so")
ARCHIVES = (".tar.gz", ".tgz", ".tar.xz", ".txz", ".tar.zst", ".tar.bz2", ".tbz2", ".tar", ".zip")
LIMIT = 40 << 20                    # nothing we want to look at inside a package is bigger


@dataclass
class LinuxFile:
    path: pathlib.Path
    kind: str = "other"             # appimage deb rpm elf script entry archive flatpak snap library broken other
    name: str = ""
    version: str = ""
    publisher: str = ""
    summary: str = ""
    arch: str = ""                  # "" when it runs anywhere
    size: int = 0
    package: str = ""               # its name for apt or dnf
    graphical: bool = True          # opens a window of its own
    system: bool = False            # brings services or drivers, which need more than an app may do
    command: str = ""               # what a .desktop file starts
    entry: dict[str, str] = field(default_factory=dict)       # the app's own Start menu entry
    main: str = ""                  # archives: the program in it
    origin: str = ""                # the website it was downloaded from, if the browser noted it

    @property
    def runs_here(self) -> bool:
        return self.arch in ("", "x86", "x86_64")


def title(stem: str) -> str:
    """cool-app_1.2.3_amd64 → Cool App"""
    stem = re.sub(r"(?i)[-_. ](x86[-_]64|amd64|x64|i[3-6]86|all|noarch|linux(?:64|32)?|64[-_]?bit|appimage|portable|glibc[\d.]*|gnu|musl|ubuntu|debian|fedora|fc\d+|el\d+|release|stable|latest|setup|installer)(?=$|[-_. ])", " ", stem + " ")
    stem = re.sub(r"[-_ ]v?\d+(?:[._]\d+)+(?:[-_.+~]?[a-z]*\d*)*(?=$|[-_ ])", " ", stem)
    words = re.sub(r"[-_ .]+", " ", stem).strip()
    return winfile.title(words) if words else ""


def desktop_entry(text: str) -> dict[str, str]:
    """The [Desktop Entry] part of a .desktop file, untranslated keys only."""
    found: dict[str, str] = {}
    inside = False
    for line in text.splitlines():
        line = line.strip()
        if line.startswith("["): inside = line == "[Desktop Entry]"; continue
        if not inside or line.startswith("#") or "=" not in line: continue
        key, value = (x.strip() for x in line.split("=", 1))
        if "[" not in key and key not in found: found[key] = value.replace("\\s", " ").replace("\\n", " ").replace("\\\\", "\\")
    return found


# --- ELF and AppImage ---------------------------------------------------------------------------------------------------------------

def _elf(head: bytes) -> dict | None:
    if len(head) < 64 or head[:4] != b"\x7fELF" or head[5] != 1: return None                    # little endian only
    wide = head[4] == 2
    kind, machine = struct.unpack_from("<HH", head, 16)
    if wide: shoff, (size, count) = struct.unpack_from("<Q", head, 40)[0], struct.unpack_from("<HH", head, 58)
    else: shoff, (size, count) = struct.unpack_from("<I", head, 32)[0], struct.unpack_from("<HH", head, 46)
    return {"wide": wide, "type": kind, "arch": MACHINES.get(machine, "other"), "shoff": shoff, "shsize": size, "shcount": count}


def appimage_offset(path: pathlib.Path) -> int:
    """Where the file system starts that is glued to the end of the little loader."""
    with open(path, "rb") as f:
        elf = _elf(f.read(64))
        if not elf: return 0
        end = elf["shoff"] + elf["shsize"] * elf["shcount"]
        if elf["shcount"]:                                                                     # the last section may lie behind the table
            f.seek(elf["shoff"] + elf["shsize"] * (elf["shcount"] - 1))
            last = f.read(elf["shsize"])
            try: offset, size = struct.unpack_from("<QQ", last, 24) if elf["wide"] else struct.unpack_from("<II", last, 16)
            except struct.error: return 0
            end = max(end, offset + size)
        return end


def _appimage(info: LinuxFile, kind: int, room: pathlib.Path) -> None:
    info.kind = "appimage"
    where = room / "app"
    wanted = ["*.desktop", ".DirIcon", "*.png", "*.svg", "usr/share/applications/*.desktop", "usr/share/pixmaps", "usr/share/icons/hicolor/*/apps", "usr/share/icons/hicolor/*/*/apps", "share/icons/hicolor/*/apps"]
    if kind == 2:
        argv = ["unsquashfs", "-o", str(appimage_offset(info.path)), "-no-progress", "-no-xattrs", "-ignore-errors", "-no-exit-code", "-processors", "2", "-d", str(where), str(info.path), *wanted]
    else:
        argv = ["7z", "x", "-y", f"-o{where}", str(info.path.resolve()), "*.desktop", ".DirIcon", "*.png", "*.svg"]
    try: subprocess.run(argv, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=60)
    except (OSError, subprocess.TimeoutExpired): return
    _from_tree(info, where)


def _inside(root: pathlib.Path, path: pathlib.Path) -> bool:
    """Is this a normal file in root, not a link to somewhere else?"""
    real = pathlib.Path(os.path.realpath(path))
    return real.is_file() and real.is_relative_to(os.path.realpath(root)) and real.stat().st_size < LIMIT


def _from_tree(info: LinuxFile, root: pathlib.Path) -> None:
    """Fill in what the app says about itself, from its unpacked .desktop file."""
    found = [p for p in [*sorted(root.glob("*.desktop")), *sorted(root.glob("usr/share/applications/*.desktop")), *sorted(root.glob("opt/**/*.desktop"))] if _inside(root, p)]
    entries = [desktop_entry(p.read_text(errors="replace")) for p in found]
    entries = [e for e in entries if e.get("Name") and e.get("NoDisplay", "").lower() != "true"] or entries
    if not entries: return
    entry = entries[0]
    info.entry = entry
    info.name = one_line(entry.get("Name"), 60) or info.name
    info.summary = one_line(entry.get("Comment") or entry.get("GenericName"), 140) or info.summary
    info.version = info.version or one_line(entry.get("X-AppImage-Version"), 24)
    info.graphical = entry.get("Terminal", "").lower() != "true"


def find_icon(info: LinuxFile, root: pathlib.Path) -> pathlib.Path | None:
    """The best picture for it among the unpacked files."""
    name = info.entry.get("Icon", "")
    if name.startswith("/"):
        direct = root / name.lstrip("/")
        if _inside(root, direct): return direct
    stem = re.sub(r"\.(png|svg|xpm)$", "", pathlib.PurePath(name).name)
    options: list[tuple[int, pathlib.Path]] = []
    for path in root.rglob("*") if root.is_dir() else ():
        if path.suffix.lower() not in (".png", ".svg") or not _inside(root, path): continue
        if stem and path.stem.lower() != stem.lower(): continue
        size = re.search(r"/(\d+)x\d+(@2)?/", str(path))
        options.append((100000 if path.suffix.lower() == ".svg" else int(size[1]) if size else path.stat().st_size // 100, path))
    if options: return max(options, key=lambda o: o[0])[1]
    spare = root / ".DirIcon"
    return spare if _inside(root, spare) else None


# --- packages ----------------------------------------------------------------------------------------------------------------------------

def _ar(path: pathlib.Path):
    """The members of a .deb, as (name, start, size)."""
    with open(path, "rb") as f:
        if f.read(8) != b"!<arch>\n": return
        while len(head := f.read(60)) == 60 and head[58:60] == b"`\n":
            size = int(head[48:58].split()[0])
            yield head[:16].decode(errors="replace").strip().rstrip("/"), f.tell(), size
            f.seek(size + size % 2, 1)


class _Part(io.RawIOBase):
    """A piece of a file, as a file of its own."""
    def __init__(self, path: pathlib.Path, start: int, size: int):
        self.f = open(path, "rb"); self.start, self.size, self.at = start, size, 0
    def readable(self): return True
    def seekable(self): return True
    def seek(self, where, whence=0):
        self.at = where if whence == 0 else self.at + where if whence == 1 else self.size + where
        return self.at
    def tell(self): return self.at
    def readinto(self, room):
        self.f.seek(self.start + self.at)
        data = self.f.read(min(len(room), max(0, self.size - self.at)))
        room[:len(data)] = data; self.at += len(data)
        return len(data)
    def close(self): self.f.close(); super().close()


PICTURES = re.compile(r"^(?:\./)?(?:usr/share/applications/[^/]+\.desktop|usr/share/pixmaps/[^/]+\.(?:png|svg)|usr/share/icons/hicolor/[^/]+/apps/[^/]+\.(?:png|svg)|opt/.+\.desktop)$")
SYSTEM_PARTS = re.compile(r"^(?:\./|/)?(?:usr/)?(?:lib/systemd/system/[^/]+\.service|lib/modules/|src/[^/]+/dkms\.conf|etc/udev/rules\.d/|lib/udev/rules\.d/)")


def _pick(tar: tarfile.TarFile, where: pathlib.Path) -> bool:
    """Unpack only Start menu entries and icons. Says whether the package also brings services or drivers."""
    system, budget, links = False, LIMIT, []
    def keep(member) -> int:
        target = where / member.name.lstrip("./")
        if not target.resolve().is_relative_to(where.resolve()): return 0
        try: raw = tar.extractfile(member).read(budget)
        except (KeyError, AttributeError): return 0                                             # a link that leads out of the package
        target.parent.mkdir(parents=True, exist_ok=True); target.write_bytes(raw)
        return len(raw)
    for member in tar:
        name = member.name.lstrip("./")
        system = system or bool(SYSTEM_PARTS.match(name))
        if not PICTURES.match(name): continue
        if member.isfile() and member.size < budget: budget -= keep(member)
        elif member.issym() or member.islnk(): links.append(member)
    for member in links[:50]: budget -= keep(member)
    return system


def _deb(info: LinuxFile, room: pathlib.Path) -> None:
    info.kind = "deb"
    parts = {name.split(".tar")[0]: (start, size) for name, start, size in _ar(info.path) if ".tar" in name}
    if "control" not in parts or "data" not in parts: info.kind = "broken"; return
    if sum(parts["data"]) > info.size: info.kind = "broken"; return                             # the download stopped half way
    with tarfile.open(fileobj=io.BufferedReader(_Part(info.path, *parts["control"]))) as tar:
        member = next((m for m in tar if m.name.lstrip("./") == "control" and m.isfile()), None)
        text = tar.extractfile(member).read(1 << 20).decode(errors="replace") if member else ""
    fields = {}
    for line in text.splitlines():
        if line[:1] not in (" ", "\t") and ":" in line: k, v = line.split(":", 1); fields[k.strip().lower()] = v.strip()
    info.package = fields.get("package", "")
    if not re.fullmatch(r"[a-z0-9][a-z0-9+.-]+", info.package): info.kind = "broken"; return
    info.version = one_line(re.sub(r"^\d+:", "", fields.get("version", "")), 24)
    info.publisher = one_line(re.sub(r"\s*<[^>]*>", "", fields.get("maintainer", "")), 60)
    info.summary = one_line(fields.get("description"), 140)
    info.arch = {"amd64": "x86_64", "i386": "x86", "all": "", "arm64": "arm64", "armhf": "arm"}.get(fields.get("architecture", ""), fields.get("architecture", ""))
    info.name = title(info.package)
    info.graphical = False
    with tarfile.open(fileobj=io.BufferedReader(_Part(info.path, *parts["data"]), 1 << 20)) as tar: info.system = _pick(tar, room / "app")
    _from_tree(info, room / "app")


def _rpm(info: LinuxFile, room: pathlib.Path) -> None:
    info.kind = "rpm"
    ask = ["rpm", "-qp", "--nosignature", "--nodigest", "--qf", "%{NAME}\\n%{VERSION}\\n%{VENDOR}\\n%{PACKAGER}\\n%{ARCH}\\n%{SUMMARY}\\n", "--", str(info.path)]
    run = subprocess.run(ask, capture_output=True, text=True, errors="replace", timeout=30, env={**os.environ, "LC_ALL": "C.UTF-8"})
    lines = run.stdout.splitlines()
    if run.returncode or len(lines) < 6 or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9+._-]*", lines[0]): info.kind = "broken"; return
    info.package, info.version = lines[0], one_line(lines[1], 24)
    info.publisher = next((one_line(re.sub(r"\s*<[^>]*>", "", x), 60) for x in lines[2:4] if x and x != "(none)"), "")
    info.arch = {"noarch": "", "i686": "x86", "i386": "x86", "aarch64": "arm64"}.get(lines[4], lines[4])
    info.summary, info.name = one_line(lines[5], 140), title(info.package)
    info.graphical = False
    names = subprocess.run(["rpm", "-qpl", "--nosignature", "--nodigest", "--", str(info.path)], capture_output=True, text=True, errors="replace", timeout=30).stdout.splitlines()
    info.system = any(SYSTEM_PARTS.match(n) for n in names)
    wanted = [n for n in names if PICTURES.match(n.lstrip("/"))]
    if not wanted: return
    where = room / "app"; where.mkdir(parents=True, exist_ok=True)
    # rpm2archive gives a .tar.gz, which Python reads safely
    with open(info.path, "rb") as raw, open(room / "content.tgz", "wb") as out:
        run = subprocess.run(["rpm2archive", "-"], stdin=raw, stdout=out, stderr=subprocess.DEVNULL, timeout=120)
    if run.returncode: return
    with tarfile.open(room / "content.tgz") as tar: _pick(tar, where)
    (room / "content.tgz").unlink()
    _from_tree(info, where)


# --- archives ------------------------------------------------------------------------------------------------------------------------------

def _members(path: pathlib.Path):
    """(name, size, executable, read) of every file in an archive."""
    if zipfile.is_zipfile(path):
        with zipfile.ZipFile(path) as z:
            for m in z.infolist():
                if not m.is_dir(): yield m.filename, m.file_size, bool(m.external_attr >> 16 & 0o111), lambda n, m=m: z.open(m).read(n)
    else:
        with tarfile.open(path) as t:
            for m in t:
                if m.isfile(): yield m.name, m.size, bool(m.mode & 0o111), lambda n, m=m: t.extractfile(m).read(n)


def _archive(info: LinuxFile, room: pathlib.Path) -> None:
    """A folder with a program in it? Finds the program that is most likely the one to start."""
    label = re.sub(r"[^a-z0-9]", "", title(re.sub(r"(?i)\.(tar\.\w+|tgz|txz|tbz2|tar|zip)$", "", info.path.name)).lower())
    best, count = (0, ""), 0
    entry = {}
    for name, size, runs, read in _members(info.path):
        count += 1
        if count > 60000: break
        parts = pathlib.PurePosixPath(name).parts
        if len(parts) > 4 or any(p == ".." for p in parts): continue
        stem = re.sub(r"[^a-z0-9]", "", re.sub(r"(?i)[-_.](x86_64|x64|linux.*|sh|bin)$", "", parts[-1]).lower())
        if parts[-1].endswith(".desktop") and size < 1 << 16 and not entry: entry = desktop_entry(read(size).decode(errors="replace")); continue
        if not runs or ".so" in parts[-1] or parts[-1].endswith((".py", ".pl", ".html", ".png", ".txt", ".md", ".json", ".js", ".exe", ".dll")): continue
        head = read(64)
        elf = _elf(head)
        if not (elf and elf["type"] in (2, 3) or head[:2] == b"#!"): continue
        if re.search(r"(?i)crash|sandbox|unins|helper|update|chrome_|report", parts[-1]): continue
        points = 40 - 8 * len(parts) + (30 if elf else 14)
        if stem and label and (stem == label or stem.startswith(label) or label.startswith(stem) and len(stem) > 2): points += 40
        if parts[-2:-1] == ("bin",): points += 12
        if points > best[0]: best = (points, name); info.arch = elf["arch"] if elf else info.arch
    if not best[1]: return
    info.kind, info.main = "archive", best[1]
    if entry.get("Name"):
        info.entry = entry; info.name = one_line(entry["Name"], 60); info.summary = one_line(entry.get("Comment"), 140)


# --- the one to call ---------------------------------------------------------------------------------------------------------------------------

def _origin(path: pathlib.Path) -> str:
    try: address = os.getxattr(path, "user.xdg.origin.url").decode(errors="replace")
    except OSError: return ""
    host = re.match(r"https?://(?:www\.)?([A-Za-z0-9.-]+)", address)
    return host[1].lower() if host else ""


def inspect(path: pathlib.Path, room: pathlib.Path | None = None) -> LinuxFile:
    """room is an empty folder for the few files we want to look at, such as the icon. It is made if missing."""
    path = pathlib.Path(path)
    room = room or pathlib.Path(tempfile.mkdtemp(prefix="stipple-look-"))
    room.mkdir(parents=True, exist_ok=True)
    info = LinuxFile(path=path, size=path.stat().st_size, origin=_origin(path))
    low = path.name.lower()
    info.name = title(re.sub(r"(?i)\.(tar\.\w+|tgz|txz|tbz2|tar|zip|appimage|deb|rpm|run|sh|bin|x86_64|x86|desktop|flatpakref|flatpak|snap)$", "", path.name)) or one_line(path.name, 40)
    with open(path, "rb") as f: head = f.read(4096)
    elf = _elf(head)
    try:
        if elf:
            info.arch = elf["arch"]
            if head[8:10] == b"AI" and head[10] in (1, 2): _appimage(info, head[10], room)
            elif low.endswith(".appimage"): _appimage(info, 2, room)                              # some leave the mark out
            elif elf["type"] == 3 and (".so" in low or b"/ld-" not in head and b"GNU_STACK" not in head and low.startswith("lib")): info.kind = "library"
            elif elf["type"] in (2, 3):
                info.kind = "elf"
                with open(path, "rb") as f: info.graphical = bool(WINDOW_LIBRARIES.search(f.read(LIMIT)))
        elif low.endswith(".appimage"): info.kind = "broken"
        elif head.startswith(b"!<arch>\n") and b"debian-binary" in head[:80]: _deb(info, room)
        elif head.startswith(b"\xed\xab\xee\xdb"): _rpm(info, room)
        elif low.endswith((".deb", ".rpm")): info.kind = "broken"
        elif low.endswith((".flatpakref", ".flatpak")): info.kind = "flatpak"
        elif low.endswith(".snap") or head.startswith(b"hsqs") and low.endswith(".snap"): info.kind = "snap"
        elif low.endswith(".desktop") or head.lstrip().startswith(b"[Desktop Entry]"):
            info.kind = "entry"; info.entry = desktop_entry(path.read_text(errors="replace")[:1 << 20])
            info.name = one_line(info.entry.get("Name"), 60) or info.name; info.summary = one_line(info.entry.get("Comment"), 140)
            info.command = info.entry.get("Exec", ""); info.graphical = info.entry.get("Terminal", "").lower() != "true"
        elif head.startswith(b"#!") or low.endswith((".sh", ".run", ".bash")):
            info.kind = "script"; info.graphical = False
        elif low.endswith(ARCHIVES) or tarfile.is_tarfile(path): _archive(info, room)
    except (tarfile.TarError, zipfile.BadZipFile, EOFError, ValueError, struct.error, subprocess.TimeoutExpired): info.kind = "broken"
    except OSError: info.kind = "broken"
    except Exception as e:                                                                           # the decompressors have errors of their own
        if type(e).__module__.split(".")[0] in ("lzma", "zlib", "_lzma", "compression", "_zstd"): info.kind = "broken"
        else: raise
    return info


def take_icon(info: LinuxFile, room: pathlib.Path, target: pathlib.Path) -> pathlib.Path | None:
    """Copy its picture to target (without an ending), as .png or .svg."""
    found = find_icon(info, room / "app")
    if not found: return None
    raw = found.read_bytes()
    target.parent.mkdir(parents=True, exist_ok=True)
    if raw[:8] == b"\x89PNG\r\n\x1a\n":
        from PIL import Image
        try:
            with Image.open(io.BytesIO(raw)) as picture:
                if picture.width * picture.height > 4096 * 4096: return None
                picture = picture.convert("RGBA")
                if max(picture.size) > 512: picture.thumbnail((512, 512))
                out = target.with_suffix(".png"); picture.save(out)
                return out
        except Exception: return None
    if b"<svg" in raw[:4000]:
        out = target.with_suffix(".svg"); out.write_bytes(raw)
        return out
    return None


def make_runnable(path: pathlib.Path) -> None:
    mode = path.stat().st_mode
    if not mode & stat.S_IXUSR: path.chmod(mode | stat.S_IXUSR)


def clean(room: pathlib.Path) -> None:
    shutil.rmtree(room, ignore_errors=True)
