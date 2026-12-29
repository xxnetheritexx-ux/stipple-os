#!/usr/bin/python3
"""Test bench only (as root, in the bench): the whole installation next to a pretend Windows, in a virtual PC with Secure Boot.

    install.py build FOLDER          FOLDER comes from "Test rehearse" (windows/test): what Stipple Setup does on a PC, but on a pretend one
    install.py run NAME LIMIT [KERNEL WORDS…]     starts it, takes a picture now and then, waits for the end (watch NAME LIMIT: goes on watching)
    install.py key NAME KEYS…, type NAME TEXT, shot NAME      for the running PC. While run or watch is active: wish key KEYS…, wish type TEXT, wish shot
    install.py judge                 looks at the disk afterwards
"""
import hashlib
import json
import os
import pathlib
import re
import shutil
import socket
import subprocess
import sys
import time

sys.dont_write_bytecode = True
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


def build(folder):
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
            for n in range(20): sh("ntfscp", "-q", image, W / "hello.txt", f"file{n}.txt")
        elif p["FileSystem"] == "FAT32":
            sh("mkfs.vfat", "-F", "32", "-n", p["Label"] or "SYSTEM", image, stdout=subprocess.DEVNULL); source = folder / "esp" if p["GptType"].strip("{}").lower() == EFI else folder / f"drive-{notes['installer'].strip('{}')}"
            if source.name == "esp": sh("7z", "x", "-y", f"-o{W}/shell", OVMF / "UefiShell.iso", stdout=subprocess.DEVNULL); windows(source)
            for item in source.iterdir(): sh("mcopy", "-s", "-i", image, item, "::/")
        sh("dd", f"if={image}", f"of={DISK}", "bs=1M", f"seek={p['Offset'] // (1 << 20)}", "conv=notrunc,sparse", "status=none"); image.unlink()
        if name != "STIPPLE" and p["GptType"].strip("{}").lower() != EFI: prints[p["Guid"].strip("{}").lower()] = print_of(p["Offset"], p["Size"])
    (W / "before.json").write_text(json.dumps({"disk": disk, "notes": notes, "prints": prints}))
    (W / "grub-first.cfg").unlink(missing_ok=True); shutil.copy(OVMF / "OVMF_VARS.secboot.fd", W / "vars.fd"); listed = {n: v for n, v in ((v["name"], v) for v in json.loads((folder / "vars.json").read_text())["variables"])}
    # the entry of a network card in the pretend list is only there for the tests of the program
    sh("virt-fw-vars", "--loglevel", "error", "--inplace", W / "vars.fd", "--set-json", folder / "vars.json", stdout=subprocess.DEVNULL); print("list:", sorted(listed)); sh("sfdisk", "-l", DISK); print(subprocess.run(["du", "-sh", W], capture_output=True, text=True).stdout)


def windows(esp):
    """The stand-in for Windows: a small program that says so. It is not signed, so with Secure Boot the PC only tries to start it."""
    img = next((W / "shell").rglob("*.img"), None); target = esp / "EFI/Microsoft/Boot/bootmgfw.efi"
    if img: target.unlink(); sh("mcopy", "-n", "-i", img, "::/EFI/BOOT/BOOTX64.EFI", target)
    else: shutil.copy(next(p for p in (W / "shell").rglob("*") if p.name.lower() == "bootx64.efi"), target)
    shutil.copy(target, esp / "EFI/BOOT/BOOTX64.EFI"); shutil.rmtree(W / "shell")


def words(more):
    """Adds words to the installer's start line, only for this run."""
    at = next(p for p in json.loads((W / "before.json").read_text())["disk"]["Parts"] if p["GptType"].strip("{}").lower() == EFI)["Offset"]; image = f"{DISK}@@{at}"
    first = W / "grub-first.cfg"                                                 # as the Windows program wrote it
    if not first.exists(): first.write_text(subprocess.run(["mtype", "-i", image, "::/EFI/StippleSetup/grub.cfg"], capture_output=True, text=True, check=True).stdout)
    text, n = re.subn(r"^(\s*linux .*?inst\.ks=\S+)", lambda m: m[1] + " " + " ".join(more), first.read_text(), flags=re.M); assert n == 2, "the start line looks different"
    (W / "grub.cfg").write_text(text); sh("mcopy", "-o", "-i", image, W / "grub.cfg", "::/EFI/StippleSetup/grub.cfg")


class PC:
    """The running virtual PC, seen from outside. It keeps running when this script ends."""
    def __init__(self, name): self.name, self.serial, self.shots = name, W / f"serial-{name}.txt", 0; self.attach()
    def attach(self):
        for _ in range(300):
            try: self.s = socket.socket(socket.AF_UNIX); self.s.connect(str(W / "q")); break
            except OSError: time.sleep(0.1)
        self.f = self.s.makefile("rw"); self.f.readline(); self.do("qmp_capabilities")
    def do(self, what, **args):
        self.f.write(json.dumps({"execute": what, "arguments": args}) + "\n"); self.f.flush()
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
    def alive(self): return subprocess.run(["pgrep", "-f", f"^qemu-system-x86_64.*file={DISK}"], stdout=subprocess.DEVNULL).returncode == 0


