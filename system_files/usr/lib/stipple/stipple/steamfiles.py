"""Steam's own files: read them, and change single entries without touching anything else in them.

Steam writes its settings when it closes. So nothing here may be changed while it runs: ask running() first."""
from __future__ import annotations

import mmap
import os
import pathlib
import random
import re
import shutil
import struct
import subprocess
import time

TOKEN = re.compile(r'"((?:[^"\\]|\\.)*)"|([{}])|//[^\n]*|([^\s{}"]+)', re.S)
ESCAPES = {"n": "\n", "t": "\t", "\\": "\\", '"': '"'}


class Block:
    """What is between { and } in one of Steam's text files. Keeps order and spelling; looking up ignores upper and lower case, like Steam."""

    def __init__(self, items=()): self.items: list[list] = [list(i) for i in items]; self.span = None; self.depth = 0
    def _find(self, key: str): return next((i for i in self.items if i[0].lower() == key.lower()), None)
    def get(self, key: str, default=None): i = self._find(key); return i[1] if i else default
    def text(self, key: str, default: str = "") -> str: v = self.get(key); return v if isinstance(v, str) else default
    def number(self, key: str) -> int: v = self.text(key); return int(v) if v.isdigit() else 0
    def drop(self, key: str) -> None: self.items = [i for i in self.items if i[0].lower() != key.lower()]
    def keys(self): return [i[0] for i in self.items]

    def set(self, key: str, value) -> None:
        i = self._find(key)
        if i: i[1] = value
        else: self.items.append([key, value])

    def block(self, key: str, make: bool = False) -> "Block":
        """The block with this name. An empty one that belongs to nothing if it is missing, or a new one."""
        v = self.get(key)
        if isinstance(v, Block): return v
        v = Block()
        if make: self.set(key, v)
        return v

    def __eq__(self, other): return isinstance(other, Block) and self.items == other.items

    def dump(self, depth: int = 0) -> str:
        """The way Steam writes it."""
        pad, out = "\t" * depth, []
        for key, value in self.items:
            if isinstance(value, Block): out.append(f'{pad}"{_quote(key)}"\n{pad}{{\n{value.dump(depth + 1)}{pad}}}\n')
            else: out.append(f'{pad}"{_quote(key)}"\t\t"{_quote(value)}"\n')
        return "".join(out)


def _quote(text: str) -> str: return str(text).replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n").replace("\t", "\\t")
def _plain(text: str) -> str: return re.sub(r"\\(.)", lambda m: ESCAPES.get(m[1], m[0]), text, flags=re.S) if "\\" in text else text


def parse(text: str) -> Block:
    root = Block(); root.span = (0, len(text)); stack, key = [root], None
    for t in TOKEN.finditer(text):
        if t[2] == "{":
            if key is None: raise ValueError("a block without a name")
            new = Block(); new.depth = len(stack); new.span = (t.end(), t.end()); stack[-1].items.append([key, new]); stack.append(new); key = None
        elif t[2] == "}":
            if len(stack) < 2 or key is not None: raise ValueError("a bracket too many")
            done = stack.pop(); done.span = (done.span[0], t.start())
        elif t[1] is not None or t[3] is not None:
            word = _plain(t[1]) if t[1] is not None else t[3]
            if key is None: key = word
            else: stack[-1].items.append([key, word]); key = None
    if len(stack) > 1 or key is not None: raise ValueError("the end is missing")
    return root


def splice(text: str, path: tuple[str, ...], change) -> str:
    """Changes one block and leaves every other byte of the text alone. change(block) edits it in place."""
    here, missing = parse(text), list(path)
    while missing and isinstance(here.get(missing[0]), Block): here = here.get(missing.pop(0))
    if not missing:
        change(here); body = here.dump(here.depth); a, b = here.span
        lead = "\n" if here.depth else ""
        return text[:a] + lead + body + "\t" * max(0, here.depth - 1) + text[b:]
    new = Block(); change(new)
    if not new.items: return text
    for name in reversed(missing[1:]): new = Block([[name, new]])
    a = here.span[1]
    while a > here.span[0] and text[a - 1] in " \t": a -= 1                     # in front of the closing bracket's line
    lead = "" if a == 0 or text[a - 1] == "\n" else "\n"
    return text[:a] + lead + Block([[missing[0], new]]).dump(here.depth) + text[a:]


def write(file: pathlib.Path, text: str, backup: bool = True) -> None:
    """All or nothing, and the file as it was before stays next to it."""
    file.parent.mkdir(parents=True, exist_ok=True)
    mode = 0o600
    if file.is_file():
        if file.read_text(errors="surrogateescape") == text: return
        mode = file.stat().st_mode & 0o777
        if backup: shutil.copy2(file, file.with_name(file.name + ".before-stipple"))
    fresh = file.with_name(file.name + ".stipple-new")
    with open(fresh, "w", errors="surrogateescape", opener=lambda p, f: os.open(p, f | os.O_TRUNC, mode)) as out: out.write(text); out.flush(); os.fsync(out.fileno())
    os.replace(fresh, file)


