"""Opens Windows drives for the Steam games on them. This part runs as root, started by the person's own session without a password.
So it only ever opens drives read-only, gives people nothing but the Steam folders, and trusts nothing inside a person's home folder.

    windows-games attach       {"keys": {partition: recovery key}} on stdin. Finds the Steam folders and says where to look at them, as JSON
    windows-games join ID      lays the person's own writable layer over one of them
    windows-games part [ID]    takes it away again
    windows-games done         closes what was only needed for looking
    windows-games detach       lets go of everything
"""
from __future__ import annotations

import ctypes
import errno
import grp
import json
import os
import pathlib
import pwd
import re
import stat
import subprocess
import sys
import zlib

RUN = pathlib.Path("/run/stipple/games")                                        # drives/PARTITION: only for root. UID/ID/{apps,cache}: what a person may look at
SHARE = ".local/share/stipple/windows-games"                                    # below the home folder. ID/{changes,work,steamapps}
IDENT = re.compile(r"[0-9a-f]{8}-[0-9a-f]{8}")
OPTIONS = "ro,nosuid,nodev,noatime,iocharset=utf8,uid=0,gid=0,fmask=0077,dmask=0077"
SKIP = {"windows", "users", "programdata", "$recycle.bin", "system volume information", "recovery", "perflogs", "windows.old", "windowsapps", "msocache", "config.msi", "$windows.~bt", "$windows.~ws", "common files", "microsoft", "documents and settings"}
MS_NOSUID, MS_NODEV, MS_NOATIME, UMOUNT_NOFOLLOW = 2, 4, 1024, 8
ENV = {"PATH": "/usr/bin:/usr/sbin", "LC_ALL": "C.UTF-8"}
libc = ctypes.CDLL(None, use_errno=True)


def run(*argv, stdin: str = "") -> tuple[int, str]:
    out = subprocess.run([str(a) for a in argv], input=stdin, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="surrogateescape", env=ENV)
    return out.returncode, out.stdout


def mounted(place) -> bool:
    try: return os.path.ismount(place)
    except OSError: return False


# --- drives ----------------------------------------------------------------------------------------------------------------------------------------

def partitions() -> list[dict]:
    """Built-in partitions that Windows formatted, open or locked."""
    out = []
    def walk(items, disk):
        for i in items:
            kind = (i.get("fstype") or "").lower(); part = (i.get("partuuid") or "").lower()
            if i.get("type") == "part" and kind in ("ntfs", "bitlocker") and re.fullmatch(r"[0-9a-f-]{8,40}", part) and (i.get("size") or 0) > 1 << 28:
                inner = next((c for c in i.get("children") or [] if (c.get("fstype") or "").lower() == "ntfs"), None)
                out.append({"part": part, "path": i["path"], "size": i["size"], "label": i.get("label") or (inner or {}).get("label") or "", "locked": kind == "bitlocker", "inner": inner["path"] if inner else ""})
            walk(i.get("children") or [], disk)
    try: tree = json.loads(run("lsblk", "--json", "--bytes", "--output", "NAME,PATH,TYPE,FSTYPE,PARTUUID,LABEL,SIZE,RM,TRAN")[1])["blockdevices"]
    except (ValueError, KeyError): return []
    for disk in tree:
        if disk.get("type") == "disk" and not disk.get("rm") and disk.get("tran") != "usb": walk(disk.get("children") or [], disk)
    return out


def unlock(p: dict, key: str) -> str:
    """BitLocker. "" if it is open now, or why not. The key is the 48-digit one that Windows shows, or the drive's password."""
    name = f"stipple-{p['part'][:8]}"; p["inner"] = p["inner"] or f"/dev/mapper/{name}"
    if os.path.exists(p["inner"]): return ""
    digits = re.sub(r"\D", "", key)
    if len(digits) == 48 and not re.search(r"[^\d\s-]", key): key = "-".join(digits[i:i + 6] for i in range(0, 48, 6))
    # without a key it still works for drives where Windows has not switched the protection on yet
    code, _ = run("cryptsetup", "open", "--type", "bitlk", "--readonly", p["path"], name, stdin=(key or "none") + "\n")
    return "" if code == 0 else "wrong key" if key else "locked"


def open_drive(p: dict, key: str) -> str:
    """Mounts it read-only where only root gets in."""
    base = RUN / "drives" / p["part"]
    if mounted(base): return ""
    if p["locked"] and (why := unlock(p, key)): return why
    base.mkdir(parents=True, exist_ok=True)
    code, said = run("mount", "-t", "ntfs3", "-o", OPTIONS, p["inner"] or p["path"], base)
    if code == 0: return ""
    return "busy" if "already mounted" in said or "busy" in said else "unreadable"


