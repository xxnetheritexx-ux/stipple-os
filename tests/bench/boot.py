#!/usr/bin/python3
"""Test bench only (as root, in the bench): a virtual PC with Bazzite's own boot loader, a stand-in for Windows, and our start menu.

    boot.py build                      make the disk
    boot.py check NAME                 build, start and judge one of CHECKS (about a minute)
    boot.py run NAME [secure] -- STEPS   start it; steps: wait S, key NAME, shot NAME, serial TEXT S (wait for a text), vars (print the boot entries)
"""
import json
import os
import pathlib
import shutil
import socket
import subprocess
import sys
import time

sys.dont_write_bytecode = True
sys.path.insert(0, "/src/system_files/usr/lib/stipple")
W = pathlib.Path("/var/bench") / os.environ.get("BOOT", "boot"); OVMF = pathlib.Path("/usr/share/edk2/ovmf")
BOOT_UUID, ESP_UUID = "11111111-2222-4333-8444-555555555555", "ABCD-1234"
KVER = next(p.name for p in pathlib.Path("/usr/lib/modules").iterdir() if (p / "vmlinuz").exists())


def sh(*argv, **kw): return subprocess.run([str(a) for a in argv], check=True, **kw)


def build(kind="normal"):
    from stipple import bootmenu, boots
    shutil.rmtree(W, ignore_errors=True); W.mkdir(parents=True)
    # the small partition that the firmware reads
    esp = W / "esp"; esp.mkdir()
    for place in ("/usr/lib/efi/shim", "/usr/lib/efi/grub2"):
        for version in pathlib.Path(place).iterdir(): shutil.copytree(version / "EFI", esp / "EFI", dirs_exist_ok=True)
    (esp / "EFI/fedora/grub.cfg").write_text(pathlib.Path("/usr/lib/bootupd/grub2-static/grub-static-efi.cfg").read_text())
    (esp / "EFI/fedora/bootuuid.cfg").write_text(f'set BOOT_UUID="{BOOT_UUID}"\n')
    win = esp / "EFI/Microsoft/Boot"; win.mkdir(parents=True)
    sh("mcopy", "-n", "-i", W / "shell.img", "x", W, check=False) if False else None
    sh("7z", "x", "-y", f"-o{W}/iso", OVMF / "UefiShell.iso", stdout=subprocess.DEVNULL)
    img = next((W / "iso").rglob("*.img"), None)
    if img: sh("mcopy", "-n", "-i", img, "::/EFI/BOOT/BOOTX64.EFI", win / "bootmgfw.efi")
    else: shutil.copy(next(p for p in (W / "iso").rglob("*") if p.name.lower() == "bootx64.efi"), win / "bootmgfw.efi")
    (esp / "startup.nsh").write_text("echo -off\necho THIS IS WINDOWS\necho THIS IS WINDOWS > fs0:\\seen.txt\n")
    # /boot, as an ostree system has it
    root = W / "root"; boot = root / "boot"; (boot / "grub2").mkdir(parents=True); (boot / "loader.1/entries").mkdir(parents=True); (boot / "loader").symlink_to("loader.1")
    static = pathlib.Path("/usr/lib/bootupd/grub2-static")
    (boot / "grub2/grub.cfg").write_text("".join([(static / "grub-static-pre.cfg").read_text(), *[f.read_text() + "\n" for f in sorted((static / "configs.d").glob("*.cfg"))]]))
    (boot / "grub2/bootuuid.cfg").write_text(f'set BOOT_UUID="{BOOT_UUID}"\n'); sh("grub2-editenv", boot / "grub2/grubenv", "create")
    old, new = boot / "ostree/default-aaa", boot / "ostree/default-bbb"
    for d in (old, new): d.mkdir(parents=True); shutil.copy(f"/usr/lib/modules/{KVER}/vmlinuz", d / "vmlinuz"); shutil.copy("/var/bench/initramfs.img", d / "initramfs.img")
    for n, d, name in ((1, "aaa", "Stipple 45 (ostree:1)"), (2, "bbb", "Stipple 45 (ostree:0)")):
        (boot / f"loader/entries/ostree-{n}.conf").write_text(f"title {name}\nversion {n}\noptions console=ttyS0 stipple-test=default-{d} root=UUID=0 rd.shell=0\nlinux /ostree/default-{d}/vmlinuz\ninitrd /ostree/default-{d}/initramfs.img\n")
    shutil.copytree("/src/system_files/usr/lib/dracut/modules.d", root / "usr/lib/dracut/modules.d"); (root / "usr/share/stipple").mkdir(parents=True); shutil.copytree("/src/system_files/usr/share/stipple/grub", root / "usr/share/stipple/grub")
    (boot / "grub2/custom.cfg").write_text("# something of the person's own\nset mine=1\n")
    if os.environ.get("SCREEN"):
        card = root / "sys/class/drm/card1-DP-1"; card.mkdir(parents=True); (card / "status").write_text("connected\n"); (card / "modes").write_text(os.environ["SCREEN"] + "\n1920x1080\n")
    bootmenu.ROOT = root
    bootmenu.write({"menu": kind != "hidden", "wait": 4 if kind in ("countdown", "windows") else 9, "default": "windows" if kind == "windows" else "stipple"}, boots.Entry("0000", "Windows Boot Manager", "\\EFI\\Microsoft\\Boot\\bootmgfw.efi"), ESP_UUID)
    if kind == "stale": (boot / "loader").unlink(); (boot / "loader.1").rename(boot / "loader.0"); (boot / "loader").symlink_to("loader.0")       # as if an update had come in between
    if kind == "rollback": sh("grub2-editenv", boot / "grub2/grubenv", "set", "boot_counter=0", "boot_success=0")
    # put the disk together
    sh("mkfs.vfat", "-C", "-F", "32", "-i", ESP_UUID.replace("-", ""), W / "esp.img", 200 * 1024, stdout=subprocess.DEVNULL)
    for item in esp.iterdir(): sh("mcopy", "-s", "-i", W / "esp.img", item, "::/")
    sh("mkfs.ext4", "-q", "-U", BOOT_UUID, "-d", boot, W / "boot.img", "700M", stderr=subprocess.DEVNULL)
    disk = W / "disk.img"; sh("truncate", "-s", "1G", disk)
    sh("sfdisk", "-q", disk, input="label: gpt\nstart=2048, size=409600, type=U\nstart=413696, size=1433600, type=L\n", text=True)
    for img, start in (("esp.img", 2048), ("boot.img", 413696)): sh("dd", f"if={W / img}", f"of={disk}", "bs=512", f"seek={start}", "conv=notrunc,sparse", "status=none")
    for name, base in (("vars.fd", "OVMF_VARS.fd"), ("vars-secure.fd", "OVMF_VARS.secboot.fd")): shutil.copy(OVMF / base, W / name)
    print("disk ready:", subprocess.run(["du", "-sh", W], capture_output=True, text=True).stdout.split()[0])