def read(file: pathlib.Path) -> str:
    try: return file.read_text(errors="surrogateescape")
    except OSError: return ""


# --- what Steam knows about every app ---------------------------------------------------------------------------------------------------------

def binary(raw, at: int = 0, names: list[str] | None = None, limit: int = 40) -> tuple[dict, int]:
    """Valve's binary format. Newer files keep the names in a list of their own."""
    def text() -> str:
        nonlocal at
        end = raw.find(b"\0", at)
        if end < 0: raise ValueError("no end")
        out = bytes(raw[at:end]).decode(errors="replace"); at = end + 1
        return out
    def number(kind: str, size: int):
        nonlocal at
        at += size
        return struct.unpack_from(kind, raw, at - size)[0]
    def level(depth: int) -> dict:
        nonlocal at
        out: dict = {}
        while at < len(raw) and depth < limit:
            kind = raw[at]; at += 1
            if kind in (8, 11): return out
            key = (names[number("<I", 4)] if names is not None else text()).lower()
            match kind:
                case 0: out[key] = level(depth + 1)
                case 1: out[key] = text()
                case 2 | 4 | 6: out[key] = number("<I", 4)
                case 3: out[key] = number("<f", 4)
                case 7 | 10: out[key] = number("<Q", 8)
                case _: raise ValueError(f"unknown kind {kind}")
        return out
    return level(0), at


def facts(appcache: pathlib.Path, wanted) -> dict[str, tuple[str, frozenset]]:
    """What kind each of these apps is, and for which systems it is made: {"570": ("game", {"windows", "linux"})}"""
    wanted = {int(a) for a in wanted if str(a).isdigit()}; out: dict = {}
    def keep(appid: int, info: dict) -> None:
        common = info.get("appinfo", info).get("common", {})
        if isinstance(common, dict) and common: out[str(appid)] = (str(common.get("type", "")).lower(), frozenset(x.strip().lower() for x in str(common.get("oslist", "")).split(",") if x.strip()))
    single = appcache / "appinfo.vdf"
    files = [single] if single.is_file() else sorted({appcache / "appinfo" / f"appinfo_{_shard(a):02{c}}.vdf" for a in wanted for c in "xX"})
    for file in files:
        try:
            with open(file, "rb") as f, mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ) as raw:
                magic = struct.unpack_from("<I", raw)[0]
                for appid, at, names in _shards(raw, wanted) if magic == 0x0756442A else _entries(raw, magic, wanted):
                    try: keep(appid, binary(raw, at, names)[0])
                    except (ValueError, IndexError, struct.error): continue
        except (OSError, ValueError, struct.error): continue
    return out


def _shard(appid: int) -> int:
    h = appid & 0xFFFFFFFF
    h ^= h >> 16; h = h * 0x85EBCA6B & 0xFFFFFFFF; h ^= h >> 13; h = h * 0xC2B2AE35 & 0xFFFFFFFF; h ^= h >> 16
    return h & 0xFF


def _entries(raw, magic: int, wanted: set[int]):
    """One big file: formats 36 to 41."""
    version = magic & 0xFF                                                      # 0x24 … 0x29
    if magic >> 8 not in (0x075644, 0x065644) or not 0x24 <= version <= 0x29: raise ValueError("an unknown format")
    names, at = None, 8
    if version >= 0x29:
        table = struct.unpack_from("<q", raw, 8)[0]; at = 16
        count = struct.unpack_from("<I", raw, table)[0]; names = [n.decode(errors="replace") for n in raw[table + 4:].split(b"\0")[:count]]
    head = 4 + 4 + (8 + 20 if version >= 0x26 else 0) + 4 + (20 if version >= 0x28 else 0)
    while at + 8 <= len(raw):
        appid, size = struct.unpack_from("<II", raw, at)
        if not appid: return
        if appid in wanted and version >= 0x27: yield appid, at + 8 + head, names
        at += 8 + size


def _shards(raw, wanted: set[int]):
    """Since the end of 2026: 256 small files."""
    count, index, many, table = struct.unpack_from("<4I", raw, 16)
    names = [n.decode(errors="replace") for n in raw[44 + index:44 + index + table].split(b"\0")[:many]]; at = 44
    for _ in range(count):
        appid, where, _, more = struct.unpack_from("<4I", raw, at); at += 16 + more
        if appid in wanted: yield appid, 44 + index + table + where + 20, names


# --- Steam itself ---------------------------------------------------------------------------------------------------------------------------------

def folder() -> pathlib.Path:
    """Where Steam keeps its things. It does not have to exist yet."""
    link = pathlib.Path.home() / ".steam/steam"
    return link.resolve() if link.is_dir() else pathlib.Path(os.environ.get("XDG_DATA_HOME") or pathlib.Path.home() / ".local/share") / "Steam"


