#!/usr/bin/python3
"""Test bench only (as root, in the bench): the whole installation next to a pretend Windows, in a virtual PC with Secure Boot.

    install.py build FOLDER [off]    off: with Secure Boot turned off. FOLDER comes from "Test rehearse" (windows/test): what Stipple Setup does on a PC, but on a pretend one
    install.py starts COUNT [WORDS…] only the beginning of the installer, again and again: does it always get going?
    install.py run NAME LIMIT [WORDS…]            starts it, takes a picture now and then, waits for the end (watch NAME LIMIT: goes on watching). WORDS go into the start line, or out of it with a "-" in front
    install.py key NAME KEYS…, type NAME TEXT, shot NAME      for the running PC. While run or watch is active: wish key KEYS…, wish type TEXT, wish shot
    install.py judge                 looks at the disk afterwards
    install.py first                 the first starts of what was installed, the way a person does it: blue screen, password, desktop, menu, Windows. And a look inside
"""
import contextlib
import hashlib
import json
import os
import pathlib
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import time

sys.dont_write_bytecode = True
FAST = os.access("/dev/kvm", os.R_OK | os.W_OK); SLOW = 1 if FAST else 8        # without the processor's help, everything takes much longer
W = pathlib.Path("/var/bench/install"); OVMF = pathlib.Path("/usr/share/edk2/ovmf"); DISK = W / "disk.img"
MS, EFI = "de94bba4-06d1-4d40-a16a-bfd50179d6ac", "c12a7328-f81f-11d2-ba4b-00a0c93ec93b"


def sh(*argv, **kw): return subprocess.run([str(a) for a in argv], check=True, **kw)


def real(folder):
    """The files behind the pretend PC's partitions."""
    return json.loads((folder / "state.json").read_text())["disks"][0], json.loads((folder / "notes.json").read_text())


def print_of(start, size):
    """Checksum of a stretch of the disk. Empty places in the file are skipped, so this is quick."""
    total = hashlib.sha256()
    with open(DISK, "rb") as f:
        at, end = start, start + size
        while at < end:
            try: data = os.lseek(f.fileno(), at, os.SEEK_DATA)
            except OSError: break
            if data >= end: break
            hole = min(os.lseek(f.fileno(), data, os.SEEK_HOLE), end); f.seek(data)
            while data < hole:
                block = f.read(min(1 << 20, hole - data)); 
                if block.strip(b"\0"): total.update(f"{data - start}:".encode() + block)
                data += len(block)
            at = hole
    return total.hexdigest()