def close_unused() -> None:
    """Locks BitLocker drives again that nothing uses any more."""
    try: names = [n for n in os.listdir("/dev/mapper") if re.fullmatch(r"stipple-[0-9a-f]{8}", n)]
    except OSError: return
    for name in names: run("cryptsetup", "close", name)


# --- looking for Steam ----------------------------------------------------------------------------------------------------------------------------------

def _folders(place: pathlib.Path) -> list[str]:
    try:
        with os.scandir(place) as entries: return [e.name for e in entries if e.is_dir(follow_symlinks=False)]
    except OSError: return []


def _walk(base: pathlib.Path, parts: list[str]) -> pathlib.Path | None:
    """base/a/b/c, whatever the upper and lower case."""
    here = base
    for part in parts:
        if part in ("", ".", ".."): return None
        found = next((n for n in _folders(here) if n.lower() == part.lower()), None)
        if found is None: return None
        here /= found
    return here


def steam_folders(bases: list[pathlib.Path]) -> list[tuple[pathlib.Path, pathlib.Path]]:
    """Every steamapps folder: (drive, folder). Three levels deep, and wherever Steam itself says it has more."""
    found: dict[pathlib.Path, pathlib.Path] = {}; budget = 6000
    for base in bases:
        level = [base]
        for depth in range(3):
            below = []
            for place in level:
                if budget <= 0: break
                budget -= 1
                for name in _folders(place):
                    if name.lower() == "steamapps": found[place / name] = base
                    elif name.lower() not in SKIP and not name.startswith("$"): below.append(place / name)
            level = below
    for place in list(found):
        file = next((f for f in (place.parent / "config/libraryfolders.vdf", place / "libraryfolders.vdf") if f.is_file()), None)
        if file is None or file.stat().st_size > 4 << 20: continue
        for path in re.findall(r'"path"\s+"[A-Za-z]:\\\\([^"]*)"', file.read_text(errors="replace"))[:50]:
            for base in bases:
                if (more := _walk(base, [p for p in path.split("\\\\") if p] + ["steamapps"])) is not None: found.setdefault(more, base)
    return [(base, place) for place, base in found.items() if any(re.fullmatch(r"(?i)appmanifest_\d+\.acf", n) for n in os.listdir(place))]


# --- for one person ------------------------------------------------------------------------------------------------------------------------------------------

