"""Steam games that are installed in Windows show up in Steam here as installed, without a download.

How: the Windows drive is opened read-only (drives.py). Over its steamapps folder lies a writable layer that belongs to the person and lives on the Stipple
side: updates, saves and Proton's files go there. Windows and its games stay exactly as they are. Steam gets the result as one more library folder.

Both sides may change between two visits. Then for every file the newer one counts, and Windows' own notes about a game count when it was updated there."""
from __future__ import annotations

import json
import os
import pathlib
import re
import shutil
import stat
import subprocess
import time
import zlib
from dataclasses import asdict, dataclass, field

from . import cache, games, one_line, steamfiles
from .steamfiles import Block

HELPER = "/usr/libexec/stipple/windows-games"
NOT_OURS = ("downloading", "temp", "shadercache", "compatdata", "libraryfolders.vdf", "libraryfolder.vdf", "workshop/downloads", "workshop/temp")   # belongs to Steam in Windows only
SMALL = 16 << 20                        # an older file of this size or less is kept aside, not deleted: it could be a saved game
NEVER = {"228980", "250820"}            # shared parts and SteamVR: Steam brings its own for Linux
FLAG_INSTALLED, FLAG_BROKEN = 4, 32 | 128


class Trouble(Exception): """Something the person should read."""


@dataclass
class Game:
    appid: str
    name: str
    size: int
    state: str = "ready"                # ready | updated (newer here than in Windows) | removed (the person uninstalled it here)
    drive: str = ""
    cover: str = ""


@dataclass
class Library:
    ident: str
    drive: str
    lower: pathlib.Path                 # its steamapps folder. Read-only
    cache: pathlib.Path | None
    place: pathlib.Path = field(default_factory=pathlib.Path)

    @property
    def upper(self) -> pathlib.Path: return self.place / "changes"
    @property
    def merged(self) -> pathlib.Path: return self.place / "steamapps"


def base() -> pathlib.Path: return pathlib.Path(os.path.realpath(pathlib.Path.home()), ".local/share/stipple/windows-games")        # drives.py looks in the same place
def _config() -> pathlib.Path: return pathlib.Path(os.environ.get("XDG_CONFIG_HOME") or pathlib.Path.home() / ".config") / "stipple/windows-games.json"
def _report() -> pathlib.Path: return pathlib.Path(os.environ.get("XDG_STATE_HOME") or pathlib.Path.home() / ".local/state") / "stipple/windows-games.json"


def _json(file: pathlib.Path) -> dict:
    try: found = json.loads(file.read_text())
    except (OSError, ValueError): return {}
    return found if isinstance(found, dict) else {}


def _keep(file: pathlib.Path, what: dict) -> None:
    file.parent.mkdir(parents=True, exist_ok=True); fresh = file.with_name(file.name + ".new"); fresh.write_text(json.dumps(what, indent=1)); os.replace(fresh, file)


def is_on() -> bool: return _json(_config()).get("on", True)


def _helper(*argv: str, stdin: str = "") -> str:
    try: run = subprocess.run(["pkexec", HELPER, *argv], input=stdin, capture_output=True, text=True, errors="surrogateescape", timeout=120)
    except (OSError, subprocess.TimeoutExpired) as e: raise Trouble("The Windows drive did not answer.") from e
    if run.returncode == 16: raise Trouble("A game is still running. Close it first.")
    if run.returncode: raise Trouble(f"The Windows drive could not be opened ({one_line(run.stderr, 90) or run.returncode}).")
    return run.stdout


# --- the writable layer ---------------------------------------------------------------------------------------------------------------------------------------

def _absent(path: pathlib.Path) -> bool:
    """A mark that says: this is gone here, although Windows has it."""
    try: info = os.lstat(path)
    except OSError: return False
    return stat.S_ISCHR(info.st_mode) and info.st_rdev == 0


def _hide(path: pathlib.Path) -> None:
    if _absent(path): return
    if path.is_dir() and not path.is_symlink(): shutil.rmtree(path)
    else: path.unlink(missing_ok=True)
    path.parent.mkdir(parents=True, exist_ok=True); os.mknod(path, stat.S_IFCHR | 0o600, os.makedev(0, 0))


