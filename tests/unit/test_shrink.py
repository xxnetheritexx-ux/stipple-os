"""The step that makes the rest of the room in the installer: what it does with the answers, and that it stops where it has to. With real drives: tests/bench/shrinking.py."""
import json
import os
import stat

import pytest

from stipple import shrink

DISK, WIN = "dddddddd-0000-0000-0000-000000000000", "aaaaaaaa-0000-0000-0000-000000000003"
LOOK = {"blockdevices": [{"name": "sda", "type": "disk", "pttype": "gpt", "ptuuid": "other", "ro": False, "log-sec": 512, "size": 5}, {"name": "nvme0n1", "type": "disk", "pttype": "gpt", "ptuuid": DISK, "ro": False, "log-sec": 512, "size": 10 ** 12, "mountpoints": [None], "children": [
    {"name": "nvme0n1p1", "type": "part", "partuuid": "e", "partn": 1, "start": 2048, "size": 10 ** 8, "fstype": "vfat", "mountpoints": ["/boot/efi"]}, {"name": "nvme0n1p3", "type": "part", "partuuid": WIN, "partn": 3, "start": 239616, "size": 999 * 10 ** 9, "fstype": "ntfs", "mountpoints": [None]}]}]}
SIZE = 500 * 10 ** 9 // 512 * 512


@pytest.fixture
def pc(tmp_path, monkeypatch):
    """Pretend tools in front of the real ones. They write down how they were called."""
    tools, medium = tmp_path / "bin", tmp_path / "medium"; tools.mkdir(); (medium / "stipple").mkdir(parents=True); monkeypatch.setenv("PATH", f"{tools}:{os.environ['PATH']}")

    class Pc:
        look, log = LOOK, tmp_path / "log"
        def tool(self, name, text="", code=0, more=""):
            t = tools / name; t.write_text(f"#!/bin/bash\necho \"{name} $*\" >> '{self.log}'\n{more}\ncat <<'END'\n{text}\nEND\nexit {code}\n"); t.chmod(t.stat().st_mode | stat.S_IXUSR)
        def disk(self, change=lambda look: None): look = json.loads(json.dumps(LOOK)); change(look); (tmp_path / "look.json").write_text(json.dumps(look)); self.tool("lsblk", more=f"cat '{tmp_path}/look.json'; exit 0")
        def answers(self, **more): (medium / "stipple/answers.json").write_text(json.dumps({"disk": DISK, "windows": WIN, "size": SIZE, "freed": 97 * 10 ** 9, "enough": True, **more}))
        def ran(self): return self.log.read_text().splitlines() if self.log.exists() else []
        def changed(self): return [l for l in self.ran() if l.startswith("ntfsresize") and "--no-action" not in l or l.startswith("sfdisk") and "--dump" not in l or l.startswith("partx")]
    p = Pc(); p.disk(); p.answers(); p.tool("ntfs-3g.probe"); p.tool("sfdisk"); p.tool("partx", more=f"sed -i 's/{999 * 10 ** 9}/{SIZE}/' '{tmp_path}/look.json'")
    p.tool("ntfsresize", more='printf "Checking filesystem consistency ...\\n  50.00 percent completed\\r100.00 percent completed\\nRelocating needed data ...\\n"; case "$*" in *--no-action*) echo "The read-only test run ended successfully." ;; *) echo "Successfully resized NTFS on device." ;; esac')
    monkeypatch.setattr(shrink, "MEDIUM", str(medium)); monkeypatch.setenv("STIPPLE_WAIT", "0"); p.went = []; monkeypatch.setattr(shrink, "back", p.went.append); monkeypatch.setattr(shrink, "_forget_shadows", lambda device: p.log.open("a").write(f"shadows {device}\n"))
    p.pages = []; screen = type("Screen", (), {"__init__": lambda s: None, "page": lambda s, *lines: p.pages.append(lines), "show": lambda s, *a: None, "close": lambda s: None}); monkeypatch.setattr(shrink, "Screen", screen); return p


def test_everything_in_its_order(pc):
    assert shrink.main() == 0; ran = [l.replace(" --quiet --no-reread --no-tell-kernel --wipe never --wipe-partitions never", "") for l in pc.ran() if not l.startswith("lsblk")]
    assert ran == ["ntfs-3g.probe --readwrite /dev/nvme0n1p3", "sfdisk --dump /dev/nvme0n1", f"ntfsresize --no-action --size {SIZE} /dev/nvme0n1p3", f"ntfsresize --size {SIZE} /dev/nvme0n1p3", "shadows /dev/nvme0n1p3", "sfdisk -N 3 /dev/nvme0n1", "partx --update --nr 3 /dev/nvme0n1"]
    assert not pc.pages and not pc.went


def test_without_a_size_there_is_nothing_to_do(pc): pc.answers(size=0); assert shrink.main() == 0 and not pc.ran()