class Person:
    def __init__(self, uid: int):
        who = pwd.getpwuid(uid)
        if uid < 1000 or uid == 65534: raise PermissionError("only for people")
        self.uid, self.gid, self.name, self.home = uid, who.pw_gid, who.pw_name, who.pw_dir
        self.views = RUN / str(uid)

    def admin(self) -> bool:
        try: return grp.getgrnam("wheel").gr_gid in os.getgrouplist(self.name, self.gid)
        except KeyError: return False

    def view(self, folder: pathlib.Path, target: pathlib.Path) -> bool:
        """Shows a folder of the drive as if it were the person's own. Still read-only."""
        if mounted(target): return True
        target.mkdir(parents=True, exist_ok=True)
        # b:0:UID:1 = what belongs to root on the drive belongs to this person here
        return run("mount", "--bind", "-o", f"ro,nosuid,nodev,noatime,X-mount.idmap=u:0:{self.uid}:1 g:0:{self.gid}:1", folder, target)[0] == 0

    def folder(self, *parts: str) -> int:
        """Opens one of the person's folders with the person's own rights, so that no link in there leads anywhere they could not go themselves."""
        groups = os.getgroups()
        os.setgroups([]); os.setegid(self.gid); os.seteuid(self.uid)
        try: fd = os.open(os.path.join(self.home, SHARE, *parts), os.O_PATH | os.O_DIRECTORY | os.O_NOFOLLOW)
        finally: os.seteuid(0); os.setegid(0); os.setgroups(groups)
        info = os.fstat(fd)
        if info.st_uid != self.uid: os.close(fd); raise PermissionError("not a folder of this person")
        return fd

    # --- the commands ---------------------------------------------------------------------------------------------------------------------------------------
    def attach(self, keys: dict) -> dict:
        drives, bases, out = [], {}, []
        (RUN / "drives").mkdir(parents=True, exist_ok=True); os.chmod(RUN / "drives", 0o700)
        for p in partitions():
            why = open_drive(p, str(keys.get(p["part"], ""))[:200])
            base = RUN / "drives" / p["part"]
            letter = re.search(r" ([A-Z]): \d+/\d+/\d+$", p["label"])                 # what BitLocker says about itself: PC-NAME C: 7/4/2026
            name = "Windows" if not why and (base / "Windows/System32").is_dir() or letter and letter[1] == "C" else f"Drive {letter[1]}" if letter else re.sub(r"[\x00-\x1f/]", "", p["label"])[:32] or "Data"
            drives.append({"part": p["part"], "name": name, "size": p["size"], "bitlocker": p["locked"], "state": why or "open", "folder": ""})
            if not why: bases[base] = drives[-1]
        for base, folder in steam_folders(list(bases)):
            drive = bases[base]; path = str(folder.parent.relative_to(base)); ident = f"{drive['part'][:8]}-{zlib.crc32(path.encode(errors='surrogateescape')):08x}"
            place = self.views / ident
            if not self.view(folder, place / "apps"): drive["state"] = "unreadable"; continue
            cache = folder.parent / "appcache"
            seen = cache.is_dir() and not cache.is_symlink() and self.view(cache, place / "cache")
            out.append({"id": ident, "part": drive["part"], "drive": drive["name"], "path": path, "apps": str(place / "apps"), "cache": str(place / "cache") if seen else ""})
        # people who look after this computer can open the drive in Files, as always
        if self.admin():
            media = pathlib.Path("/run/media", self.name)
            for base, drive in bases.items():
                if not media.is_dir(): media.mkdir(parents=True); os.chmod(media, 0o750); run("setfacl", "-m", f"u:{self.uid}:rx", media)
                target = next(t for n in range(1, 99) if mounted(t := media / (drive["name"] + (f" {n}" if n > 1 else ""))) and os.stat(t).st_dev == os.stat(base).st_dev or not os.path.lexists(t))
                if self.view(base, target): drive["folder"] = str(target)
        return {"drives": drives, "libraries": out}

    def join(self, ident: str) -> None:
        lower = self.views / ident / "apps"
        if not mounted(lower): raise FileNotFoundError("look first")
        upper, work, target = (self.folder(ident, n) for n in ("changes", "work", "steamapps"))
        if os.fstat(target).st_dev != os.fstat(upper).st_dev: return              # it is there already
        options = f"lowerdir={lower},upperdir=/proc/self/fd/{upper},workdir=/proc/self/fd/{work},userxattr,index=off,metacopy=off,xino=off"
        if libc.mount(b"stipple-games", f"/proc/self/fd/{target}".encode(), b"overlay", MS_NOSUID | MS_NODEV | MS_NOATIME, options.encode()): raise OSError(ctypes.get_errno(), "mount")

    def part(self, ident: str) -> None:
        os.fchdir(self.folder(ident))
        if not mounted("steamapps"): return
        if libc.umount2(b"steamapps", UMOUNT_NOFOLLOW): raise OSError(ctypes.get_errno(), "umount")

    def all(self) -> list[str]:
        try: here = self.folder()
        except OSError: return []
        try: return [n for n in os.listdir(f"/proc/self/fd/{here}") if IDENT.fullmatch(n)]
        finally: os.close(here)

    def done(self) -> None:
        for place in [*self.views.glob("*/*"), *(RUN / "drives").glob("*")]:
            if mounted(place): run("umount", place)

    def detach(self) -> None:
        for ident in self.all(): self.part(ident)
        self.done()
        for place in pathlib.Path("/run/media", self.name).glob("*") if self.admin() else ():
            if mounted(place) and run("findmnt", "--noheadings", "--output", "OPTIONS", "--mountpoint", place)[1].find("idmapped") >= 0: run("umount", place); place.rmdir()
        close_unused()


def main(argv: list[str]) -> int:
    os.umask(0o022); os.chdir("/")
    what, ident = argv[0] if argv else "", argv[1] if len(argv) > 1 else ""
    if what not in ("attach", "join", "part", "done", "detach") or len(argv) > 2 or ident and not IDENT.fullmatch(ident) or what == "join" and not ident: print(__doc__, file=sys.stderr); return 64
    try:
        me = Person(int(os.environ["PKEXEC_UID"]))
        if what == "attach":
            try: keys = json.loads(sys.stdin.read(20000) or "{}").get("keys", {})
            except (ValueError, AttributeError): keys = {}
            print(json.dumps(me.attach(keys if isinstance(keys, dict) else {})))
        elif what == "part" and not ident:
            for each in me.all(): me.part(each)
        elif ident: getattr(me, what)(ident)
        else: getattr(me, what)()
    except KeyError: print("start this through pkexec", file=sys.stderr); return 64
    except OSError as e: print("busy" if e.errno == errno.EBUSY else e, file=sys.stderr); return 16 if e.errno == errno.EBUSY else 1
    return 0