def _alone(folder: pathlib.Path) -> bool:
    """This folder was made again from scratch here, so nothing of Windows shows through."""
    try: return os.getxattr(folder, "user.overlay.opaque", follow_symlinks=False) == b"y"
    except OSError: return False


def _newest(place: pathlib.Path) -> float:
    """When something in here was changed last. 0 if it is not there."""
    try: best = os.lstat(place).st_mtime
    except OSError: return 0
    if place.is_dir() and not place.is_symlink():
        for at, folders, files in os.walk(place):
            for name in files:
                try: best = max(best, os.lstat(os.path.join(at, name)).st_mtime)
                except OSError: pass
    return best


def newer_wins(lower: pathlib.Path, upper: pathlib.Path, aside: pathlib.Path) -> int:
    """Where both sides have a file, the newer one shows. Returns how many of Windows' files came through."""
    count = 0
    if not upper.is_dir() or upper.is_symlink() or _alone(upper): return 0
    for at, folders, files in os.walk(upper):
        here = pathlib.Path(at); other = lower / here.relative_to(upper)
        folders[:] = [n for n in folders if not (here / n).is_symlink() and not _alone(here / n) and (other / n).is_dir()]
        for name in files:
            mine, theirs = here / name, other / name; gone = _absent(mine)
            if (mine.is_symlink() and not gone) or not os.path.lexists(theirs): continue
            info = os.lstat(mine)
            if _newest(theirs) <= (info.st_ctime if gone else info.st_mtime) + 2: continue
            if gone or info.st_size > SMALL or not info.st_size: mine.unlink()
            else: place = aside / mine.relative_to(upper.parent); place.parent.mkdir(parents=True, exist_ok=True); shutil.move(mine, place)
            count += 1
    return count


def _tidy_aside(aside: pathlib.Path, keep: int = 3) -> None:
    for old in sorted((p for p in aside.glob("*") if p.is_dir()), reverse=True)[keep:]: shutil.rmtree(old, ignore_errors=True)


# --- games -----------------------------------------------------------------------------------------------------------------------------------------------------

def manifest(text: str, folder: str) -> str:
    """Windows' note about a game, the way Steam for Linux writes it for a game that runs with Proton."""
    doc = steamfiles.parse(text); app = doc.block("AppState")
    app.drop("LauncherPath"); app.drop("StagedDepots")
    for key, value in (("StateFlags", "4"), ("installdir", folder), ("UpdateResult", "0"), ("BytesToDownload", "0"), ("BytesDownloaded", "0"), ("BytesToStage", "0"), ("BytesStaged", "0"), ("StagingSize", "0"), ("TargetBuildID", "0"), ("ScheduledAutoUpdate", "0")):
        if app.get(key) is not None or key in ("StateFlags", "installdir"): app.set(key, value)
    for name in ("UserConfig", "MountedConfig"):
        block = app.block(name, make=True); block.set("platform_override_dest", "linux"); block.set("platform_override_source", "windows")
    return doc.dump()


def _stamp(app: Block) -> str:
    """Changes when the installed files of a game change. Not when it is only played."""
    depots = app.block("InstalledDepots")
    return f"{app.text('buildid')}-{zlib.crc32(repr(sorted((k, v.text('manifest') if isinstance(v, Block) else v) for k, v in depots.items)).encode()):08x}"


def _entries(folder: pathlib.Path) -> dict[str, str]:
    try: return {n.lower(): n for n in os.listdir(folder)}
    except OSError: return {}