def running() -> int:
    """Its process number, or 0. The same test that Steam's own start script does."""
    base = pathlib.Path.home() / ".steam"
    try: pid = int((base / "steam.pid").read_text())
    except (OSError, ValueError): return 0
    try: open_files = [os.readlink(f"/proc/{pid}/fd/{n}") for n in os.listdir(f"/proc/{pid}/fd")]
    except OSError: return 0
    return pid if str(base / "steam.pipe") in open_files else 0


def stop(limit: float = 45) -> bool:
    """Asks Steam to close, and waits. False if it did not: a game may still be running."""
    if not running(): return True
    subprocess.run(["steam", "-shutdown"], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=limit)
    end = time.time() + limit
    while running():
        if time.time() > end: return False
        time.sleep(0.3)
    return True


def libraries(root: pathlib.Path | None = None) -> list[Block]:
    """The library folders that Steam knows."""
    root = root or folder()
    for file in (root / "config/libraryfolders.vdf", root / "steamapps/libraryfolders.vdf"):
        try: found = parse(read(file)).block("libraryfolders")
        except ValueError: continue
        if found.items: return [v for k, v in found.items if k.isdigit() and isinstance(v, Block)]
    return []


def set_libraries(ours: str, wanted: dict[str, tuple[str, dict[str, int]]], root: pathlib.Path | None = None) -> bool:
    """Makes exactly these the library folders below `ours`: {folder: (name, {appid: size})}. Others stay as they are. True if something changed."""
    root = root or folder(); changed = False
    for file in (root / "config/libraryfolders.vdf", root / "steamapps/libraryfolders.vdf"):
        old = read(file)
        if not old and (file.parent.name == "steamapps" or not wanted): continue                       # Steam makes the second one itself
        try: before = parse(old) if old else Block()
        except ValueError: before = Block()
        have = before.block("libraryfolders")
        extra = [i for i in have.items if not i[0].isdigit()]; keep = [v for k, v in have.items if k.isdigit()]
        path = lambda v: v.text("path") if isinstance(v, Block) else str(v)
        known = {path(v): v for v in keep if path(v).startswith(ours)}
        keep = [v for v in keep if not path(v).startswith(ours)]
        if not keep: keep = [Block([["path", str(root)], ["label", ""]])]
        for place, (name, apps) in wanted.items():
            entry = known.get(place) if isinstance(known.get(place), Block) else Block([["path", place], ["label", name], ["contentid", _content(place)], ["totalsize", "0"], ["update_clean_bytes_tally", "0"], ["time_last_update_corruption", "0"]])
            entry.set("label", name); entry.set("apps", Block([[a, str(s)] for a, s in apps.items()])); keep.append(entry)
        new = Block([["libraryfolders", Block([*extra, *[[str(n), v] for n, v in enumerate(keep)]])]])
        if new != before: write(file, new.dump()); changed = True
    return changed


def _content(place: str) -> str:
    """The number that Steam gives to a library folder. It is also written inside the folder."""
    file = pathlib.Path(place) / "libraryfolder.vdf"
    try: number = parse(read(file)).block("libraryfolder").text("contentid")
    except ValueError: number = ""
    if not number: number = str(random.randrange(10 ** 17, 9 * 10 ** 18)); write(file, Block([["libraryfolder", Block([["contentid", number], ["label", ""]])]]).dump(), backup=False)
    return number


MAPPING = ("InstallConfigStore", "Software", "Valve", "Steam", "CompatToolMapping")


def set_tools(add: dict[str, str], drop: dict[str, str], root: pathlib.Path | None = None) -> dict[str, str]:
    """Which games always run with Proton. add: {appid: tool}, unless the person has chosen something already. drop: {appid: tool}, if it is still that one. Returns what was added."""
    root = root or folder(); file = root / "config/config.vdf"; old = read(file); added: dict[str, str] = {}
    def change(block: Block) -> None:
        for appid, tool in drop.items():
            if appid not in add and block.block(appid).text("name") == tool: block.drop(appid)
        for appid, tool in add.items():
            if not block.block(appid).text("name"): block.set(appid, Block([["name", tool], ["config", ""], ["priority", "250"]])); added[appid] = tool
    if not old and not add: return {}
    try: new = splice(old, MAPPING, change)
    except ValueError: return {}                                                # a damaged file is Steam's to repair
    if new != old: parse(new); write(file, new)
    return added


def proton(root: pathlib.Path | None = None) -> str:
    """The name of the tool to pick for a Windows game: the stable Proton where Steam knows that name, else the one that always exists."""
    file = (root or folder()) / "config/config.vdf"
    try: names = {b.text("name") for _, b in (parse(read(file)).block(MAPPING[0]).block(MAPPING[1]).block(MAPPING[2]).block(MAPPING[3]).block(MAPPING[4])).items if isinstance(b, Block)}
    except ValueError: names = set()
    return "proton-stable" if "proton-stable" in names else "proton_experimental"
