#!/usr/bin/python3
"""Test bench only (as root, in the bench): a made-up Windows PC with Steam on it, for vm.sh.

    winsteam.py inner                    makes /var/bench/vm/e.part, what is inside the BitLocker drive (winsteam-lock.sh puts it there)
    winsteam.py build BITLOCKER.img      makes /var/bench/vm/windows.img (C:, D:, and a BitLocker drive) and home.img
    winsteam.py later DISK.img           what Windows did in between: one game updated, one gone, one new
"""
import os
import pathlib
import random
import shutil
import struct
import subprocess
import sys

sys.dont_write_bytecode = True
sys.path[:0] = ["/src/system_files/usr/lib/stipple", "/src/tests/unit"]
from test_steamgames import _bin, acf                                           # the same made-up files as in the unit tests

from stipple import steamfiles

W = pathlib.Path("/var/bench/vm"); NAMES = ["appinfo", "appid", "common", "name", "type", "oslist"]


def sh(*argv, **kw): return subprocess.run([str(a) for a in argv], check=True, **kw)


def ntfs(name: str, size: int, label: str, fill) -> pathlib.Path:
    img, at = W / f"{name}.part", W / "m"; at.mkdir(exist_ok=True)
    img.unlink(missing_ok=True); sh("truncate", "-s", f"{size}M", img); sh("mkntfs", "-F", "-Q", "-L", label, img, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    sh("ntfs-3g", "-o", "compression", img, at)
    try: fill(at)
    finally: sh("umount", at)
    return img


def put(place: pathlib.Path, what) -> None: place.parent.mkdir(parents=True, exist_ok=True); place.write_bytes(what if isinstance(what, bytes) else what.encode())


def game(apps: pathlib.Path, appid: int, name: str, folder: str, **kw) -> None:
    put(apps / f"appmanifest_{appid}.acf", acf(str(appid), name, folder, **kw))
    for f in ("Game.exe", "bin/engine.dll", "data/Level 1.pak"): put(apps / "common" / folder / f, random.Random(f"{appid}{f}").randbytes(300_000 if f.endswith("pak") else 4000))
    put(apps / "common" / folder / "settings.ini", "[video]\nwidth=1920\n")


def drive_c(at: pathlib.Path) -> None:
    put(at / "Windows/System32/ntoskrnl.exe", "MZ"); put(at / "Users/Me/Documents/private.txt", "a secret"); steam = at / "Program Files (x86)/Steam"; apps = steam / "steamapps"
    game(apps, 1001, "Moon Racer", "Moon Racer"); game(apps, 1002, "Paper Boats", "PaperBoats"); game(apps, 228980, "Steamworks Common Redistributables", "Steamworks Shared")
    put(apps / "libraryfolders.vdf", '"libraryfolders"\n{\n\t"0"\n\t{\n\t\t"path"\t\t"C:\\\\Program Files (x86)\\\\Steam"\n\t}\n}\n'); put(apps / "downloading/1001/half.pak", "x"); put(apps / "workshop/content/1001/5/mod.txt", "a mod")
    put(steam / "appcache/librarycache/1001/library_600x900.jpg", (pathlib.Path("/usr/share/wallpapers/StippleOrbit/contents/screenshot.jpg")).read_bytes())
    # what Steam knows about them, in the format of the end of 2026
    table = b"\0".join(n.encode() for n in NAMES) + b"\0"
    for appid, systems in ((1001, "windows"), (1002, "windows,linux"), (1003, "windows")):
        blob = bytes(20) + _bin({"appinfo": {"appid": appid, "common": {"type": "game", "oslist": systems}}}, NAMES) + b"\x08"; index = struct.pack("<4I", appid, 0, len(blob), 61) + bytes(61)
        put(steam / f"appcache/appinfo/appinfo_{steamfiles._shard(appid):02x}.vdf", struct.pack("<11I", 0x0756442A, 1, 0, 256, 1, len(index), len(NAMES), len(table), len(blob), 0, 0) + index + table + blob)


def drive_d(at: pathlib.Path) -> None:
    apps = at / "SteamLibrary/steamapps"; game(apps, 1003, "Größe & Co: Ünïcode", "Größe & Co"); squeezed = apps / "common/Größe & Co/squeezed"; squeezed.mkdir()
    os.setxattr(squeezed, "system.ntfs_attrib_be", (0x800 | 0x10).to_bytes(4, "big")); put(squeezed / "text.txt", "the same line again and again\n" * 20000)


def drive_c_later(at: pathlib.Path) -> None:
    drive_c(at); apps = at / "Program Files (x86)/Steam/steamapps"; shutil.rmtree(apps / "common/PaperBoats"); (apps / "appmanifest_1002.acf").unlink()
    game(apps, 1001, "Moon Racer", "Moon Racer", build="200"); put(apps / "common/Moon Racer/Game.exe", b"new" * 2000); put(apps / "common/Moon Racer/settings.ini", "[video]\nwidth=2560\n"); game(apps, 1004, "Third One", "Third One")


def drive_e(at: pathlib.Path) -> None: put(at / "Windows/System32/ntoskrnl.exe", "MZ"); game(at / "Program Files (x86)/Steam/steamapps", 1005, "Locked Racer", "Locked Racer")


def build(bitlocker: str) -> None:
    W.mkdir(exist_ok=True); c, d = ntfs("c", 400, "OS", drive_c), ntfs("d", 300, "Games", drive_d); disk = W / "windows.img"; disk.unlink(missing_ok=True); sh("truncate", "-s", "1200M", disk)
    basic = "EBD0A0A2-B9E5-4433-87C0-68B6B72699C7"
    sh("sfdisk", "-q", disk, input=f"label: gpt\nstart=2048, size=819200, type={basic}, uuid=AAAAAAAA-0000-4000-8000-000000000001\nstart=821248, size=614400, type={basic}, uuid=BBBBBBBB-0000-4000-8000-000000000002\nstart=1435648, size=614400, type={basic}, uuid=CCCCCCCC-0000-4000-8000-000000000003\n", text=True)
    for img, start in ((c, 2048), (d, 821248), (bitlocker, 1435648)): sh("dd", f"if={img}", f"of={disk}", "bs=1M", "oflag=seek_bytes", f"seek={start * 512}", "conv=notrunc,sparse", "status=none")
    home = W / "home.img"; home.unlink(missing_ok=True); sh("truncate", "-s", "3G", home); sh("mkfs.btrfs", "-q", home)
    print("ready", subprocess.run(["md5sum", disk], capture_output=True, text=True).stdout.split()[0])


if __name__ == "__main__":
    if sys.argv[1] == "build": build(sys.argv[2])
    elif sys.argv[1] == "inner": ntfs("e", 100, "Locked", drive_e)
    else: sh("dd", f"if={ntfs('c2', 400, 'OS', drive_c_later)}", f"of={sys.argv[2]}", "bs=1M", "oflag=seek_bytes", f"seek={2048 * 512}", "conv=notrunc", "status=none")
