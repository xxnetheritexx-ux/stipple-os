"""The way to Fortnite on a made-up computer, and what efibootmgr and lsblk say about others."""
import json
import os
import pathlib
import stat
import subprocess

import pytest

from stipple import anticheat, boots

GOOD = "BOOT_IMAGE=/x root=UUID=1 rw lockdown=integrity iommu.passthrough=0 intel_iommu=on sysctl.kernel.kexec_load_disabled=1"
TOOL = """\x1b[1mEasy Anti-Cheat Linux v2 readiness check\x1b[0m
Requirements: https://www.easy.ac/support/articles#linux-setup

\x1b[32m\x1b[1m[PASS]\x1b[0m Secure Boot enabled
\x1b[32m\x1b[1m[PASS]\x1b[0m Only well-known Machine Owner Keys
\x1b[31m\x1b[1m[FAIL]\x1b[0m TPM 2.0
       No TPM found. Enable it in your BIOS (often called fTPM, PTT or Security Device)
\x1b[33m\x1b[1m[SKIP]\x1b[0m Signed kernel modules
       Bazzite's drivers are only trusted with Secure Boot on. See the guide above.
\x1b[31m\x1b[1m[FAIL]\x1b[0m Secure thing
       First line.
       Second line.

2 of 11 checks failed. Fix the items above, then reboot and run this again.
"""


class Fake:
    """A computer made of files, and commands that answer what we want."""
    def __init__(self, place: pathlib.Path):
        self.root, self.bin = place / "root", place / "bin"
        self.bin.mkdir(parents=True); self.put("sys/firmware/efi/x", ""); self.put("sys/class/dmi/id/board_vendor", "Micro-Star International Co., Ltd.\n"); self.put("sys/class/dmi/id/sys_vendor", "Micro-Star\n")
        self.put("etc/pki/akmods/certs/akmods-ublue.der", "x"); self.put("proc/cmdline", "root=UUID=1 rw\n")
        self.says("systemd-detect-virt", "none", 1); self.says("rpm-ostree", "root=UUID=1 rw"); self.secure(False); self.key("is not enrolled")

    def put(self, name, text): f = self.root / name; f.parent.mkdir(parents=True, exist_ok=True); f.write_text(text)
    def says(self, tool, text, code=0): f = self.bin / tool; (self.bin / f"{tool}.txt").write_text(text); f.write_text(f'#!/bin/sh\necho "$@" >> {self.bin}/{tool}.log\ncat {self.bin}/{tool}.txt\nexit {code}\n'); f.chmod(0o755)
    def log(self, tool): f = self.bin / f"{tool}.log"; return f.read_text() if f.exists() else ""
    def _mok(self): f = self.bin / "mokutil"; f.write_text(f'#!/bin/sh\ncase $1 in --sb-state) echo "{self.sb}";; --test-key) echo "$2 {self.mok}";; esac\n'); f.chmod(0o755)
    mok = sb = ""
    def secure(self, on): self.sb = "SecureBoot enabled" if on else "SecureBoot disabled"; self._mok()
    def key(self, text): self.mok = text; self._mok()
    def firmware(self): self.secure(True); self.put("sys/class/tpm/tpm0/tpm_version_major", "2\n"); self.put("sys/class/iommu/ivhd0/x", "")


@pytest.fixture
def pc(tmp_path, monkeypatch):
    fake = Fake(tmp_path / "pc")
    monkeypatch.setattr(anticheat, "ROOT", fake.root); monkeypatch.setattr(boots, "ROOT", fake.root)
    monkeypatch.setenv("PATH", f"{fake.bin}:{os.environ['PATH']}")
    return fake


def step(pc):
    from stipple import fortnite_app
    return fortnite_app.where(anticheat.look())


def test_the_whole_way(pc):
    from stipple import fortnite_app
    c = anticheat.look()
    assert (c.key, c.secure_boot, c.tpm, c.iommu, c.options, c.fits, c.board) == ("missing", False, 0, False, "missing", "", "MSI") and step(pc) == "key"
    pc.key("is already in the enrollment request"); assert anticheat.look().key == "pending" and step(pc) == "key"
    pc.key("is already enrolled"); assert step(pc) == "bios"
    pc.secure(True); assert step(pc) == "bios" and [s["on"] for s in anticheat.switches(anticheat.look())] == [True, False, False]
    pc.firmware(); assert step(pc) == "lock"                                                 # only now, with Secure Boot on
    pc.says("rpm-ostree", GOOD); assert anticheat.look().options == "pending" and step(pc) == "lock"
    pc.put("proc/cmdline", GOOD); assert anticheat.look().options == "set" and step(pc) == "check"
    fortnite_app.remember(passed=os.uname().release); assert step(pc) == "epic"


