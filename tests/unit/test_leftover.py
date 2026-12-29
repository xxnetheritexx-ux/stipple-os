"""What the installation leaves behind: found only where it is ours, and taken away."""
import json

import pytest

from stipple import boots, leftover

GB = 10 ** 9; MB = 1 << 20


def disk(label="STIPPLE", gap=0, own=("/sysroot", "/var"), table="gpt", fs="vfat"):
    start = 120000 * MB // 512; size = 200000 * MB
    parts = [{"name": "nvme0n1p1", "type": "part", "partn": 1, "start": 2048, "size": 100 * MB, "fstype": "vfat", "label": None, "mountpoints": ["/boot/efi"]},
             {"name": "nvme0n1p3", "type": "part", "partn": 3, "start": 239616, "size": 100000 * MB, "fstype": "ntfs", "label": None, "mountpoints": [None]},
             {"name": "nvme0n1p7", "type": "part", "partn": 7, "start": start, "size": size, "fstype": "btrfs", "label": "fedora", "mountpoints": list(own)},
             {"name": "nvme0n1p5", "type": "part", "partn": 5, "start": start + (size + gap) // 512, "size": 8000 * MB, "fstype": fs, "label": label, "mountpoints": ["/run/media/alex/STIPPLE"]}]
    return {"name": "nvme0n1", "type": "disk", "pttype": table, "children": parts}


def look(monkeypatch, *found): monkeypatch.setattr(boots, "_run", lambda argv, limit=20: (0, json.dumps({"blockdevices": list(found)}))); return leftover.find()


def test_found_right_behind_ours(monkeypatch):
    assert look(monkeypatch, disk()) == {"disk": "nvme0n1", "own": "nvme0n1p7", "own_number": 7, "name": "nvme0n1p5", "number": 5, "size": 8000 * MB, "mounted": ["/run/media/alex/STIPPLE"]}


@pytest.mark.parametrize("change", [{"label": "PHOTOS"}, {"label": None}, {"gap": 900 * MB}, {"own": (None,)}, {"own": ("/run/media/alex/old",)}, {"table": "dos"}, {"fs": "ntfs"}])
def test_nothing_else_counts(monkeypatch, change): assert look(monkeypatch, disk(**change)) is None


def test_a_stick_is_not_a_leftover(monkeypatch):
    stick = {"name": "sda", "type": "disk", "pttype": "gpt", "children": [{"name": "sda1", "type": "part", "partn": 1, "start": 2048, "size": 9 * GB, "fstype": "vfat", "label": "STIPPLE", "mountpoints": [None]}]}
    assert look(monkeypatch, stick) is None and look(monkeypatch) is None


EFIBOOT = """BootCurrent: 0003
BootOrder: 0003,0000,0002
Boot0000* Windows Boot Manager	HD(1,GPT,aaaaaaaa-0000-0000-0000-000000000001,0x800,0x32000)/\\EFI\\MICROSOFT\\BOOT\\BOOTMGFW.EFI
Boot0002* Install Stipple OS	HD(1,GPT,aaaaaaaa-0000-0000-0000-000000000001,0x800,0x32000)/\\EFI\\StippleSetup\\shimx64.efi
Boot0003* Fedora	HD(1,GPT,aaaaaaaa-0000-0000-0000-000000000001,0x800,0x32000)/\\EFI\\fedora\\shimx64.efi
"""


def test_tidy(tmp_path, monkeypatch):
    calls = []; efi = tmp_path / "boot/efi/EFI"
    for name in ("StippleSetup/shimx64.efi", "StippleSetup/grub.cfg", "fedora/shimx64.efi", "Microsoft/Boot/bootmgfw.efi"): (efi / name).parent.mkdir(parents=True, exist_ok=True); (efi / name).write_text(name)
    monkeypatch.setattr(leftover, "ROOT", tmp_path); monkeypatch.setattr(boots, "_run", lambda argv, limit=20: (calls.append(argv), (0, EFIBOOT))[1])
    leftover.tidy(); assert calls == [["efibootmgr", "-v"], ["efibootmgr", "-q", "-b", "0002", "-B"]]
    assert sorted(str(p.relative_to(efi)) for p in efi.rglob("*") if p.is_file()) == ["Microsoft/Boot/bootmgfw.efi", "fedora/shimx64.efi", "fedora/stipple"]
    leftover.tidy(); assert (efi / "fedora/stipple").read_text() == "Stipple OS\n"
