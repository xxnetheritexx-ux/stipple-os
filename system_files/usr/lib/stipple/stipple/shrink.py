"""Makes Windows' drive smaller than Windows itself can.

Windows can't move some of its own files while it runs. The last of them is where it stops, and then only 97 of 337 free GB can be had. From outside nothing is
in use, and ntfsresize (what GParted works with, too) can move everything.

This file is used twice, so it needs nothing but Python and the usual tools:
    Stipple Setup   the Windows program puts it into the installer's settings as the very first step, when somebody wants more room than Windows could make.
    Dual Boot       in the installed Stipple, see leftover.py.

The rule: one drive, known by its own id and by that of its disk. First a look, then a complete dry run. When anything is not the way it should be, nothing is
changed at all, and the installer goes on with the room that Windows has made.
"""
import fcntl
import json
import os
import re
import struct
import subprocess
import sys
import termios
import time

GB = 10 ** 9
QUIET = ["sfdisk", "--quiet", "--no-reread", "--no-tell-kernel", "--wipe", "never", "--wipe-partitions", "never"]


class Trouble(Exception):
    """What went wrong, in words for the person in front of the PC. "changed": it happened after the dry run."""
    changed = False


def _after(e: Exception) -> Trouble: t = Trouble(str(e)); t.changed = True; return t