def build(folder, secure=True):
    folder = pathlib.Path(folder); disk, notes = real(folder); W.mkdir(parents=True, exist_ok=True)
    for old in W.iterdir(): old.unlink() if old.is_file() else None
    table = f"label: gpt\nlabel-id: {disk['Guid'].strip('{}')}\n"; parts = sorted(disk["Parts"], key=lambda p: p["PartitionNumber"])
    for p in parts: table += f"{p['PartitionNumber']} : start={p['Offset'] // 512}, size={p['Size'] // 512}, type={p['GptType'].strip('{}')}, uuid={p['Guid'].strip('{}')}\n"
    sh("truncate", "-s", disk["Size"], DISK); sh("sfdisk", "-q", DISK, input=table, text=True)
    prints = {}
    for p in parts:
        image = W / f"part{p['PartitionNumber']}.img"; sh("truncate", "-s", p["Size"], image); name = p["Label"] or ("Windows" if p["DriveLetter"] == "C" else "")
        if p["FileSystem"] == "NTFS":
            sh("mkntfs", "-F", "-Q", "-q", "-L", name or "Recovery", image); (W / "hello.txt").write_text("a file of the person's own\n" * 5000)
            if p["DriveLetter"] == "C":                                          # something large in front, so that the files come to lie behind it: at the end of the drive, where the installer has to take them away
                (W / "empty").write_text(""); sh("ntfscp", "-q", image, W / "empty", "large"); sh("ntfsfallocate", "-q", "-l", p["Size"] * 95 // 100, image, "large")
                with opened(image) as at: (at / "big.bin").write_bytes(os.urandom(300 << 20)); [shutil.copy(W / "hello.txt", at / f"file{n}.txt") for n in range(3000)]; (at / "large").unlink()
                theirs = ntfs(image)
            else: [sh("ntfscp", "-q", image, W / "hello.txt", f"file{n}.txt") for n in range(20)]
        elif p["FileSystem"] == "FAT32":
            sh("mkfs.vfat", "-F", "32", "-n", p["Label"] or "SYSTEM", image, stdout=subprocess.DEVNULL); source = folder / "esp" if p["GptType"].strip("{}").lower() == EFI else folder / f"drive-{notes['installer'].strip('{}')}"
            if source.name == "esp": sh("7z", "x", "-y", f"-o{W}/shell", OVMF / "UefiShell.iso", stdout=subprocess.DEVNULL); windows(source)
            for item in source.iterdir(): sh("mcopy", "-s", "-i", image, item, "::/")
        sh("dd", f"if={image}", f"of={DISK}", "bs=1M", f"seek={p['Offset'] // (1 << 20)}", "conv=notrunc,sparse", "status=none"); image.unlink()
        if name != "STIPPLE" and p["GptType"].strip("{}").lower() != EFI: prints[p["Guid"].strip("{}").lower()] = print_of(p["Offset"], p["Size"])
    (W / "before.json").write_text(json.dumps({"disk": disk, "notes": notes, "prints": prints, "secure": secure, "files": theirs}))
    (W / "grub-first.cfg").unlink(missing_ok=True); shutil.copy(OVMF / "OVMF_VARS.secboot.fd", W / "vars.fd"); listed = {n: v for n, v in ((v["name"], v) for v in json.loads((folder / "vars.json").read_text())["variables"])}
    # the entry of a network card in the pretend list is only there for the tests of the program
    sh("virt-fw-vars", "--loglevel", "error", "--inplace", W / "vars.fd", "--set-json", folder / "vars.json", *([] if secure else ["--set-false", "SecureBootEnable"]), stdout=subprocess.DEVNULL); print("list:", sorted(listed)); sh("sfdisk", "-l", DISK); print(subprocess.run(["du", "-sh", W], capture_output=True, text=True).stdout)


@contextlib.contextmanager
def opened(drive, *how):
    """A drive of Windows as a folder."""
    at = pathlib.Path(tempfile.mkdtemp(prefix="ntfs-", dir="/run"))
    try:
        sh("ntfs-3g", *how, drive, at)
        try: yield at
        finally: sh("umount", at)
    finally: at.rmdir()


def ntfs(image, offset=0, size=0):
    """Every file on a drive of Windows, with its checksum. And what ntfsresize thinks about the drive."""
    loop = subprocess.run(["losetup", "--show", "-f", "-r", "-o", str(offset), *(["--sizelimit", str(size)] if size else []), image], capture_output=True, text=True, check=True).stdout.strip()
    try:
        with opened(loop, "-o", "ro") as at: found = {str(f.relative_to(at)): hashlib.sha256(f.read_bytes()).hexdigest() for f in sorted(at.rglob("*")) if f.is_file()}
        info = subprocess.run(["ntfsresize", "--info", "--force", "--no-progress-bar", loop], capture_output=True, text=True); print("      ", *[l for l in info.stdout.splitlines() if re.match(r"Current (volume|device)|Space in use|You might|ERROR", l)], sep="  ")
    finally: sh("losetup", "-d", loop)
    return found if info.returncode == 0 else {"broken": info.stdout[-600:]}


def windows(esp):
    """The stand-in for Windows: a small program that says so. It is not signed, so with Secure Boot the PC only tries to start it."""
    img = next((W / "shell").rglob("*.img"), None); target = esp / "EFI/Microsoft/Boot/bootmgfw.efi"
    if img: target.unlink(); sh("mcopy", "-n", "-i", img, "::/EFI/BOOT/BOOTX64.EFI", target)
    else: shutil.copy(next(p for p in (W / "shell").rglob("*") if p.name.lower() == "bootx64.efi"), target)
    shutil.copy(target, esp / "EFI/BOOT/BOOTX64.EFI"); shutil.rmtree(W / "shell")


def words(more):
    """Adds words to the installer's start line, or takes them away ("-word"). The word "simple" is none for the installer: it takes the second line of the list, the one for a screen that stays black."""
    at = next(p for p in json.loads((W / "before.json").read_text())["disk"]["Parts"] if p["GptType"].strip("{}").lower() == EFI)["Offset"]; image = f"{DISK}@@{at}"
    first = W / "grub-first.cfg"                                                 # as the Windows program wrote it
    if not first.exists(): first.write_text(subprocess.run(["mtype", "-i", image, "::/EFI/StippleSetup/grub.cfg"], capture_output=True, text=True, check=True).stdout)
    text, add, away = first.read_text(), [w for w in more if w != "simple" and not w.startswith("-")], [w[1:] for w in more if w.startswith("-")]
    if "simple" in more: text, n = re.subn(r"^set default=0$", "set default=1", text, flags=re.M); assert n == 1, "the list looks different"
    text, n = re.subn(r"^\s*linux .*\binst\.ks=.*$", lambda m: " ".join([w for w in m[0].rstrip().split(" ") if w not in away] + add), text, flags=re.M); assert n == 2, "the start line looks different"
    (W / "grub.cfg").write_text(text); sh("mcopy", "-o", "-i", image, W / "grub.cfg", "::/EFI/StippleSetup/grub.cfg")


class PC:
    """The running virtual PC, seen from outside. It keeps running when this script ends."""
    def __init__(self, name, at=W): self.name, self.at, self.serial, self.shots = name, at, at / f"serial-{name}.txt", 0; self.attach()
    def attach(self):
        for _ in range(300):
            try: self.s = socket.socket(socket.AF_UNIX); self.s.connect(str(self.at / "q")); break
            except OSError: time.sleep(0.1)
        self.f = self.s.makefile("rw"); self.f.readline(); self.do("qmp_capabilities")
    def do(self, what, **args):
        try: self.f.write(json.dumps({"execute": what, "arguments": args}) + "\n"); self.f.flush()
        except OSError: return {"error": "gone"}
        while True:
            answer = json.loads(self.f.readline() or '{"error": "gone"}')
            if "return" in answer or "error" in answer: return answer
    def key(self, name): self.do("send-key", keys=[{"type": "qcode", "data": k} for k in name.split("-")])
    def type(self, text):
        """On the English keyboard. An Enter at the end is not included."""
        plain = {" ": "spc", "-": "minus", "=": "equal", "/": "slash", ".": "dot", ",": "comma", ";": "semicolon", "'": "apostrophe", "`": "grave_accent", "[": "bracket_left", "]": "bracket_right", "\\": "backslash", "\n": "ret"}
        above = dict(zip('!@#$%^&*()_+{}|:"<>?~', "1 2 3 4 5 6 7 8 9 0 minus equal bracket_left bracket_right backslash semicolon apostrophe comma dot slash grave_accent".split()))
        for c in text: self.key(plain.get(c) or ("shift-" + above[c] if c in above else "shift-" + c.lower() if c.isupper() else c)); time.sleep(0.03)
    def german(self, text):
        """The same on the German keyboard that the practice install has chosen."""
        keys = {**dict(zip("!\"$%&/()=", "1 2 4 5 6 7 8 9 0".split())), "?": "minus", ";": "comma", ":": "dot", "_": "slash", "*": "bracket_right", "'": "backslash", ">": "less"}; right = {"|": "less", "\\": "minus", "@": "q", "{": "7", "[": "8", "]": "9", "}": "0", "~": "bracket_right"}
        plain = {" ": "spc", "-": "slash", ".": "dot", ",": "comma", "+": "bracket_right", "#": "backslash", "<": "less", "y": "z", "z": "y", "\n": "ret"}
        for c in text: self.key(plain.get(c) or ("shift-" + keys[c] if c in keys else "alt_r-" + right[c] if c in right else "shift-" + plain.get(c.lower(), c.lower()) if c.isupper() else c)); time.sleep(0.03)
    def shot(self): self.do("screendump", filename=f"/shots/install-{self.name}-{self.shots:03d}.png", format="png"); self.shots += 1
    def blue(self):
        """How much of the screen is blue, from 0 to 1: only the question about the key looks like that."""
        at = W / "look.ppm"; self.do("screendump", filename=str(at)); kind, w, h, most, dots = at.read_bytes().split(maxsplit=4) if at.exists() else (b"", 0, 0, 0, b"")
        some = [dots[i:i + 3] for i in range(0, len(dots) - 2, 3 * 997)]; return sum(1 for d in some if d[2] > 90 and d[0] < 50 and d[1] < 50) / max(1, len(some))
    def menu(self):
        """Whether the start menu is on the screen: something is, and it is neither the firmware's logo (white in the middle) nor the small picture from before that."""
        from PIL import Image
        at = W / "look.ppm"; self.do("screendump", filename=str(at)); i = Image.open(at).convert("L"); w, h = i.size; lit = sum(i.histogram()[60:]) / (w * h); middle = i.crop((w // 2 - 30, h // 2 - 8, w // 2 + 30, h // 2 + 8))
        return w >= 1024 and lit > .003 and sum(middle.histogram()[200:]) < 300
    def alive(self): return subprocess.run(["pgrep", "-f", f"^qemu-system-x86_64.*file={DISK}"], stdout=subprocess.DEVNULL).returncode == 0


def start(name, more, at=W, disk=""):
    if more: words(more)
    for old in "q", "s": (at / old).unlink(missing_ok=True)
    return subprocess.Popen(["qemu-system-x86_64", "-machine", "q35,smm=on", "-global", "driver=cfi.pflash01,property=secure,value=on", "-accel", "kvm" if FAST else "tcg,thread=multi", "-cpu", "max", "-smp", "4", "-m", "5G", "-nodefaults", "-display", "none", "-device", "VGA,edid=on,xres=1280,yres=800", "-drive", f"if=pflash,format=raw,unit=0,readonly=on,file={OVMF}/OVMF_CODE.secboot.fd", "-drive", f"if=pflash,format=raw,unit=1,file={at}/vars.fd",
                      "-drive", f"file={DISK},format=raw,if=none,id=d,cache=unsafe,discard=unmap{disk}", "-device", "virtio-blk-pci,drive=d", "-serial", f"file:{at}/serial-{name}.txt", "-serial", f"unix:{at}/s,server=on,wait=off", "-qmp", f"unix:{at}/q,server=on,wait=off", "-device", "qemu-xhci", "-device", "usb-kbd", "-nic", "none", "-no-reboot"], stdout=open(at / "qemu.txt", "w"), stderr=subprocess.STDOUT, start_new_session=True)


def watch(name, limit):
    """Only one can talk to the PC at a time. While this runs, others leave their wish in the file "wish": key NAMES…, type TEXT or shot."""
    pc = PC(name); begin = time.time(); wish = W / "wish"; wish.unlink(missing_ok=True); due, seen, at = 0, b"", W / "look.ppm"
    while time.time() - begin < limit and pc.alive():
        if time.time() - begin < 150 * SLOW and pc.shots < 14:                   # a lot goes by quickly in the beginning: whatever is new
            pc.do("screendump", filename=str(at)); now = at.read_bytes() if at.exists() else b""
            if sum(a != b for a, b in zip(now[::997], seen[::997])) > 12 or len(now) != len(seen): seen = now; pc.shot()
            due = time.time() - begin + 30
        elif time.time() - begin >= due: pc.shot(); due += 30
        if wish.exists():
            for line in wish.read_text().splitlines(): do(pc, *line.split(" "))
            wish.unlink()
        time.sleep(1)
    print(f"{name}: {'still running' if pc.alive() else 'ended by itself'} after {time.time() - begin:.0f} s, {pc.shots} pictures")


def do(pc, what, *rest):
    if what == "key":
        for k in rest: pc.key(k); time.sleep(0.3)
    elif what == "type": pc.type(" ".join(rest) + "\n")
    elif what == "german": pc.german(" ".join(rest) + "\n")
    elif what == "shot": pc.do("screendump", filename=f"/shots/install-{pc.name}-now.png", format="png")


def starts(count, more):
    """A freeze that comes once in twenty times doesn't show in one installation. So: only the beginning, again and again, three PCs side by side, and nothing stays on their disks.
    It got going when the installer writes to the disk for the first time. When it doesn't, the kernel says who waits for what, and then the Enter key gets a try."""
    from concurrent.futures import ThreadPoolExecutor
    words([*more, "earlycon=uart8250,io,0x3f8,115200n8", "keep_bootcon", "sysrq_always_enabled"])      # the kernel talks to the serial port, but nobody else gets to know that there is one
    def one(n):
        name = f"still-{n:03d}"; at = pathlib.Path(tempfile.mkdtemp(prefix="start-", dir=W)); shutil.copy(W / "vars.fd", at / "vars.fd"); begin = time.time(); p = start(name, [], at, ",snapshot=on"); pc = PC(name, at); told = []
        def going(limit):
            end = time.time() + limit * SLOW
            while time.time() < end and p.poll() is None:
                if any(d["stats"]["wr_operations"] for d in pc.do("query-blockstats").get("return", []) if d.get("device") == "d"): return True
                time.sleep(1)
            return False
        good = going(240); took = time.time() - begin
        if not good:
            told.append("the PC went off" if p.poll() is not None else "it stands still"); pc.shot()
            for k in "9", "w", "l", "t": pc.key("alt-sysrq-" + k); time.sleep(6)
            tasks = re.split(r"(?m)^[^\n]{0,60}?(?=task:\S)", pc.serial.read_text(errors="replace").replace("\r", "")); told.append(f"{len(tasks) - 1} tasks")
            told += [x[:2500] for x in tasks[1:] if re.match(r"task:(systemd|plymouth|systemctl|anaconda)", x)][:12]
            pc.key("ret"); told.append(f"Enter {'helps' if going(120) else 'does not help'}"); pc.shot()
        if p.poll() is None: pc.do("quit"); p.wait(30)
        shutil.rmtree(at); return n, good, took, told
    with ThreadPoolExecutor(3 if FAST else 1) as pool: got = list(pool.map(one, range(count)))
    words([]); still = [g for g in got if not g[1]]; times = sorted(g[2] for g in got if g[1])
    for n, _, _, told in still: print(f"--- start {n}:", *told, sep="\n")
    print(f"{'BAD  ' if still else 'good '} {count - len(still)} of {count} starts got going" + (f", after {times[0]:.0f} to {times[-1]:.0f} s" if times else "")); sys.exit(1 if still else 0)


def files(offset, path="/"):
    """Names on a FAT partition of the disk."""
    return [l.removeprefix("::") for l in subprocess.run(["mdir", "-/", "-b", "-i", f"{DISK}@@{offset}", "::" + path], capture_output=True, text=True).stdout.splitlines()]


def variables():
    """The PC's own list: what starts first, and whether it was asked to trust a key."""
    import struct
    got = {v["name"]: bytes.fromhex(v["data"]) for v in json.loads(subprocess.run(["virt-fw-vars", "--loglevel", "error", "-i", W / "vars.fd", "--output-json", "/dev/stdout"], capture_output=True, text=True, check=True).stdout)["variables"]}
    def entry(n): data = got.get(f"Boot{n:04X}", b""); text = data[6:].decode("utf-16-le", "replace"); return text.split("\0")[0]
    return [f"{n:04X} {entry(n)}" for n, in struct.iter_unpack("<H", got.get("BootOrder", b""))], got


class Shell:
    """A root shell on the PC's second serial port. It only exists because "look_in" asks for it in the start line."""
    def __init__(self): self.s = socket.socket(socket.AF_UNIX); self.s.connect(str(W / "s")); self.s.settimeout(0.5); self.n = 0; self.heard = ""       # it is there: qemu makes it before the other one, which "PC" waits for
    def up(self):
        """Whether it has said hello. Nothing may be typed before that: the start menu listens here too, and an "e" opens its editor."""
        try: self.heard += self.s.recv(1 << 16).decode("utf-8", "replace")
        except TimeoutError: pass
        return re.search(r"sh-[\d.]+#", self.plain(self.heard)) is not None
    def ask(self, command, limit=60):
        """Its exit code and what it said. The code is None when no answer came in time."""
        self.n += 1; mark = f"said-{self.n}-"; got, end = "", time.time() + limit
        try:
            self.s.sendall(f"{command}; echo {mark}$?-\n".encode())
            while time.time() < end:
                try: block = self.s.recv(1 << 16)
                except TimeoutError: continue
                if not block: break                                              # the PC is off
                got += block.decode("utf-8", "replace")
                if m := re.search(mark + r"(\d+)-", got): return int(m[1]), self.plain(got[:m.start()])
        except OSError: pass
        return None, self.plain(got)
    @staticmethod
    def plain(text): return re.sub(r"\x1b\][^\x07\x1b]*(\x07|\x1b\\)|\x1b\[[0-9;?]*[a-zA-Z]|\x1b[=>]|\r", "", text).strip()


def look_in():
    """Adds a root shell to the start line of what was installed. Only the practice does this, from outside, with the disk in its hands."""
    old = {p["Guid"].strip("{}").lower() for p in json.loads((W / "before.json").read_text())["disk"]["Parts"]}
    new = [p for p in json.loads(subprocess.run(["sfdisk", "--json", DISK], capture_output=True, text=True, check=True).stdout)["partitiontable"]["partitions"] if p["uuid"].lower() not in old]
    boot = min((p for p in new if p["type"].lower() != EFI), key=lambda p: p["size"]); at = pathlib.Path("/run/look"); at.mkdir(exist_ok=True)
    sh("mount", "-t", "ext4", "-o", f"loop,offset={boot['start'] * 512},sizelimit={boot['size'] * 512}", DISK, at)
    try:
        for f in at.glob("loader/entries/*.conf"):
            text = f.read_text(); print(f"{f.name}: {next(l for l in text.splitlines() if l.startswith('options'))}")
            # "words" had a console for the installer, and the installer passes that on. Without it, the screen shows what everybody gets to see
            if "debug_shell" not in text: f.write_text(re.sub(r"^options .*", lambda m: re.sub(r" console=\S+", "", m[0]) + " systemd.debug_shell=ttyS1", text, flags=re.M))
    finally: sh("umount", at)


def first():
    bad = []
    def ok(what, yes, more=""):
        print("good " if yes else "BAD  ", what, more, flush=True)
        if not yes: bad.append(what)
    def until(what, limit, every=1.0):
        end = time.time() + limit * SLOW
        while time.time() < end:
            if what(): return True
            time.sleep(every)
        return False
    begin = time.time(); start("blue", []); pc = PC("blue"); ok("the blue screen asks about the key", until(lambda: pc.blue() > .5, 90), f"after {time.time() - begin:.0f} s"); time.sleep(1); pc.shot()
    for keys in ("down", "ret"), ("down", "ret"), ("down", "ret"): do(pc, "key", *keys); time.sleep(1.5 * min(SLOW, 3)); pc.shot()       # Enroll MOK, Continue, Yes
    do(pc, "type", "universalblue"); time.sleep(1.5 * min(SLOW, 3)); pc.shot(); do(pc, "key", "ret"); ok("then the PC restarts", until(lambda: not pc.alive(), 60))
    if pc.alive(): stop(); time.sleep(3)

    look_in()
    for turn in "one", "two", "three":
        begin = time.time(); start(turn, []); pc = PC(turn); shell = Shell(); seen, last = b"", 0
        def ready():
            """A picture of everything that comes by, and whether the shell is there."""
            nonlocal seen, last
            at = W / "look.ppm"; pc.do("screendump", filename=str(at)); now = hashlib.sha256(at.read_bytes()).digest()
            if now != seen and time.time() - last > 1.5 and pc.shots < 16: seen, last = now, time.time(); pc.shot()
            return shell.up() or not pc.alive()
        ok(f"start {turn}", until(ready, 180, .2) and pc.alive(), f"after {time.time() - begin:.0f} s"); shell.ask("exec bash --norc --noprofile --noediting", 2); shell.ask("stty -echo cols 300; PS1= PS2=; export LC_ALL=C.UTF-8 TERM=dumb SYSTEMD_PAGER=cat PAGER=cat", 5 * SLOW)
        if pc.alive(): ok("the look inside works", shell.ask("true", 15 * SLOW)[0] == 0)
        state, due = "", 0
        while pc.alive() and time.time() - begin < 600 * SLOW:
            state = (shell.ask("systemctl is-system-running", 20 * SLOW)[1].split() or [""])[-1]
            if state in ("running", "degraded"): break
            if time.time() >= due and pc.alive(): pc.shot(); due = time.time() + 8 * SLOW
            time.sleep(1)
        print("      ", state if pc.alive() else "the PC restarted by itself", f"after {time.time() - begin:.0f} s", flush=True)
        if pc.alive(): break
        time.sleep(3)                                                            # the base system sets options for this PC at the very first start, and then it restarts
    # the first one can't work on a system whose own files can't be changed: it fails on every Fedora of this kind, and nothing depends on it. The others miss their graphics card here
    failed = [l.split()[0] for l in shell.ask("systemctl --failed --plain --no-legend --no-pager", 30 * SLOW)[1].splitlines() if l.strip()]; ok("every service runs", not set(failed) - {"systemd-remount-fs.service", "nvidia-cdi-refresh.service", "nvidia-cdi-refresh.path"}, failed)
    for f in failed: print(shell.ask(f"journalctl -b -u {f} -o cat --no-pager | tail -6", 30 * SLOW)[1])
    said = shell.ask("mokutil --sb-state; mokutil --list-enrolled | grep Subject:; uname -r; cat /proc/cmdline", 30 * SLOW)[1]; print(said); secure = json.loads((W / "before.json").read_text())["secure"]; ok("Secure Boot is " + ("on" if secure else "off"), f"SecureBoot {'enabled' if secure else 'disabled'}" in said); ok("the PC trusts the key", "ublue kernel" in said); ok("the graphics card may do everything", "nomodeset" not in said)
    ok("the start has its own picture", not re.search(r"\b(rd\.plymouth|plymouth\.enable)=0", said))      # the installer does without one, and that must not be passed on
    said = shell.ask("modprobe nvidia; modinfo -F version nvidia", 60 * SLOW)[1]; ok("the NVIDIA driver may start (and finds no card here)", "No such device" in said, said.replace("\n", " / "))
    print(shell.ask("rpm-ostree status -b | head -8", 90 * SLOW)[1])
    said = shell.ask("ls /boot/grub2/stipple; grep -h '^set default\\|^set timeout=\\|^menuentry\\|efi' /boot/grub2/stipple/menu.cfg; efibootmgr", 60 * SLOW)[1]; print(said); ok("the menu for the next start has Windows in it", 'menuentry "$windows"' in said)
    active = until(lambda: shell.ask("systemctl is-active display-manager", 20 * SLOW)[1] == "active", 60, 2); time.sleep(8 * SLOW); pc.shot(); ok("it asks who is there", active)
    pc.key("shift"); time.sleep(1); pc.type("stipple\n"); ok("the desktop comes", until(lambda: shell.ask("pgrep -u alex -x plasmashell", 20 * SLOW)[0] == 0, 120, 2), f"after {time.time() - begin:.0f} s")
    for wait in 15, 20: time.sleep(wait * SLOW); pc.shot()
    print(shell.ask("ps -u alex -o etimes=,args= --sort=start_time | grep -i 'stipple\\|plasmashell\\|kwin' | cut -c1-140 | head -12", 30 * SLOW)[1])
    said = shell.ask("coredumpctl --no-pager --no-legend list 2>&1 | tail -8", 60 * SLOW)[1]; ok("nothing has crashed", "No coredumps" in said or not said, said)
    print("--- what it complains about"); print(shell.ask("journalctl -b -p 3 --no-pager -o cat | cut -c1-200 | sort | uniq -c | sort -rn | head -25", 60 * SLOW)[1])
    print("--- slowest"); print(shell.ask("systemd-analyze; systemd-analyze blame --no-pager | head -8; free -m | head -2; df -h /var /boot | tail -2", 60 * SLOW)[1])
    shell.ask("systemctl poweroff", 3); ok("it switches itself off", until(lambda: not pc.alive(), 120)); stop(); time.sleep(3)

    begin = time.time(); start("menu", []); pc = PC("menu"); ok("the start menu", until(pc.menu, 60, .3), f"after {time.time() - begin:.0f} s"); time.sleep(1.5 * min(SLOW, 3)); pc.shot()
    do(pc, "key", "down"); time.sleep(1.5 * min(SLOW, 3)); pc.shot(); do(pc, "key", "ret"); time.sleep(2); pc.shot()                      # Windows. It isn't started from here: BitLocker would notice that
    ok("choosing Windows restarts the PC", until(lambda: not pc.alive(), 60)); stop(); time.sleep(3); order, got = variables(); following = f"{int.from_bytes(got.get('BootNext', b''), 'little'):04X} " if "BootNext" in got else "none"
    name = next((o for o in order if o.startswith(following)), "nothing"); ok("and asks for Windows next, only once", "Windows" in name, name)
    print(f"{len(bad)} bad" if bad else "ALL GOOD"); return 1 if bad else 0


def stop(): subprocess.run(["pkill", "-f", f"^qemu-system-x86_64.*file={DISK}"])


def text():
    """Writes the pictures to the screen as text, smaller: for places where nothing else can be got out of a machine."""
    import base64, io
    from PIL import Image
    real = sorted(pathlib.Path("/shots").glob("install-real-*.png")); some = set(real[1:16] + real[16::5] + real[-2:])                     # one every 30 seconds: that is a lot
    for f in sorted(pathlib.Path("/shots").glob("install-*.png")):
        if f in real and f not in some: continue
        out = io.BytesIO(); Image.open(f).convert("RGB").save(out, "JPEG", quality=70); code = base64.b64encode(out.getvalue()).decode(); print("PICTURE", f.stem)
        for i in range(0, len(code), 4000): print("P:" + code[i:i + 4000])


def judge():
    before, bad = json.loads((W / "before.json").read_text()), []; notes = before["notes"]
    def ok(what, yes, more=""):
        print("good " if yes else "BAD  ", what, more)
        if not yes: bad.append(what)
    table = {p["uuid"].lower(): p for p in json.loads(subprocess.run(["sfdisk", "--json", DISK], capture_output=True, text=True, check=True).stdout)["partitiontable"]["partitions"]}
    old = {p["Guid"].strip("{}").lower(): p for p in before["disk"]["Parts"]}; new = [p for u, p in table.items() if u not in old]
    less = next((u for u, p in old.items() if u == notes["part"].strip("{}").lower() and p["Offset"] + p["Size"] > notes["from"]), None)      # Windows could not make all of the room: the installer had to do the rest
    for u, p in old.items(): n = table.get(u); size = notes["from"] - p["Offset"] if u == less else p["Size"]; ok(f"partition {p['PartitionNumber']} is " + ("smaller now, to the byte" if u == less else "where it was"), n and (n["start"] * 512, n["size"] * 512, n["type"].lower()) == (p["Offset"], size, p["GptType"].strip("{}").lower()), f"{n['size'] * 512 / 1e9:.1f} GB" if n else "")
    for u, want in before["prints"].items():
        if u == less: now = ntfs(DISK, old[u]["Offset"], table[u]["size"] * 512); ok(f"all {len(before['files'])} files of Windows are the same", now == before["files"], {k: v for k, v in now.items() if before["files"].get(k) != v})
        else: ok(f"not one byte of partition {old[u]['PartitionNumber']} is different", print_of(old[u]["Offset"], old[u]["Size"]) == want)
    if notes["part"]: ok("the installer had to make room" if less else "Windows had made all of the room", bool(less) == bool(before["disk"].get("Stuck")))
    for p in new: ok("new, and inside the room", notes["from"] <= p["start"] * 512 and (p["start"] + p["size"]) * 512 <= notes["end"], f"{p['node'][-9:]} {p['size'] * 512 / 1e9:.1f} GB {p['type']}")
    ok("there is something new", len(new) >= 2)
    esp = next(p for p in old.values() if p["GptType"].strip("{}").lower() == EFI)["Offset"]; names = files(esp, "/EFI"); print("      ", *names)
    ok("Linux starts from Windows' start partition", any(n.lower().endswith("fedora/shimx64.efi") for n in names)); ok("Windows' own start file is there", any(n.lower().endswith("boot/bootmgfw.efi") for n in names))
    medium = files(next(p for u, p in old.items() if u == notes["installer"].strip("{}").lower())["Offset"], "/stipple"); ok("the answers are deleted", any(n.endswith("/done") for n in medium) and not any("answers" in n for n in medium), medium)
    order, got = variables(); ok("Stipple starts first", order and "edora" in order[0] or "tipple" in order[0] and "nstall" not in order[0], order); ok("the key waits for the blue screen", "MokNew" in got and "MokAuth" in got, sorted(n for n in got if n.startswith("Mok")))
    root = max(new, key=lambda p: p["size"]) if new else None
    if root:
        at = pathlib.Path("/run/judge"); at.mkdir(exist_ok=True); loop = subprocess.run(["losetup", "--show", "-f", "-r", "-o", str(root["start"] * 512), "--sizelimit", str(root["size"] * 512), DISK], capture_output=True, text=True, check=True).stdout.strip()
        try:
            sh("mount", "-t", "btrfs", "-o", "ro,subvolid=5,rescue=nologreplay", loop, at); tops = sorted(p.name for p in at.iterdir()); print("       in the new partition:", *tops); etc = next(iter(at.glob("*/ostree/deploy/*/deploy/*.0/etc")), None) or next(iter(at.glob("ostree/deploy/*/deploy/*.0/etc")), None); ok("the system is there", etc, etc or "")
            if etc:
                line = next((l for l in (etc / "shadow").read_text().splitlines() if l.startswith("alex:")), "::"); hashed = line.split(":")[1]; salt = hashed.split("$")[2] if hashed.count("$") > 2 else "x"
                ok("alex can sign in", hashed == subprocess.run(["openssl", "passwd", "-6", "-salt", salt, "stipple"], capture_output=True, text=True).stdout.strip()); ok("alex may change things", any(l.startswith("wheel:") and "alex" in l for l in (etc / "group").read_text().splitlines()))
                knows = sorted(p.name for p in (etc.parent / "usr/lib/locale").iterdir()); want = "de_DE.UTF-8" if any(n.startswith(("de_DE", "locale-archive")) for n in knows) else "C.UTF-8"      # the installer falls back when the system does not know a language
                ok("language", want in (etc / "locale.conf").read_text(), (etc / "locale.conf").read_text().strip() + f" (this system knows {', '.join(knows)})")
                ok("keyboard", "de" in (etc / "vconsole.conf").read_text(), (etc / "vconsole.conf").read_text().replace("\n", " ")); ok("time zone", os.readlink(etc / "localtime").endswith("Europe/Berlin"), os.readlink(etc / "localtime"))
                wants = etc / "systemd/system/default.target"; ok("it starts with the desktop", not wants.is_symlink() or os.readlink(wants).endswith("graphical.target"), os.readlink(wants) if wants.is_symlink() else "")
                ok("nobody signs in as root", next(l for l in (etc / "shadow").read_text().splitlines() if l.startswith("root:")).split(":")[1][:1] in "!*"); print("       origin:", next(iter(etc.parent.parent.glob("*.origin"))).read_text().replace("\n", " "))
                for log in at.glob("**/log/stipple-*.log"): print(f"--- {log.name}\n{log.read_text()[-1500:]}")
        finally: subprocess.run(["umount", at]); sh("losetup", "-d", loop)
    print(f"{len(bad)} bad" if bad else "ALL GOOD"); return 1 if bad else 0


if __name__ == "__main__":
    what, *rest = sys.argv[1:]
    if what == "build": build(rest[0], rest[1:] != ["off"])
    elif what == "starts": starts(int(rest[0]), rest[1:])
    elif what == "run": start(rest[0], rest[2:]); watch(rest[0], int(rest[1]))
    elif what == "watch": watch(rest[0], int(rest[1]))
    elif what in ("key", "type", "shot"): do(PC(rest[0]), what, *rest[1:])
    elif what == "wish": (W / "wish").write_text(" ".join(rest) + "\n")
    elif what == "judge": sys.exit(judge())
    elif what == "first": sys.exit(first())
    elif what == "text": text()
    elif what == "stop": stop()