def start(name, more):
    if more: words(more)
    (W / "q").unlink(missing_ok=True)
    subprocess.Popen(["qemu-system-x86_64", "-machine", "q35,smm=on", "-global", "driver=cfi.pflash01,property=secure,value=on", "-accel", "tcg,thread=multi", "-cpu", "max", "-smp", "4", "-m", "5G", "-nodefaults", "-display", "none", "-device", "VGA,edid=on,xres=1280,yres=800", "-drive", f"if=pflash,format=raw,unit=0,readonly=on,file={OVMF}/OVMF_CODE.secboot.fd", "-drive", f"if=pflash,format=raw,unit=1,file={W}/vars.fd",
                      "-drive", f"file={DISK},format=raw,if=none,id=d,cache=unsafe,discard=unmap", "-device", "virtio-blk-pci,drive=d", "-serial", f"file:{W}/serial-{name}.txt", "-qmp", f"unix:{W}/q,server=on,wait=off", "-device", "qemu-xhci", "-device", "usb-kbd", "-nic", "none", "-no-reboot"], stdout=open(W / "qemu.txt", "w"), stderr=subprocess.STDOUT, start_new_session=True)


def watch(name, limit):
    """Only one can talk to the PC at a time. While this runs, others leave their wish in the file "wish": key NAMES…, type TEXT or shot."""
    pc = PC(name); begin = time.time(); wish = W / "wish"; wish.unlink(missing_ok=True); due = 0
    while time.time() - begin < limit and pc.alive():
        if time.time() - begin >= due: pc.shot(); due += 30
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


def files(offset, path="/"):
    """Names on a FAT partition of the disk."""
    return [l.removeprefix("::") for l in subprocess.run(["mdir", "-/", "-b", "-i", f"{DISK}@@{offset}", "::" + path], capture_output=True, text=True).stdout.splitlines()]


def variables():
    """The PC's own list: what starts first, and whether it was asked to trust a key."""
    import struct
    got = {v["name"]: bytes.fromhex(v["data"]) for v in json.loads(subprocess.run(["virt-fw-vars", "--loglevel", "error", "-i", W / "vars.fd", "--output-json", "/dev/stdout"], capture_output=True, text=True, check=True).stdout)["variables"]}
    def entry(n): data = got.get(f"Boot{n:04X}", b""); text = data[6:].decode("utf-16-le", "replace"); return text.split("\0")[0]
    return [f"{n:04X} {entry(n)}" for n, in struct.iter_unpack("<H", got.get("BootOrder", b""))], got


def judge():
    before, bad = json.loads((W / "before.json").read_text()), []; notes = before["notes"]
    def ok(what, yes, more=""):
        print("good " if yes else "BAD  ", what, more)
        if not yes: bad.append(what)
    table = {p["uuid"].lower(): p for p in json.loads(subprocess.run(["sfdisk", "--json", DISK], capture_output=True, text=True, check=True).stdout)["partitiontable"]["partitions"]}
    old = {p["Guid"].strip("{}").lower(): p for p in before["disk"]["Parts"]}; new = [p for u, p in table.items() if u not in old]
    for u, p in old.items(): n = table.get(u); ok(f"partition {p['PartitionNumber']} is where it was", n and (n["start"] * 512, n["size"] * 512, n["type"].lower()) == (p["Offset"], p["Size"], p["GptType"].strip("{}").lower()))
    for u, want in before["prints"].items(): ok(f"not one byte of partition {old[u]['PartitionNumber']} is different", print_of(old[u]["Offset"], old[u]["Size"]) == want)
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
                ok("nobody signs in as root", next(l for l in (etc / "shadow").read_text().splitlines() if l.startswith("root:")).split(":")[1][:1] in "!*"); print("       origin:", next(iter(etc.parent.parent.glob("*.origin"))).read_text().replace("\n", " "))
                for log in at.glob("**/log/stipple-*.log"): print(f"--- {log.name}\n{log.read_text()[-1500:]}")
        finally: subprocess.run(["umount", at]); sh("losetup", "-d", loop)
    print(f"{len(bad)} bad" if bad else "ALL GOOD"); return 1 if bad else 0


if __name__ == "__main__":
    what, *rest = sys.argv[1:]
    if what == "build": build(rest[0])
    elif what == "run": start(rest[0], rest[2:]); watch(rest[0], int(rest[1]))
    elif what == "watch": watch(rest[0], int(rest[1]))
    elif what in ("key", "type", "shot"): do(PC(rest[0]), what, *rest[1:])
    elif what == "wish": (W / "wish").write_text(" ".join(rest) + "\n")
    elif what == "judge": sys.exit(judge())
    elif what == "stop": subprocess.run(["pkill", "-f", f"^qemu-system-x86_64.*file={DISK}"])