def prepare(lib: Library, elsewhere: set[str], facts: dict, wanted: set[str] = frozenset()) -> tuple[list[Game], set[str]]:
    """Makes the writable layer fit to what Windows has now. Only while the layer is not in use. elsewhere: games that are installed here for real.
    Returns the games, and those that need to be told to use Windows' files."""
    lower, upper = lib.lower, lib.upper
    for folder in (upper, lib.place / "work"): folder.mkdir(parents=True, exist_ok=True)
    if not lib.merged.exists(): lib.merged.mkdir(); lib.merged.chmod(0o555)                             # nobody writes into it while the drive is away
    os.chmod(lib.place, 0o700); notes = _json(lib.place / "notes.json"); stamps, skipped = dict(notes.get("stamps", {})), dict(notes.get("skipped", {}))
    aside = lib.place / "older" / time.strftime("%Y-%m-%d %H.%M.%S"); names = _entries(lower)
    for name in NOT_OURS:
        first, _, second = name.partition("/")
        if first in names and (not second or second in _entries(lower / names[first])) and not os.path.lexists(upper / name): _hide(upper / name)
    common = names.get("common", "common")
    if common != "common" and not os.path.lexists(upper / "common"): (upper / "common").symlink_to(common)
    folders = _entries(lower / common); found: list[Game] = []; force: set[str] = set(); seen = set()
    for lowered, name in sorted(names.items()):
        m = re.fullmatch(r"appmanifest_(\d+)\.acf", lowered)
        if not m: continue
        appid, mine = m[1], upper / name; text = steamfiles.read(lower / name)
        try: app = steamfiles.parse(text).block("AppState")
        except ValueError: app = Block()
        title, flags, kind = one_line(app.text("name"), 80), app.number("StateFlags"), facts.get(appid, ("", frozenset()))
        folder = folders.get(app.text("installdir").lower(), "")
        why = "tool" if appid in NEVER or kind[0] == "tool" or games.TOOLS.match(title) else "unfinished" if app.text("appid") != appid or not title or not flags & FLAG_INSTALLED or flags & FLAG_BROKEN \
            else "folder" if not folder or (lower / common / folder).is_symlink() or not (lower / common / folder).is_dir() else "here" if appid in elsewhere else ""
        if why:
            if not _absent(mine): _hide(mine); skipped[appid] = why
            elif appid in skipped: skipped[appid] = why                                                 # else the person removed it here, and it stays removed
            stamps.pop(appid, None); continue
        game = Game(appid, title, app.number("SizeOnDisk"), "ready", lib.drive); seen.add(appid); found.append(game)
        changes = upper / common / folder
        if appid in wanted:                                                                             # bring it back: forget what was removed here
            if _absent(mine) or skipped.get(appid): _hide(mine); mine.unlink()
            if _absent(changes): changes.unlink()
            elif changes.is_dir():
                for at, _, files in os.walk(changes):
                    for f in files:
                        if _absent(pathlib.Path(at, f)): os.unlink(os.path.join(at, f))
                if _alone(changes): os.removexattr(changes, "user.overlay.opaque")
        elif appid in skipped and _absent(mine): mine.unlink()                                          # what stood in the way is gone
        skipped.pop(appid, None)
        if _absent(mine): game.state = "removed"; continue
        if _alone(changes): game.state = "updated"; force.add(appid); continue                          # installed again from scratch here
        newer_wins(lower / common / folder, changes, aside)
        stamp = _stamp(app)
        try: here = steamfiles.parse(steamfiles.read(mine)).block("AppState")
        except ValueError: here = Block()
        if not here.items or stamps.get(appid) != stamp:                                                # new, or updated in Windows
            if not _absent(upper / "downloading"): shutil.rmtree(upper / "downloading" / appid, ignore_errors=True)
            steamfiles.write(mine, manifest(text, folder), backup=False)
        elif _stamp(here) != stamp: game.state = "updated"; game.size = here.number("SizeOnDisk") or game.size
        stamps[appid] = stamp; notes.setdefault("folders", {})[appid] = f"{common}/{folder}"
        if not kind[1] or "linux" in kind[1]: force.add(appid)                                          # there is a Linux version too, or nobody knows
    # uninstalled in Windows: take the note away, keep small files (they may be saves)
    for appid in [a for a in stamps if a not in seen]:
        stamps.pop(appid); (upper / f"appmanifest_{appid}.acf").unlink(missing_ok=True); rest = notes.get("folders", {}).pop(appid, "")
        if rest and not (lower / rest).exists() and (upper / rest).is_dir() and not _alone(upper / rest):
            for at, _, files in os.walk(upper / rest):
                for f in files:
                    file = pathlib.Path(at, f)
                    if _absent(file) or not file.is_symlink() and file.stat().st_size > SMALL: file.unlink()
    for appid in [a for a in skipped if f"appmanifest_{a}.acf" not in names]: skipped.pop(appid)
    _tidy_aside(lib.place / "older"); _keep(lib.place / "notes.json", {**notes, "stamps": stamps, "skipped": skipped})
    return found, force