@pytest.mark.parametrize("code, words", [(14, "only asleep"), (15, "not shut down properly"), (13, "has errors"), (16, "in use"), (99, "can't be opened")])
def test_windows_has_not_let_go(pc, code, words):
    pc.tool("ntfs-3g.probe", code=code); shrink.main(); assert not pc.changed() and words in pc.pages[0][1] and pc.pages[0][2] == "Nothing was changed." and "with 97 GB" in pc.pages[0][3] and not pc.went


def test_without_the_check_nothing_happens(pc, monkeypatch):
    monkeypatch.setattr(shrink.subprocess, "run", (lambda real: lambda argv, **kw: real(argv, **kw) if argv[0] != "ntfs-3g.probe" else (_ for _ in ()).throw(FileNotFoundError(2, "no such tool")))(shrink.subprocess.run))
    shrink.main(); assert not pc.changed() and pc.pages[0][2] == "Nothing was changed."


def test_when_the_dry_run_fails(pc):
    pc.tool("ntfsresize", "ERROR: Volume is scheduled for check.\nRun chkdsk /f and please try again, or see option -f.", 1); shrink.main(); assert not pc.changed() and "check this drive first" in pc.pages[0][1]


def test_too_little_without_it(pc):
    pc.answers(enough=False, freed=0); pc.tool("ntfs-3g.probe", code=14); shrink.main(); assert not pc.changed() and pc.went == ["Windows is only asleep. Start it once and choose Restart there, not Shut down. Nothing was changed."] and "back to Windows" in pc.pages[0][3]


def test_trouble_in_the_middle_says_so(pc):
    pc.tool("partx", "partx: failed", 1); shrink.main(); assert pc.pages[0][2] == "Windows checks its drive at its next start."


@pytest.mark.parametrize("change, words", [
    (lambda l: l["blockdevices"][1].update(ptuuid="x"), "disk with Windows was not found"), (lambda l: l["blockdevices"][0].update(ptuuid=DISK.upper()), "same id"), (lambda l: l["blockdevices"][1]["children"].pop(), "drive was not found"),
    (lambda l: l["blockdevices"][1].update(pttype="dos"), "can't be changed"), (lambda l: l["blockdevices"][1].update(ro=True), "can't be changed"), (lambda l: l["blockdevices"][1]["children"][1].update(fstype="BitLocker"), "locks this drive"),
    (lambda l: l["blockdevices"][1]["children"][1].update(fstype="btrfs"), "not a drive of Windows"), (lambda l: l["blockdevices"][1]["children"][1].update(mountpoints=["/mnt"]), "in use"), (lambda l: l["blockdevices"][1]["children"][1].update(children=[{"name": "dm-0", "mountpoints": [None]}]), "in use")])
def test_only_this_one_drive(pc, change, words):
    pc.disk(change); shrink.main(); assert [l.split()[0] for l in pc.ran()] == ["lsblk"] and words in pc.pages[0][1]


def test_when_lsblk_knows_no_ids(pc):
    """Seen on one of GitHub's machines."""
    table = {"partitiontable": {"label": "gpt", "id": DISK.upper(), "partitions": [{"node": "/dev/nvme0n1p1", "uuid": "E"}, {"node": "/dev/nvme0n1p3", "uuid": WIN.upper()}]}}
    def bare(l): d = l["blockdevices"][1]; d.update(ptuuid=None, pttype=None); [p.update(partuuid=None, partn=None, fstype=None) for p in d["children"]]
    pc.disk(bare); pc.tool("sfdisk", more=f"[[ $1 == --json ]] && cat <<'X' && exit 0\n{json.dumps(table)}\nX\n"); pc.tool("blkid", "ntfs"); shrink.main()
    assert f"ntfsresize --size {SIZE} /dev/nvme0n1p3" in pc.changed() and "partx --update --nr 3 /dev/nvme0n1" in pc.changed() and not pc.pages


def test_small_enough_already(pc): pc.disk(lambda l: l["blockdevices"][1]["children"][1].update(size=SIZE)); shrink.main(); assert [l.split()[0] for l in pc.ran()] == ["lsblk"] and not pc.pages


def test_an_odd_size(pc): pc.answers(size=SIZE + 100); shrink.main(); assert not pc.changed() and "not possible" in pc.pages[0][1]


def test_restore_points(tmp_path):
    drive = tmp_path / "drive"; head = shrink.SIGN + b"\2\0\0\0\1\0\0\0\0\x1e" + bytes(22); drive.write_bytes(b"NTFS" * 1920 + head + (12345678).to_bytes(8, "little") + b"rest" * 114 + b"behind")
    shrink_real = shrink._forget_shadows; assert shrink_real(str(drive)) and drive.read_bytes() == b"NTFS" * 1920 + head + bytes(8) + b"rest" * 114 + b"behind"; assert not shrink_real(str(drive))
    drive.write_bytes(b"\0" * 9000); assert not shrink_real(str(drive)) and drive.read_bytes() == b"\0" * 9000