def test_never_locked_down_without_secure_boot(pc):
    pc.key("is already enrolled"); pc.put("sys/class/tpm/tpm0/tpm_version_major", "2"); pc.put("sys/class/iommu/a/x", "")
    assert step(pc) == "bios"                                                               # everything but Secure Boot
    pc.put("proc/cmdline", GOOD); c = anticheat.look()
    assert c.danger                                                                          # someone turned Secure Boot off afterwards
    pc.secure(True); assert not anticheat.look().danger


def test_not_this_computer(pc):
    assert anticheat.look().fits == ""
    pc.says("systemd-detect-virt", "kvm", 0); assert "virtual" in anticheat.look().fits
    pc.says("systemd-detect-virt", "none", 1); (pc.root / "sys/firmware/efi/x").unlink(); (pc.root / "sys/firmware/efi").rmdir(); assert "UEFI" in anticheat.look().fits


def test_results():
    found = anticheat.results(anticheat.re.sub(r"\x1b\[[0-9;]*m", "", TOOL))
    assert [(r.title, r.state) for r in found] == [("Secure Boot enabled", "pass"), ("Only well-known Machine Owner Keys", "pass"), ("TPM 2.0", "fail"), ("Signed kernel modules", "skip"), ("Secure thing", "fail")]
    assert found[2].hints[0].startswith("No TPM") and found[4].hints == ["First line.", "Second line."]


@pytest.mark.parametrize("said, code, result", [
    ("[PASS] TPM 2.0\nThis will run: rpm-ostree kargs --append-if-missing=lockdown=integrity\nSet EAC's kernel arguments? [y/N] \nDone. Reboot to apply, then run 'ujust check-anticheat' to check.\n", 0, True),
    ("EAC's kernel arguments are already set.\n", 0, False),
    ("EAC's kernel arguments are already set. Reboot to apply the pending kernel arguments.\n", 0, True),
    ("Can't set EAC's kernel arguments. Secure Boot is off, and with it off lockdown stops Bazzite's drivers, like NVIDIA's, from loading. Run 'x'\n", 1, "Secure Boot is still off"),
    ("Can't set EAC's kernel arguments. The IOMMU is turned off with amd_iommu=off, which is usually there\n", 1, "on purpose"),
    ("Error executing command as another user: Request dismissed\n", 126, "password"),
    ("rpm-ostree couldn't change the kernel arguments. Nothing was changed.\n", 1, "Nothing was changed"),
])
def test_setting_the_options(pc, said, code, result):
    pc.says("ujust", said, code)
    if isinstance(result, bool): assert anticheat.set_up() is result
    else:
        with pytest.raises(anticheat.Trouble, match=result): anticheat.set_up()
    assert pc.log("ujust") == "check-anticheat --set-kargs\n"


def test_texts_match_the_real_tool():
    """If Bazzite changes the names of its checks, we want to know."""
    tool = pathlib.Path("/usr/share/ublue-os/just/96-bazzite-anticheat.just")
    if not tool.exists(): pytest.skip("not on Bazzite")
    text = tool.read_text()
    for name in anticheat.NAMES: assert f'"{name}"' in text, name
    for option in anticheat.OPTIONS: assert option in text
    for said in ("Done. Reboot", "already set", "Can't set EAC's kernel arguments.", "Secure Boot is off", "IOMMU is turned off", "Unsigned kernel modules", "Reboot to apply", "None of EAC's"): assert said in text, said


# --- which systems are there --------------------------------------------------------------------------------------------------------------------------------

NEW = """BootCurrent: 0001
Timeout: 1 seconds
BootOrder: 0001,0000,0004,0003
Boot0000* Windows Boot Manager\tHD(1,GPT,6F3C1C5A-1B1E-4D3A-9B1E-0A8E5E3C1D11,0x800,0x32000)/\\EFI\\Microsoft\\Boot\\bootmgfw.efi57494e444f5753000100000088000000780000
      dp: 04 01 2a 00 01 00 00 00 / 04 04 46 00
    data: 57 49 4e 44 4f 57 53 00
Boot0001* Fedora\tHD(5,GPT,aa3c1c5a-1b1e-4d3a-9b1e-0a8e5e3c1d99,0x3a000000,0x12c000)/\\EFI\\fedora\\shimx64.efi
Boot0003* Hard Drive\tBBS(HD,,0x0)0000474f00004e4fbb
Boot0004  UEFI: USB, Partition 1\tPciRoot(0x0)/Pci(0x14,0x0)/USB(3,0)/HD(1,MBR,0x1,0x800,0x3b9f000)0000424f
"""
OLD = """BootNext: 0002
BootCurrent: 0002
BootOrder: 0002,0001
Boot0001* Windows Boot Manager\tHD(2,GPT,6f3c1c5a-1b1e-4d3a-9b1e-0a8e5e3c1d11,0xfa000,0x32000)/File(\\EFI\\MICROSOFT\\BOOT\\BOOTMGFW.EFI)WINDOWS.........x...B.C.D.
Boot0002* ubuntu\tHD(1,GPT,11111111-1b1e-4d3a-9b1e-0a8e5e3c1d11,0x800,0x100000)/File(\\EFI\\UBUNTU\\SHIMX64.EFI)
"""


