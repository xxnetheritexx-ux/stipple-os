#!/usr/bin/python3
"""Test bench only (as root, in the bench): "The installer still takes 8 GB: use it", on a real disk image with a mounted system partition."""
import hashlib
import json
import os
import pathlib
import subprocess
import sys

sys.dont_write_bytecode = True
MB = 1 << 20; image = pathlib.Path("/var/bench/room.img"); bad = []
PARTS = [(1, 1, 100, "C12A7328-F81F-11D2-BA4B-00A0C93EC93B"), (3, 101, 500, "EBD0A0A2-B9E5-4433-87C0-68B6B72699C7"), (6, 601, 200, "BC13C2FF-59E6-4262-A352-B275FD6F7172"), (7, 801, 1000, "0FC63DAF-8483-4772-8E79-3D69D8477DE4"), (5, 1801, 700, "EBD0A0A2-B9E5-4433-87C0-68B6B72699C7"), (4, 2501, 100, "DE94BBA4-06D1-4D40-A16A-BFD50179D6AC")]


def sh(*argv, **kw): return subprocess.run([str(a) for a in argv], check=True, capture_output=True, text=True, **kw).stdout
def ok(what, yes, more=""): print("good " if yes else "BAD  ", what, more); yes or bad.append(what)
def table(disk): return {p["node"].rsplit("p", 1)[1]: (p["start"] // 2048, p["size"] // 2048, p["type"], p["uuid"]) for p in json.loads(sh("sfdisk", "--json", disk))["partitiontable"]["partitions"]}


def make(done=True):
    image.unlink(missing_ok=True); sh("truncate", "-s", 2602 * MB, image)
    sh("sfdisk", "-q", image, input="label: gpt\n" + "".join(f"{n} : start={a * 2048}, size={s * 2048}, type={t}\n" for n, a, s, t in PARTS)); disk = sh("losetup", "--show", "-f", image).strip(); sh("partx", "--add", disk)          # not every kernel reads the table by itself
    for d in pathlib.Path(f"/sys/block/{disk[5:]}").glob("loop*p*"):                                        # no udev in here
        node = f"/dev/{d.name}"; major, minor = (d / "dev").read_text().split(":")
        if not os.path.exists(node): os.mknod(node, 0o600 | 0o060000, os.makedev(int(major), int(minor)))
    sh("mkfs.vfat", "-F", "32", f"{disk}p1"); sh("mkntfs", "-Q", "-F", "-L", "Windows", f"{disk}p3"); sh("mkfs.ext4", "-q", f"{disk}p6"); sh("mkfs.btrfs", "-q", "-L", "fedora", f"{disk}p7"); sh("mkfs.vfat", "-F", "32", "-n", "STIPPLE", f"{disk}p5"); sh("mkntfs", "-Q", "-F", f"{disk}p4")
    sh("mmd", "-i", f"{disk}p5", "::/stipple", "::/images"); (empty := pathlib.Path("/tmp/empty")).write_text("x"); sh("mcopy", "-i", f"{disk}p5", empty, "::/images/install.img"); sh("mcopy", "-i", f"{disk}p5", empty, f"::/stipple/{'done' if done else 'answers.json'}")
    return disk


def print_of(node): return hashlib.sha256(pathlib.Path(node).read_bytes()).hexdigest()


INSIDE = """
import json, pathlib, subprocess, sys
sys.dont_write_bytecode = True; sys.path.insert(0, "/src/system_files/usr/lib/stipple")
from stipple import boots, leftover
real = boots._run; boots._run = lambda argv, *more: real([*argv, "--properties-by=blkid"] if argv[0] == "lsblk" else argv, *more)      # no udev in here that knows them
disk = sys.argv[1]; run = lambda *a: subprocess.run(a, check=True)
work = leftover._do; seen = []
def do(argv, text=""):                                                               # this kernel can't open FAT: mtools can
    if argv[:3] == ["mount", "-t", "vfat"]: seen.append(argv[-1]); return subprocess.run(["mcopy", "-s", "-i", argv[-2], "::/", argv[-1]], check=True, capture_output=True) and ""
    return "" if argv[0] == "umount" and argv[1] in seen else work(argv, text)
leftover._do = do
pathlib.Path("/sysroot").mkdir(exist_ok=True); run("mount", disk + "p7", "/sysroot"); run("mount", "--bind", "/sysroot", "/var")
for n in range(40): pathlib.Path(f"/var/file{n}").write_bytes(bytes([n]) * 5_000_000)
before = {p["name"]: p["size"] for p in [leftover.find()] if p}; said = ""
try: leftover.give_back()
except boots.Trouble as e: said = str(e)
files = all(pathlib.Path(f"/var/file{n}").read_bytes() == bytes([n]) * 5_000_000 for n in range(40))
size = int(subprocess.run(["btrfs", "filesystem", "usage", "-b", "/var"], capture_output=True, text=True).stdout.split("Device size:")[1].split()[0])
print(json.dumps({"before": before, "said": said, "files": files, "size": size, "backup": pathlib.Path("/var/lib/stipple/partitions-before.txt").exists(), "after": leftover.find()}))
"""


def give(disk): return json.loads(sh("unshare", "--mount", "--propagation", "private", sys.executable, "-I", "-c", INSIDE, disk).splitlines()[-1])


for done in (True, False):
    disk = make(done)
    try:
        old = table(disk); prints = {n: print_of(f"{disk}p{n}") for n in (1, 3, 4, 6)}; r = give(disk); new = table(disk)
        ok("found", list(r["before"].values()) == [700 * MB]); ok("the files in Stipple are whole", r["files"]); ok("Windows, its start and its rescue partition are untouched", all(old[str(n)] == new[str(n)] and prints[n] == print_of(f"{disk}p{n}") for n in prints))
        if done: ok("went well", r["said"] == "", r["said"]); ok("the installer is gone, Stipple has its room", "5" not in new and new["7"] == (801, 1700, *old["7"][2:]) and r["size"] == 1700 * MB, f"{new['7'][:2]} {r['size'] // MB} MB"); ok("old table kept, nothing left to find", r["backup"] and r["after"] is None)
        else: ok("not finished: not touched", r["said"] == "This is not Stipple's installer. Nothing was changed." and new == old and r["size"] == 1000 * MB, r["said"])
    finally:
        sh("partx", "--delete", disk); sh("losetup", "-d", disk)
        for n in (1, 3, 4, 5, 6, 7): pathlib.Path(f"{disk}p{n}").unlink(missing_ok=True)
image.unlink(); print(f"{len(bad)} bad" if bad else "ALL GOOD"); sys.exit(bool(bad))
