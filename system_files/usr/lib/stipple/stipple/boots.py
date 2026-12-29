"""Which systems this computer can start, and starting the other one.

Windows is always started by the computer's own firmware ("start this once, then go back to normal"), never through our boot menu as a go-between. Only then
does Windows see the same start as without us, and BitLocker does not ask for its recovery key.
"""
from __future__ import annotations

import json
import os
import pathlib
import re
import subprocess
import time
from dataclasses import dataclass

ROOT = pathlib.Path("/")                        # the tests look at a made-up computer
ONCE = "/usr/libexec/stipple/boot-once"         # allowed without a password: anyone at the computer may restart it anyway
SETUP = "/usr/libexec/stipple/boot-setup"       # asks for the password
SETTINGS = "/etc/stipple/boot.json"
DEFAULTS = {"menu": True, "wait": 5, "default": "stipple"}


class Trouble(Exception):
    """Something went wrong. The message is for the person."""


@dataclass
class Entry:
    number: str                     # 0003
    name: str
    path: str = ""                  # \\EFI\\MICROSOFT\\BOOT\\BOOTMGFW.EFI
    partition: str = ""             # the partition's own id
    active: bool = True

    @property
    def kind(self) -> str:
        low, name = self.path.lower(), self.name.lower()
        if "microsoft" in low or name.startswith("windows boot manager"): return "windows"
        if re.search(r"\\efi\\(fedora|stipple|bazzite)\\", low): return "stipple"
        if re.search(r"\\efi\\(ubuntu|debian|arch|opensuse|manjaro|cachyos|mint|pop|systemd|refind|limine|steamos)[^\\]*\\", low): return "linux"
        return "other"