def _do(argv: list, text: str = "") -> str:
    print("$", *argv, flush=True)
    run = subprocess.run(argv, input=text, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace")
    if run.returncode: print(run.stdout, flush=True); raise Trouble((run.stdout.strip().splitlines() or [f"{argv[0]} did not work"])[-1])
    return run.stdout


BY = "blkid"


def _ids(d: dict) -> None:
    """lsblk doesn't get to know the ids everywhere. Then they come from the partition table itself."""
    parts = d.get("children") or []
    if not d.get("size") or d.get("type") not in ("disk", "loop") or d.get("ptuuid") and all(p.get("partuuid") for p in parts): return
    ask = lambda *argv: subprocess.run(argv, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, errors="replace").stdout.strip()
    try: table = json.loads(ask("sfdisk", "--json", f"/dev/{d['name']}") or "{}").get("partitiontable") or {}
    except ValueError: return
    d.update(ptuuid=table.get("id"), pttype=table.get("label")); known = {p.get("node"): p for p in table.get("partitions") or []}
    for p in parts:
        if own := known.get(f"/dev/{p['name']}"): p.update(partuuid=own.get("uuid"), partn=p.get("partn") or int(re.search(r"\d+$", p["name"])[0]), fstype=p.get("fstype") or ask("blkid", "-p", "-o", "value", "-s", "TYPE", f"/dev/{p['name']}"))


def find(disk: str, part: str) -> dict:
    """The drive, with everything that matters, read from the disk itself. "disk" and "part" are the ids from the partition table."""
    found = json.loads(_do(["lsblk", "--properties-by", BY, "--json", "--bytes", "--output", "NAME,TYPE,PTTYPE,PTUUID,PARTUUID,PARTN,START,SIZE,FSTYPE,RO,LOG-SEC,MOUNTPOINTS"]))["blockdevices"]
    for d in found: _ids(d)
    same = lambda a, b: bool(b) and (a or "").lower() == b.strip("{}").lower()
    disks = [d for d in found if d.get("type") in ("disk", "loop") and same(d.get("ptuuid"), disk)]
    if len(disks) != 1: print("disks:", [[d.get(k) for k in ("name", "type", "size", "pttype", "ptuuid")] for d in found], flush=True)
    if len(disks) != 1: raise Trouble("The disk with Windows was not found." if not disks else "Two disks have the same id.")
    d = disks[0]; parts = [p for p in d.get("children") or [] if same(p.get("partuuid"), part)]
    if len(parts) != 1: raise Trouble("Windows' drive was not found.")
    if d.get("pttype") != "gpt" or d.get("ro") in (True, "1"): raise Trouble("This disk can't be changed.")
    p = parts[0]; held = [m for x in [p, *(p.get("children") or [])] for m in x.get("mountpoints") or [] if m]
    # START always counts in 512 bytes, the partition table in the disk's own sectors
    return {"disk": f"/dev/{d['name']}", "device": f"/dev/{p['name']}", "number": str(p["partn"]), "start": p["start"] * 512, "size": p["size"], "sector": int(d.get("log-sec") or 512), "kind": p.get("fstype") or "", "mounted": held, "used": bool(p.get("children"))}


ERRORS = "Windows' drive has errors. Start Windows and let it check the drive."
# what ntfsresize says when it refuses, and what that means
WHY = (("scheduled for check", "Windows wants to check this drive first. Start it once, let it do that, and restart."), ("bad sector", "This drive has damaged places. It should be replaced soon."), ("chkdsk", ERRORS),
       ("occupied by data", "Windows' files need more room than that."), ("volume is full", "Windows' files need more room than that."), ("fragmentation type", "Some of Windows' files can't be moved."))
# the same for ntfs-3g.probe
ASLEEP = {13: ERRORS, 14: "Windows is only asleep. Start it once and choose Restart there, not Shut down.", 15: "Windows was not shut down properly. Start it once and choose Restart there.", 16: "Windows' drive is in use."}


def _let_go(device: str) -> None:
    """Has Windows really let go of the drive? When it is only asleep, it goes on later with what it remembers, and after a change that would destroy files. ntfsresize leaves this out on purpose, so somebody else has to look."""
    argv = ["ntfs-3g.probe", "--readwrite", device]; print("$", *argv, flush=True)
    run = subprocess.run(argv, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace")
    if run.returncode: print(run.returncode, run.stdout, flush=True); raise Trouble(ASLEEP.get(run.returncode) or (run.stdout.strip().splitlines() or ["Windows' drive can't be opened."])[-1])


def _ntfs(device: str, size: int, really: bool, say) -> None:
    """One run of ntfsresize: dry, or for real. Without "--force" it keeps its own checks, and a drive that Windows wants to look at first is refused."""
    argv = ["ntfsresize", *([] if really else ["--no-action"]), "--size", str(size), device]; print("$", *argv, flush=True)
    run = subprocess.Popen(argv, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT); run.stdin.write(b"y\n"); run.stdin.close()
    heard, line, step = [], b"", "Looking at Windows' files" if really else "Looking at everything first"
    while byte := run.stdout.read(1):
        if byte not in b"\r\n": line += byte; continue
        text = line.decode("utf-8", "replace").strip(); line = b""
        if m := re.match(r"([\d.]+) percent completed", text): say(step, min(1.0, float(m[1]) / 100)); continue
        if not text: continue
        heard.append(text); print("   ", text, flush=True)
        if text.startswith("Relocating"): step = "Moving Windows' files" if really else "Trying it, without changing anything"
        elif really and text.startswith(("Updating", "Syncing")): step = "Almost done"
        else: continue
        say(step, -1)
    if line.strip(): heard.append(line.decode("utf-8", "replace").strip()); print("   ", heard[-1], flush=True)
    code = run.wait()
    if code or not any(("Successfully resized" if really else "ended successfully") in l or "Nothing to do" in l for l in heard):
        said = "\n".join(heard).lower(); raise Trouble(next((why for sign, why in WHY if sign in said), "") or (heard or ["ntfsresize did not work"])[-1])


SHADOWS, SIGN, FIRST = 0x1e00, bytes.fromhex("6b87083876c1484eb7ae04046e6cc752"), slice(0x30, 0x38)


def _forget_shadows(device: str) -> bool:
    """Windows' restore points are the drive as it was, and most of that lies in what now counts as free room. Some of it has just been written on, and Windows doesn't know that.
    Going back to one of them could put damaged files in place of good ones. So the entry that leads to them is emptied, and for Windows there are none any more."""
    with open(device, "r+b", buffering=0) as f:
        f.seek(SHADOWS); block = bytearray(f.read(512))
        if block[:16] != SIGN or not any(block[FIRST]): return False
        block[FIRST] = bytes(8); f.seek(SHADOWS); f.write(block); os.fsync(f.fileno())
    print("the restore points are gone"); return True


def smaller(disk: str, part: str, size: int, say=lambda step, share: None) -> dict:
    """The drive gets exactly this many bytes, files and all. Hands back what "find" knows about it afterwards."""
    say("Looking at the disk", -1); p = find(disk, part)
    if p["kind"] != "ntfs": raise Trouble("BitLocker (“Device encryption”) locks this drive. Turn it off in Windows first." if "bitlocker" in p["kind"].lower() else "This is not a drive of Windows.")
    if p["size"] <= size: print("it is small enough already"); return p
    if p["mounted"] or p["used"]: raise Trouble("Windows' drive is in use.")
    if size < GB or size % p["sector"]: raise Trouble("This size is not possible.")
    _let_go(p["device"])
    before = _do(["sfdisk", "--dump", p["disk"]]); print(before)
    _ntfs(p["device"], size, False, say)
    try:
        _ntfs(p["device"], size, True, say); say("Almost done", -1); _forget_shadows(p["device"])
        _do([*QUIET, "-N", p["number"], p["disk"]], f", {size // p['sector']}\n"); _do(["partx", "--update", "--nr", p["number"], p["disk"]])
        now = find(disk, part)
        if (now["start"], now["size"], now["number"]) != (p["start"], size, p["number"]): raise Trouble("The disk looks different than it should.")
    except (Trouble, OSError) as e: raise _after(e) from e
    return now


# ---- only in the installer

class Screen:
    """A page of its own on the text screen while this works: the installer has not drawn anything yet, and a dark screen that stands still looks broken. If it can't be shown, nothing depends on it."""
    ACTIVATE, WAIT, STATE, NUMBER = 0x5606, 0x5607, 0x5603, 9

    def __init__(self):
        self.out, self.old, self.last, self.wide, self.high = None, 0, (None, None), 80, 25
        try:
            keys = os.open("/dev/tty0", os.O_RDWR | os.O_NOCTTY); self.keys = keys; self.old = struct.unpack("HHH", fcntl.ioctl(keys, self.STATE, bytes(6)))[0]
            self.out = open(f"/dev/tty{self.NUMBER}", "w", encoding="utf-8", errors="replace"); self.high, self.wide = struct.unpack("HHHH", fcntl.ioctl(self.out, termios.TIOCGWINSZ, bytes(8)))[:2]
            fcntl.ioctl(keys, self.ACTIVATE, self.NUMBER); fcntl.ioctl(keys, self.WAIT, self.NUMBER); self.page("Making room", "Windows' drive gets smaller now, and Stipple gets the room.", "This can take some minutes. Please don't switch the PC off.")
        except (OSError, struct.error) as e: print("no page on the screen:", e); self.out = None

    def _put(self, text: str) -> None:
        try:
            if self.out: self.out.write(text); self.out.flush()
        except OSError: self.out = None

    def page(self, *lines: str) -> None:
        self.top = max(2, self.high // 3 - 2); self._put(f"\033[0m\033[?25l\033[2J\033[{self.top};8H\033[1;37mSTIPPLE \033[1;31m.\033[0m")
        for n, line in enumerate(lines): self._put(f"\033[{self.top + 3 + n + (n > 0)};8H" + ("\033[1;37m" if n == 0 else "\033[0;37m") + line)

    def show(self, step: str, share: float) -> None:
        """How far it is, as a row of dots."""
        now = (step, int(share * 100)) if share >= 0 else (step, -1)
        if now == self.last: return
        self.last = now; many = max(20, min(60, self.wide - 24)); full = round(many * max(0, share))
        self._put(f"\033[{self.top + 9};8H\033[1;37m{'o' * full}\033[1;30m{'.' * (many - full)}\033[0;37m  {f'{now[1]:3d} %' if share >= 0 else '     '}\033[{self.top + 11};8H\033[K{step}")

    def close(self) -> None:
        try:
            if self.out: self._put("\033[0m\033[2J\033[?25h"); fcntl.ioctl(self.keys, self.ACTIVATE, self.old); self.out.close()
        except OSError: pass


def back(why: str) -> None:
    """There is too little room for Stipple without this. So the PC goes back to Windows, where Stipple Setup finds these words."""
    try:
        subprocess.run(["mount", "-o", "remount,rw", MEDIUM], check=True)
        with open(f"{MEDIUM}/stipple/room.txt", "w", encoding="utf-8") as f: f.write(why + "\n")
        subprocess.run(["mount", "-o", "remount,ro", MEDIUM])
    except (OSError, subprocess.CalledProcessError) as e: print("no note for Windows:", e)
    print("back to Windows", flush=True); os.sync(); subprocess.run(["systemctl", "reboot", "--force"]); time.sleep(60); subprocess.run(["reboot", "-f"]); time.sleep(600)


MEDIUM = os.environ.get("STIPPLE_MEDIUM", "/run/install/repo")


def main() -> int:
    """For "Stipple Setup": disk, drive and size are in the answers that it left. When it isn't possible, the installation goes on with what Windows has made, if that is enough."""
    with open(f"{MEDIUM}/stipple/answers.json", encoding="utf-8-sig") as f: a = json.load(f)
    if not a.get("size"): return 0
    screen, begin, enough = Screen(), time.time(), bool(a.get("enough"))
    try: smaller(str(a["disk"]), str(a["windows"]), int(a["size"]), screen.show); print(f"done after {time.time() - begin:.0f} s")
    except Exception as e:
        why = str(e) if isinstance(e, Trouble) else f"Something unexpected happened ({e!r})."; then = "Windows checks its drive at its next start." if getattr(e, "changed", False) else "Nothing was changed."; print("not possible:", why, then)
        screen.page("That was not possible", why, then, f"Stipple goes on in a moment, with {int(a.get('freed', 0)) // GB} GB." if enough else "The PC goes back to Windows in a moment. Open Stipple there.")
        time.sleep(float(os.environ.get("STIPPLE_WAIT", "30")))
        if not enough: back(f"{why} {then}")
    finally: screen.close()
    return 0


if __name__ == "__main__": sys.exit(main())