# --- everything together ------------------------------------------------------------------------------------------------------------------------------------------

def _installed_here(root: pathlib.Path) -> set[str]:
    """Games in Steam's other library folders."""
    ours = str(base()) + "/"; places = {str(root), *(l.text("path") for l in steamfiles.libraries(root))}
    return {m[1] for p in places if p and not p.startswith(ours) for f in _entries(pathlib.Path(p, "steamapps")).values() if (m := re.fullmatch(r"appmanifest_(\d+)\.acf", f))}


def look(keys: dict[str, str] | None = None) -> tuple[list[dict], list[Library]]:
    """Opens the drives. What they are and what is on them."""
    found = json.loads(_helper("attach", stdin=json.dumps({"keys": keys or {}})))
    return found["drives"], [Library(l["id"], l["drive"], pathlib.Path(l["apps"]), pathlib.Path(l["cache"]) if l["cache"] else None, base() / l["id"]) for l in found["libraries"]]


def _covers(libs: list[Library], found: list[Game]) -> None:
    """Windows' Steam has the pictures already."""
    store = cache("steam-covers"); store.mkdir(parents=True, exist_ok=True)
    for g in found:
        mine = store / f"{g.appid}.jpg"
        if not mine.is_file():
            for lib in libs:
                if lib.cache is None: continue
                hit = games.steam_pictures(lib.cache.parent, g.appid, lib.cache.name)[0]
                if hit:
                    try: shutil.copyfile(hit, mine)
                    except OSError: pass
                    break
        g.cover = str(mine) if mine.is_file() else ""


def connect(keys: dict[str, str] | None = None, wanted: set[str] = frozenset()) -> dict:
    """Finds the games in Windows and gives them to Steam. While Steam runs, it only looks: `waiting` is True then."""
    drives, libs = look(keys)
    try:
        root, busy = steamfiles.folder(), bool(steamfiles.running())
        old = _json(_report())
        if busy:                                                                                        # Steam would undo everything when it closes
            count = sum(1 for l in libs for n in _entries(l.lower) if n.startswith("appmanifest_"))
            known = {l.text("path") for l in steamfiles.libraries(root)}
            return _said({**old, "drives": drives, "waiting": bool(libs) and not all(str(l.place) in known for l in libs), "seen": count})
        ids = {m[1] for l in libs for n in _entries(l.lower) if (m := re.fullmatch(r"appmanifest_(\d+)\.acf", n))}; facts: dict = {}
        for c in [root / "appcache", *(l.cache for l in libs if l.cache)]:
            if missing := ids - facts.keys(): facts.update(steamfiles.facts(c, missing))
        elsewhere, taken, found, force, places = _installed_here(root), set(), [], set(), {}
        for lib in libs:
            _helper("part", lib.ident) if os.path.ismount(lib.merged) else None
            here, more = prepare(lib, elsewhere | taken, facts, wanted); taken |= {g.appid for g in here}
            _helper("join", lib.ident); found += here; force |= more
            places[str(lib.place)] = (lib.drive, {g.appid: g.size for g in here if g.state != "removed"})
        _covers(libs, found)
        steamfiles.set_libraries(str(base()) + "/", places, root)
        tools, tool = old.get("tools", {}), steamfiles.proton(root); ready = {g.appid for g in found if g.state != "removed"}
        added = steamfiles.set_tools({a: tool for a in force & ready}, {a: t for a, t in tools.items() if a not in ready}, root)
        return _said({"drives": drives, "games": [asdict(g) for g in sorted(found, key=lambda g: g.name.lower())], "waiting": False, "tools": {**{a: t for a, t in tools.items() if a in ready}, **added}, "when": time.time(),
                      "fresh": sorted((ready - {g["appid"] for g in old.get("games", [])}) | (set(old.get("fresh", [])) & ready))})
    finally:
        _helper("done")


