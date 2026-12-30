#!/usr/bin/python3
"""Test bench only (as root): the tool that makes Windows' drive smaller (stipple/shrink.py), with real drives in files. It takes a few seconds.

What has to go well: every file stays as it is, only one number in the partition table changes. And what must not happen: that it touches a drive that Windows has not let go of."""
import contextlib
import hashlib
import io
import json
import os
import pathlib
import re
import subprocess
import sys
import tempfile

sys.dont_write_bytecode = True
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "system_files/usr/lib/stipple/stipple"))
import shrink

MB = 1 << 20; DISK, WIN = "DDDDDDDD-0000-0000-0000-000000000000", "AAAAAAAA-0000-0000-0000-000000000003"
bad = 0


def ok(what, yes, more=""):
    global bad
    print("good " if yes else "BAD  ", what, more, flush=True); bad += not yes


def sh(*argv, **kw): return subprocess.run([str(a) for a in argv], check=True, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, **kw).stdout


class Disk:
    """A disk with Windows' usual parts. The files lie at the far end of the drive."""
    def __init__(self, folder, size=6000):
        self.file, self.at = folder / "disk.img", folder / "at"; self.at.mkdir(); self.size = size - 900; sh("truncate", "-s", size * MB, self.file)
        sh("sfdisk", "-q", self.file, input=f"label: gpt\nlabel-id: {DISK}\nstart=2048, size=204800, type=C12A7328-F81F-11D2-BA4B-00A0C93EC93B\nsize={self.size * 2048}, type=EBD0A0A2-B9E5-4433-87C0-68B6B72699C7, uuid={WIN}, name=\"Basic data partition\"\n"
           f"start={(size - 700) * 2048}, size={600 * 2048}, type=DE94BBA4-06D1-4D40-A16A-BFD50179D6AC, attrs=\"RequiredPartition GUID:63\"\n")
        self.loop = sh("losetup", "-f", "--show", self.file).strip(); sh("partx", "--add", self.loop); self.part = self.loop + "p2"; sh("mkntfs", "-Q", "-q", "-F", "-L", "Windows", self.part)
        with self.open(): (self.at / "large").touch()
        sh("ntfsfallocate", "-q", "-l", self.size * MB * 93 // 100, self.part, "large")
        with self.open():
            (self.at / "Users").mkdir()
            for n in range(40): (self.at / f"Users/file {n}.bin").write_bytes(os.urandom(n * 7919 % 90000 * 40 + 100))
            for n in range(1500): (self.at / f"Users/small {n}.txt").write_text(f"small {n}\n" * (n % 200))
        self.table = self.parts()
    @contextlib.contextmanager
    def open(self, *how):
        sh("ntfs-3g", *how, self.part, self.at)
        try: yield
        finally: sh("umount", self.at)
    def look(self):
        with self.open("-o", "ro"): return {str(f.relative_to(self.at)): hashlib.sha256(f.read_bytes()).hexdigest() for f in sorted(self.at.rglob("*")) if f.is_file()}
    def parts(self): return json.loads(sh("sfdisk", "--json", self.loop))["partitiontable"]["partitions"]
    def close(self): sh("partx", "--delete", self.loop); sh("losetup", "-d", self.loop)


def attempt(*args):
    """What it said, and the trouble that it had."""
    said = io.StringIO(); steps = []; trouble = None
    with contextlib.redirect_stdout(said):
        try: shrink.smaller(*args, lambda step, share: steps.append((step, share)))
        except shrink.Trouble as e: trouble = e
    return said.getvalue(), steps, trouble


def main():
    with tempfile.TemporaryDirectory(dir="/var/tmp") as folder:
        d = Disk(pathlib.Path(folder)); new = 1500 * MB
        def refused(what, words, *args):
            before = d.parts(); said, _, e = attempt(*args); ok(f"refuses {what}", e is not None and not e.changed and words in str(e) and "--size " not in said.replace("--no-action --size", ""), str(e)); ok("      and leaves the disk alone", d.parts() == before)
        try:
            shrink.BY = "none"; other = shrink.find(DISK, WIN); shrink.BY = "blkid"; ok("finds the drive in two ways", other == shrink.find(DISK, WIN) and other["kind"] == "ntfs", other)
            refused("another disk", "not found", "11111111-0000-0000-0000-000000000000", WIN, new); refused("another drive", "not found", DISK, "11111111-0000-0000-0000-000000000000", new)
            refused("a size that is too small for the files", "more room", DISK, WIN, new); refused("no size at all", "not possible", DISK, WIN, 5 * MB); refused("half a sector", "not possible", DISK, WIN, new + 100)
            with d.open(): (d.at / "large").unlink()
            with d.open(): refused("a drive that is in use", "in use", DISK, WIN, new)
            with d.open(): (d.at / "hiberfil.sys").write_bytes(b"hibr" + bytes(4 * MB))
            refused("a Windows that is only asleep", "asleep", DISK, WIN, new)
            with d.open("-o", "remove_hiberfile"): (d.at / "hiberfil.sys").unlink(missing_ok=True)
            with d.open(): (d.at / "hiberfil.sys").write_bytes(b"wake" + bytes(4 * MB))          # as it is after Windows woke up and was restarted
            d.files = d.look()
            # an entry for restore points, as Windows writes it
            with open(d.part, "r+b", buffering=0) as f: f.seek(shrink.SHADOWS); old = f.read(512); f.seek(shrink.SHADOWS); f.write(shrink.SIGN + bytes.fromhex("0200000001000000001e000000000000") + bytes(16) + (3 * 10 ** 9).to_bytes(8, "little") + b"\x07" * 200 + old[256:])
            said, steps, e = attempt(DISK, WIN, new); moved = re.findall(r"Needed relocations : (\d+)", said); ok("makes the drive smaller", e is None, f"{e}: {said[-1500:]}" if e else ""); ok("although many files were in the way", moved and int(moved[0]) > 5000, moved[:1])
            shares = [s for s in steps if s[0] == "Moving Windows' files" and s[1] >= 0]; ok("and says how far it is", len(shares) > 5 and shares == sorted(shares) and shares[-1][1] == 1.0, [s for n, s in enumerate(steps) if n == 0 or steps[n - 1][0] != s[0]])
            now = d.parts(); ok("only the size of this one drive has changed", [{k: v for k, v in p.items() if k != "size" or n != 1} for n, p in enumerate(now)] == [{k: v for k, v in p.items() if k != "size" or n != 1} for n, p in enumerate(d.table)] and now[1]["size"] * 512 == new, now[1])
            ok("the system knows the new size", int(sh("blockdev", "--getsize64", d.part)) == new); ok(f"all {len(d.files)} files are the same", d.look() == d.files)
            with open(d.part, "rb") as f: f.seek(shrink.SHADOWS); block = f.read(512); ok("there are no restore points any more", block[:48] == shrink.SIGN + bytes.fromhex("0200000001000000001e000000000000") + bytes(16) and not any(block[48:56]) and block[56:248] == b"\x07" * 192)
            ok("it is in order", subprocess.run(["ntfsresize", "--info", "--force", "--no-progress-bar", d.part], stdout=subprocess.DEVNULL).returncode == 0)
            said, _, e = attempt(DISK, WIN, new); ok("a second time there is nothing to do", e is None and "already" in said); refused("a drive that Windows wants to check first", "check this drive", DISK, WIN, 1200 * MB)
        finally: d.close()
    print(f"{bad} bad" if bad else "ALL GOOD"); return 1 if bad else 0


if __name__ == "__main__": sys.exit(main())