def _run(argv: list[str], limit: float = 20) -> tuple[int, str]:
    try: run = subprocess.run(argv, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace", timeout=limit, env={**os.environ, "LC_ALL": "C"})
    except (OSError, subprocess.TimeoutExpired) as e: return 127, str(e)
    return run.returncode, run.stdout


@dataclass
class Firmware:
    entries: list[Entry]
    order: list[str]
    current: str = ""
    next: str = ""

    def first(self, kind: str) -> Entry | None:
        """The one the computer would use: in the order of the firmware, then the rest."""
        ranked = sorted(self.entries, key=lambda e: self.order.index(e.number) if e.number in self.order else 999)
        mine = [e for e in ranked if e.kind == kind]
        if kind == "stipple": return next((e for e in mine if e.number == self.current), mine[0] if mine else None)
        return next((e for e in mine if e.active), mine[0] if mine else None)

    @property
    def windows(self) -> Entry | None: return self.first("windows")
    @property
    def stipple(self) -> Entry | None: return self.first("stipple")


def read(text: str) -> Firmware:
    """What efibootmgr prints."""
    f = Firmware([], [])
    for line in text.splitlines():
        if m := re.match(r"BootOrder:\s*(.*)", line): f.order = [n.strip().upper() for n in m[1].split(",") if n.strip()]
        elif m := re.match(r"BootCurrent:\s*([0-9A-Fa-f]{4})", line): f.current = m[1].upper()
        elif m := re.match(r"BootNext:\s*([0-9A-Fa-f]{4})", line): f.next = m[1].upper()
        elif m := re.match(r"Boot([0-9A-Fa-f]{4})(\*?)\s*(.*)", line):
            name, _, where = m[3].partition("\t")
            # efibootmgr 18 writes HD(…)/\EFI\…, older ones HD(…)/File(\EFI\…)
            path = re.search(r"(\\[^\t\s)]*?\.efi)", where, re.I)
            part = re.search(r"HD\(\d+,GPT,([0-9A-Fa-f-]{36})", where)
            f.entries.append(Entry(m[1].upper(), name.strip(), path[1] if path else "", part[1].lower() if part else "", bool(m[2])))
    return f


def firmware() -> Firmware:
    code, text = _run(["efibootmgr", "-v"])
    return read(text if code == 0 else "")


@dataclass
class Partition:
    name: str                       # nvme0n1p3
    kind: str = ""                  # ntfs, bitlocker, vfat, btrfs …
    label: str = ""
    size: int = 0
    used: int = 0
    disk: str = ""
    role: str = ""                  # windows, stipple, start, other, free
    where: str = ""                 # mounted here
    uuid: str = ""
    part: str = ""


def disks() -> list[dict]:
    """Every built-in disk with its parts, for the picture of who has how much room."""
    code, text = _run(["lsblk", "--json", "--bytes", "--output", "NAME,TYPE,SIZE,FSTYPE,LABEL,PARTLABEL,PARTTYPENAME,MOUNTPOINTS,FSUSED,MODEL,RM,UUID,PARTUUID,START,LOG-SEC,PHY-SEC"])
    if code: return []
    try: raw = json.loads(text)["blockdevices"]
    except (ValueError, KeyError): return []
    out = []
    for d in raw:
        if d.get("type") != "disk" or d.get("rm") or not d.get("size") or d["name"].startswith(("zram", "loop", "fd", "sr")): continue
        parts, end, sector = [], 1 << 20, 512
        for p in sorted(d.get("children") or [], key=lambda p: p.get("start") or 0):
            if p.get("type") != "part": continue
            start = (p.get("start") or 0) * sector
            if start - end > 200 << 20: parts.append(Partition("", size=start - end, disk=d["name"], role="free"))
            end = max(end, start + p["size"])
            parts.append(_part(p, d["name"]))
        if d["size"] - end > 200 << 20 and parts: parts.append(Partition("", size=d["size"] - end, disk=d["name"], role="free"))
        if parts: out.append({"name": d["name"], "model": (d.get("model") or "").strip(), "size": d["size"], "parts": parts})
    return out


def _part(p: dict, disk: str) -> Partition:
    kind = (p.get("fstype") or "").lower()
    held = p.get("children") or []
    places = [m for x in [p, *held] for m in (x.get("mountpoints") or []) if m]
    used = next((int(x["fsused"]) for x in [p, *held] if x.get("fsused")), 0)
    q = Partition(p["name"], kind, p.get("label") or p.get("partlabel") or "", p["size"], used, disk, uuid=p.get("uuid") or "", part=(p.get("partuuid") or "").lower())
    q.where = next((m for m in places if m.startswith(("/run/media/", "/var/mnt/", "/mnt/", "/media/"))), places[0] if places else "")
    name = (p.get("parttypename") or "").lower()
    if any(m in ("/", "/sysroot", "/var", "/boot", "/etc", "/var/home", "/usr") or m.startswith("/sysroot") for m in places): q.role = "stipple"
    elif kind == "bitlocker" or kind == "ntfs" and "recovery" not in name: q.role = "windows"
    elif kind == "vfat" and ("efi" in name or any(m.startswith("/boot") for m in places)) or "reserved" in name or "recovery" in name: q.role = "start"
    else: q.role = "other"
    return q


def settings() -> dict:
    try: raw = json.loads((ROOT / SETTINGS.lstrip("/")).read_text())
    except (OSError, ValueError): raw = {}
    out = {**DEFAULTS, **{k: v for k, v in raw.items() if k in DEFAULTS}}
    if out["default"] not in ("stipple", "windows"): out["default"] = "stipple"
    if not isinstance(out["wait"], int): out["wait"] = 5
    return out


def _ask(argv: list[str]) -> str:
    code, said = _run(["pkexec", *argv], limit=300)
    if code in (126, 127): raise Trouble("It needs your password for that.")
    if code: raise Trouble(said.strip().splitlines()[-1] if said.strip() else "That did not work.")
    return said


def once(entry: Entry) -> None:
    """The next start, and only that one, goes to this system."""
    _ask([ONCE, entry.number])


def normal() -> None: _ask([ONCE, "none"])


def restart(firmware_menu: bool = False) -> None:
    """Through the desktop first, so that open documents are asked about."""
    if firmware_menu: _run(["systemctl", "reboot", "--firmware-setup"]); return
    if os.environ.get("XDG_CURRENT_DESKTOP", "").upper().startswith("KDE") and _run(["busctl", "--user", "call", "org.kde.Shutdown", "/Shutdown", "org.kde.Shutdown", "logoutAndReboot"])[0] == 0: return
    _run(["systemctl", "reboot"])


def save(menu: bool, wait: int, default: str) -> None:
    _ask([SETUP, "menu", "on" if menu else "off", str(int(wait)), default])


def first() -> None:
    """Stipple's menu back to the front, after a Windows update moved it."""
    _ask([SETUP, "first"])


def room() -> None:
    """Stipple grows into the room that its installer still takes."""
    _ask([SETUP, "room"])


def called_off(limit: float = 45) -> None:
    """After restart(): waits for the end. Comes back only if there is none, because an app held it up and the person changed their mind."""
    begun, end = False, time.time() + limit
    while begun or time.time() < end:
        code, said = _run(["busctl", "--user", "call", "org.kde.ksmserver", "/KSMServer", "org.kde.KSMServerInterface", "isShuttingDown"])
        # no answer means that the desktop is closing, only a clear "no" counts
        if begun and code == 0 and "false" in said: return
        begun = begun or code == 0 and "true" in said
        time.sleep(1)


def to_windows() -> None:
    """Restart into Windows. Comes back only with Trouble."""
    entry = firmware().windows
    if not entry: raise Trouble("Windows is not on this computer any more.")
    once(entry); restart(); called_off(); normal()
    raise Trouble("The restart was called off. Everything is as before.")


def open_drive(p: Partition) -> str:
    """The folder with the files of this drive."""
    if p.where: return p.where
    code, said = _run(["udisksctl", "mount", "--block-device", f"/dev/{p.name}"], limit=300)
    if m := re.search(r"Mounted \S+ at (.+?)\.?\s*$", said, re.M): return m[1]
    if m := re.search(r"already mounted at [`'\"]?(.+?)['\"]?\.?\s*$", said, re.M): return m[1]
    if "NotAuthorized" in said or "dismissed" in said.lower(): raise Trouble("It needs your password for that.")
    raise Trouble("Windows has not let go of this drive. Start Windows once, and there choose Restart instead of Shut down. After that it opens here.")


def local_clock() -> bool:
    """Does this computer's clock run on local time, the way Windows expects it?"""
    return _run(["timedatectl", "show", "--property=LocalRTC", "--value"])[1].strip() == "yes"


def set_local_clock(on: bool) -> None:
    code, said = _run(["timedatectl", "set-local-rtc", "1" if on else "0"], limit=300)
    if code: raise Trouble("It needs your password for that." if "auth" in said.lower() or "denied" in said.lower() else "That did not work.")