class PC:
    def __init__(self, name, secure=False, disk=None, more=()):
        self.name, self.dir = name, W / f"run-{name}"
        shutil.rmtree(self.dir, ignore_errors=True); self.dir.mkdir(parents=True)
        code = OVMF / ("OVMF_CODE.secboot.fd" if secure else "OVMF_CODE.fd"); self.vars = self.dir / "vars.fd"
        shutil.copy(W / ("vars-secure.fd" if secure else "vars.fd"), self.vars)
        # the key that the kernel is signed with: the person confirms it once, on a blue screen
        if secure: sh("virt-fw-vars", "--loglevel", "error", "--inplace", self.vars, "--add-mok", "605dab50-e046-4300-abb6-3dd810dd8b23", "/etc/pki/akmods/certs/akmods-ublue.der", stdout=subprocess.DEVNULL)
        # a real PC with Windows has this entry already
        sh("virt-fw-vars", "--loglevel", "error", "--inplace", self.vars, "--append-boot-filepath", "\\EFI\\fedora\\shimx64.efi", "--append-boot-filepath", "\\EFI\\Microsoft\\Boot\\bootmgfw.efi", stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        sh("qemu-img", "create", "-q", "-f", "qcow2", "-b", disk or W / "disk.img", "-F", "raw", self.dir / "disk.qcow2")
        machine = "q35,smm=on" if secure else "q35"
        self.serial = self.dir / "serial.txt"
        self.p = subprocess.Popen(["qemu-system-x86_64", "-machine", machine, *(["-global", "driver=cfi.pflash01,property=secure,value=on"] if secure else []), "-accel", "tcg,thread=multi", "-cpu", "max", "-smp", "2", "-m", "3G", "-nodefaults", "-display", "none",
                                   "-device", "VGA,edid=on,xres={},yres={},vgamem_mb=64".format(*os.environ.get("SCREEN", "1920x1080").split("x")), "-drive", f"if=pflash,format=raw,unit=0,readonly=on,file={code}", "-drive", f"if=pflash,format=raw,unit=1,file={self.vars}",
                                   "-drive", f"file={self.dir / 'disk.qcow2'},if=none,id=d", "-device", "virtio-blk-pci,drive=d", "-serial", f"file:{self.serial}", "-qmp", f"unix:{self.dir}/q,server=on,wait=off", "-device", "qemu-xhci", "-device", "usb-kbd", *more],
                                  stdout=open(self.dir / "qemu.txt", "w"), stderr=subprocess.STDOUT)
        for _ in range(50):
            try: self.s = socket.socket(socket.AF_UNIX); self.s.connect(str(self.dir / "q")); break
            except OSError: time.sleep(0.1)
        self.f = self.s.makefile("rw"); self.f.readline(); self.do("qmp_capabilities")

    def do(self, what, **args):
        self.f.write(json.dumps({"execute": what, "arguments": args}) + "\n"); self.f.flush()
        while True:
            answer = json.loads(self.f.readline())
            if "return" in answer or "error" in answer: return answer
    def key(self, name): self.do("send-key", keys=[{"type": "qcode", "data": k} for k in name.split("-")])
    def shot(self, name): self.do("screendump", filename=f"/shots/{name}.png", format="png"); os.chmod(f"/shots/{name}.png", 0o666)
    def said(self): return self.serial.read_text(errors="replace") if self.serial.exists() else ""
    def until(self, text, limit):
        end = time.time() + limit
        while time.time() < end:
            if text in self.said(): return True
            if self.p.poll() is not None: return text in self.said()
            time.sleep(0.3)
        return False
    def stop(self):
        if self.p.poll() is not None: return
        try: self.do("quit")
        except Exception: pass
        self.p.wait(10)


def run(argv):
    name, secure = argv[0], "secure" in argv[1:argv.index("--")]
    pc, steps = PC(name, secure), argv[argv.index("--") + 1:]
    try:
        while steps:
            what = steps.pop(0)
            if what == "wait": time.sleep(float(steps.pop(0)))
            elif what == "key": pc.key(steps.pop(0))
            elif what == "shot": pc.shot(steps.pop(0))
            elif what == "serial": text, limit = steps.pop(0), float(steps.pop(0)); print(f"{name}: {'saw' if pc.until(text, limit) else 'DID NOT SEE'} “{text}”", flush=True)
            elif what == "entries": pc.stop(); print(subprocess.run(["virt-fw-vars", "-i", pc.vars, "--print"], capture_output=True, text=True).stdout)
            elif what == "tail": print(pc.said()[-int(steps.pop(0)):])
    finally: pc.stop()


NEW, OLD, WINDOWS = "stipple-test=default-bbb", "stipple-test=default-aaa", "THIS IS WINDOWS"
# what is on the disk, Secure Boot, keys to press once the menu is there, what has to show up, what must not
CHECKS = {
    "countdown": ("countdown", False, [], NEW, "stipple.start"),
    "windows": ("windows", False, [], WINDOWS, OLD),
    "stale": ("stale", False, ["ret"], NEW, "stipple.start"),
    "rollback": ("rollback", False, ["ret"], OLD, NEW),
    "hidden": ("hidden", False, None, NEW, "stipple.start"),
    "secure": ("normal", True, ["ret"], NEW, "stipple.start"),
    # the stand-in is not signed, so the firmware refuses it in the end. What counts is that it is the one the computer goes for.
    "secure-windows": ("normal", True, ["down", "ret"], 'Boot0001 "file bootmgfw.efi"', OLD),
}


def check(name):
    kind, secure, keys, wanted, unwanted = CHECKS[name]
    build(kind); pc = PC(name, secure)
    try:
        pc.until("starting Boot0000", 20); time.sleep(8 if secure else 6)
        pc.shot(f"check-{name}")
        for key in keys or []: pc.key(key); time.sleep(0.5)
        seen = pc.until(wanted, 45); bad = unwanted in pc.said()
        print(f"{'PASS' if seen and not bad else 'FAIL'}  {name}" + ("" if seen else f": did not see “{wanted}”") + (f": saw “{unwanted}”" if bad else ""), flush=True)
        if secure: print("     Secure Boot in the kernel's words:", next((line.split("] ", 1)[-1].strip() for line in pc.said().splitlines() if "secureboot" in line.lower() or "secure boot" in line.lower()), "nothing"))
    finally: pc.stop()


if __name__ == "__main__" and sys.argv[1] == "check": check(sys.argv[2])
elif __name__ == "__main__": build(*sys.argv[2:3]) if sys.argv[1] == "build" else run(sys.argv[2:])