def _said(report: dict) -> dict: _keep(_report(), report); return report
def report() -> dict: return _json(_report())


def news() -> tuple[list[dict], list[str]]:
    """What the person has not been told yet: new games, and drives that are still locked. Each is told once."""
    now, told = report(), _json(_config()).get("told", [])
    fresh = [g for g in now.get("games", []) if g["appid"] in now.get("fresh", [])]; locked = [d["part"] for d in now.get("drives", []) if d["state"] == "locked" and d["part"] not in told]
    if fresh: _said({**now, "fresh": []})
    if locked: _keep(_config(), {**_json(_config()), "told": [*told, *locked]})
    return fresh, locked


def switch(on: bool) -> None:
    """Off: Steam no longer sees the games from Windows. What they saved here stays."""
    if not on:
        if steamfiles.running(): raise Trouble("Steam has to be closed for that.")
        _helper("detach"); steamfiles.set_libraries(str(base()) + "/", {}); steamfiles.set_tools({}, report().get("tools", {})); _said({"drives": [], "games": []})
    _keep(_config(), {**_json(_config()), "on": on})


def used() -> int:
    """How much room the changes take here."""
    total = 0
    for at, folders, files in os.walk(base()):
        if at.count(os.sep) == str(base()).count(os.sep) + 1: folders[:] = [f for f in folders if f in ("changes", "older")]
        for f in files:
            try: total += os.lstat(os.path.join(at, f)).st_blocks * 512
            except OSError: pass
    return total


def forget() -> None:
    """Deletes what the games from Windows saved here. Windows keeps its own."""
    if is_on() or any(os.path.ismount(p) for p in base().glob("*/steamapps")): raise Trouble("Turn it off first.")
    shutil.rmtree(base())


# --- BitLocker keys: in the person's own password safe, which opens with the login ----------------------------------------------------------------------------------

def _safe(*argv: str, stdin: str | None = None) -> str:
    try: run = subprocess.run(["secret-tool", *argv], input=stdin, stdin=subprocess.DEVNULL if stdin is None else None, capture_output=True, text=True, timeout=40)
    except (OSError, subprocess.TimeoutExpired): return ""
    return run.stdout.strip() if run.returncode == 0 else ""


def saved_keys(parts: list[str]) -> dict[str, str]: return {p: key for p in parts if (key := _safe("lookup", "application", "stipple", "drive", p))}
def save_key(part: str, key: str) -> None: _safe("store", "--label=Windows drive", "application", "stipple", "drive", part, stdin=key)


def windows_drives() -> list[dict]:
    """The drives, without opening anything. No rights needed."""
    try: tree = json.loads(subprocess.run(["lsblk", "--json", "--output", "NAME,TYPE,FSTYPE,PARTUUID,RM,TRAN"], capture_output=True, text=True, timeout=20).stdout)["blockdevices"]
    except (OSError, ValueError, KeyError, subprocess.TimeoutExpired): return []
    return [{"part": (p.get("partuuid") or "").lower(), "bitlocker": p["fstype"].lower() == "bitlocker"} for d in tree if d.get("type") == "disk" and not d.get("rm") and d.get("tran") != "usb"
            for p in d.get("children") or [] if (p.get("fstype") or "").lower() in ("ntfs", "bitlocker") and p.get("partuuid")]


def forgotten() -> bool:
    """Steam runs, but does not know our folders: it made itself a new list, which it does when somebody signs in for the first time."""
    known = {l.text("path") for l in steamfiles.libraries()}
    return is_on() and bool(steamfiles.running()) and any(os.path.ismount(p) and str(p.parent) not in known for p in base().glob("*/steamapps"))


def login() -> dict:
    """At every login, before Steam starts."""
    if not is_on(): return {}
    drives = windows_drives()
    if not drives and not report().get("games"): return {}
    return connect(saved_keys([d["part"] for d in drives if d["bitlocker"]]))
