"""What "Stipple Setup" (the Windows program) left on the disk to install Stipple. Runs as root, through /usr/libexec/stipple/boot-setup.

The program made a small partition for the installer, directly behind the room for Stipple, and put a line into the computer's list of systems.
The line goes away by itself with the first start. The partition stays until the person wants its room: Dual Boot, "Use it".
"""
from __future__ import annotations

import json
import os
import pathlib
import shutil
import subprocess
import tempfile

from . import boots

ROOT = pathlib.Path("/")
SETUP = "\\efi\\stipplesetup\\"
MARK = "boot/efi/EFI/fedora/stipple"            # Fedora, Bazzite and Stipple start from the same folder. With this, the Windows program knows which one it is.
BACKUP = "var/lib/stipple/partitions-before.txt"


def find() -> dict | None:
    """The installer's partition, if it follows directly after the one that Stipple lives on. Nothing else ever counts."""
    code, text = boots._run(["lsblk", "--json", "--bytes", "--output", "NAME,TYPE,PTTYPE,PARTN,START,SIZE,FSTYPE,LABEL,MOUNTPOINTS"])
    try: found = json.loads(text)["blockdevices"] if code == 0 else []
    except (ValueError, KeyError): return None
    for d in found:
        parts = sorted((p for p in d.get("children") or [] if p.get("type") == "part"), key=lambda p: p.get("start") or 0)
        for own, after in zip(parts, parts[1:]):
            gap = (after["start"] - own["start"]) * 512 - own["size"]
            if d.get("pttype") != "gpt" or own.get("fstype") != "btrfs" or not {"/sysroot", "/var"} & set(own.get("mountpoints") or []): continue
            if after.get("fstype") == "vfat" and after.get("label") == "STIPPLE" and 0 <= gap <= 8 << 20:
                return {"disk": d["name"], "own": own["name"], "own_number": own["partn"], "name": after["name"], "number": after["partn"], "size": after["size"], "mounted": [m for m in after.get("mountpoints") or [] if m]}
    return None


def _do(argv: list[str], text: str = "") -> str:
    run = subprocess.run(argv, input=text, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace")
    if run.returncode: raise boots.Trouble((run.stdout.strip().splitlines() or [f"{argv[0]} did not work"])[0])
    return run.stdout


def give_back() -> None:
    """The installer's partition goes, and Stipple's own grows into its place. This works while everything is running."""
    p = find()
    if not p: raise boots.Trouble("The installer is not there any more.")
    disk, device, own, number = f"/dev/{p['disk']}", f"/dev/{p['name']}", str(p["own_number"]), str(p["number"])
    for place in p["mounted"]: _do(["umount", place])
    with tempfile.TemporaryDirectory() as folder:                                   # look inside first: the name alone is not enough to delete something
        _do(["mount", "-t", "vfat", "-o", "ro,nosuid,nodev,noexec", device, folder])
        try: ours = os.path.exists(f"{folder}/stipple/done") and os.path.exists(f"{folder}/images/install.img")
        finally: _do(["umount", folder])
    if not ours: raise boots.Trouble("This is not Stipple's installer. Nothing was changed.")
    backup = ROOT / BACKUP; backup.parent.mkdir(parents=True, exist_ok=True); backup.write_text(_do(["sfdisk", "--dump", disk]))
    quiet = ["sfdisk", "--quiet", "--no-reread", "--no-tell-kernel", "--wipe", "never", "--wipe-partitions", "never"]
    _do([*quiet, "--delete", disk, number]); _do(["partx", "--delete", "--nr", number, disk])
    try:
        _do([*quiet, "-N", own, disk], ", +\n"); _do(["partx", "--update", "--nr", own, disk])
        _do(["btrfs", "filesystem", "resize", "max", "/var"])
    except boots.Trouble as e: raise boots.Trouble(f"The installer is gone, but Stipple could not take its room: {e}") from e


def tidy() -> None:
    """After the installation: the way into the installer is not needed any more."""
    f = boots.firmware(); efi = ROOT / "boot/efi"
    if not f.stipple: return
    for e in f.entries:
        if e.path.lower().startswith(SETUP): boots._run(["efibootmgr", "-q", "-b", e.number, "-B"])
    if ROOT == pathlib.Path("/") and not efi.is_mount(): return
    if (efi / "EFI/StippleSetup").is_dir(): shutil.rmtree(efi / "EFI/StippleSetup")
    mark = ROOT / MARK
    if mark.parent.is_dir() and not mark.exists(): mark.write_text("Stipple OS\n")