def test_firmware_entries():
    f = boots.read(NEW)
    assert f.current == "0001" and f.order == ["0001", "0000", "0004", "0003"] and f.next == ""
    assert (f.windows.number, f.windows.name, f.windows.path) == ("0000", "Windows Boot Manager", "\\EFI\\Microsoft\\Boot\\bootmgfw.efi")
    assert f.windows.partition == "6f3c1c5a-1b1e-4d3a-9b1e-0a8e5e3c1d11" and f.stipple.number == "0001"
    assert [e.kind for e in f.entries] == ["windows", "stipple", "other", "other"] and not f.entries[3].active
    f = boots.read(OLD); assert f.windows.number == "0001" and f.next == "0002" and f.entries[1].kind == "linux" and f.stipple is None
    f = boots.read("EFI variables are not supported on this system.\n"); assert f.windows is None and f.stipple is None and f.entries == []


def test_disks(monkeypatch):
    G = 1 << 30
    def part(name, start, size, kind, gptname, **more): return {"name": name, "type": "part", "start": start // 512, "size": size, "fstype": kind, "parttypename": gptname, "mountpoints": [None], **more}
    raw = {"blockdevices": [
        {"name": "nvme0n1", "type": "disk", "size": 1000 * G, "model": "Samsung SSD 990", "rm": False, "children": [
            part("nvme0n1p1", 1 << 20, 100 << 20, "vfat", "EFI System"), part("nvme0n1p2", 101 << 20, 16 << 20, None, "Microsoft reserved"),
            part("nvme0n1p3", 117 << 20, 600 * G, "BitLocker", "Microsoft basic data"), part("nvme0n1p4", 700 * G, 1 * G, "ntfs", "Windows recovery environment"),
            part("nvme0n1p6", 702 * G, 150 * G, "btrfs", "Linux filesystem", mountpoints=["/var", "/sysroot"], fsused="21474836480")]},
        {"name": "sda", "type": "disk", "size": 32 * G, "rm": True, "children": [part("sda1", 1 << 20, 30 * G, "vfat", "x")]},
        {"name": "zram0", "type": "disk", "size": 8 * G, "rm": False}]}
    monkeypatch.setattr(boots, "_run", lambda argv, limit=20: (0, json.dumps(raw)))
    found = boots.disks(); assert [d["name"] for d in found] == ["nvme0n1"]
    parts = found[0]["parts"]
    assert [p.role for p in parts] == ["start", "start", "windows", "free", "start", "free", "stipple", "free"]
    assert parts[6].used == 20 * G and parts[2].kind == "bitlocker" and 98 * G < parts[3].size < 101 * G and 147 * G < parts[7].size < 149 * G


def test_settings(pc):
    assert boots.settings() == boots.DEFAULTS
    pc.put("etc/stipple/boot.json", '{"menu": false, "wait": "x", "default": "nonsense", "other": 1}')
    assert boots.settings() == {"menu": False, "wait": 5, "default": "stipple"}


def test_key_helper_is_careful(pc):
    """The helper that runs as root, with a fake mokutil: it asks for the key only when it is missing."""
    helper = pathlib.Path(__file__).resolve().parents[2] / "system_files/usr/libexec/stipple/secure-key"
    text = helper.read_text(); copy = pc.bin / "secure-key"
    copy.write_text(text.replace("export PATH=/usr/bin:/usr/sbin", f"export PATH={pc.bin}:/usr/bin:/usr/sbin").replace("key=/etc", f"key={pc.root}/etc")); copy.chmod(0o755)
    f = pc.bin / "mokutil"
    f.write_text(f'#!/bin/bash\necho "$@" >> {pc.bin}/mok.log\ncase $1 in --test-key) [[ -e {pc.bin}/asked ]] && echo "$2 is already in the enrollment request" || echo "$2 is not enrolled";; --import) read a; read b; [[ $a == universalblue && $b == $a ]] && touch {pc.bin}/asked;; esac\n'); f.chmod(0o755)
    run = subprocess.run([copy], capture_output=True, text=True); assert run.returncode == 0 and (pc.bin / "asked").exists(), run.stdout
    count = (pc.bin / "mok.log").read_text().count("--import"); subprocess.run([copy]); assert (pc.bin / "mok.log").read_text().count("--import") == count == 1
    (pc.bin / "asked").unlink(); f.write_text('#!/bin/sh\necho "x is not enrolled"\n'); run = subprocess.run([copy], capture_output=True, text=True); assert run.returncode == 1 and "did not take" in run.stdout
