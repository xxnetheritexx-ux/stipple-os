"""The start menu we write for the boot loader, and the small programs around it. (tests/bench/boot.py starts the real thing in a virtual computer.)"""
import json
import os
import pathlib
import shutil
import subprocess

import pytest

from stipple import bootmenu, boots

SRC = pathlib.Path(__file__).resolve().parents[2] / "system_files"
WINDOWS = boots.Entry("0003", "Windows Boot Manager", "\\EFI\\Microsoft\\Boot\\bootmgfw.efi", "aaaa1111-0000-0000-0000-000000000001")
ON = {"menu": True, "wait": 5, "default": "stipple"}
ID = "8be4df61-93ca-11d2-aa0d-00e098032b8c"


@pytest.fixture
def pc(tmp_path, monkeypatch):
    """/boot of a computer with two versions of Stipple."""
    root = tmp_path / "root"; tools = tmp_path / "bin"; tools.mkdir()
    (root / "boot/grub2").mkdir(parents=True); (root / "boot/loader.0/entries").mkdir(parents=True); (root / "boot/loader").symlink_to("loader.0"); (root / "sys/firmware/efi").mkdir(parents=True)
    for n, name in ((1, "old"), (2, "new")): version(root, n, name)
    for size in ("1", "1.5", "2"): (root / bootmenu.THEMES / size).mkdir(parents=True); (root / bootmenu.THEMES / size / "theme.txt").write_text(size)
    monkeypatch.setattr(bootmenu, "ROOT", root); monkeypatch.setattr(boots, "ROOT", root); monkeypatch.setenv("PATH", f"{tools}:{os.environ['PATH']}")
    return Computer(root, tools)


class Computer:
    def __init__(self, root, tools): self.root, self.tools = root, tools
    def grub(self, name): return (self.root / "boot/grub2" / name).read_text()
    def says(self, tool, text, code=0): f = self.tools / tool; (self.tools / f"{tool}.txt").write_text(text); f.write_text(f'#!/bin/sh\necho "$@" >> {self.tools}/{tool}.log\ncat {self.tools}/{tool}.txt\nexit {code}\n'); f.chmod(0o755)
    def log(self, tool): f = self.tools / f"{tool}.log"; return f.read_text() if f.exists() else ""
    def screen(self, name, mode, status="connected"): d = self.root / "sys/class/drm" / name; d.mkdir(parents=True); (d / "status").write_text(status + "\n"); (d / "modes").write_text(mode)


def version(root, n, name, options="rw quiet", ours=True):
    (root / f"boot/loader.0/entries/ostree-{n}.conf").write_text(f"title Stipple 45 ({name})\nversion {n}\noptions root=UUID=77 {options} ostree=/ostree/boot.1/default/{name}/0\nlinux /ostree/default-{name}/vmlinuz-7\ninitrd /ostree/default-{name}/initramfs-7.img\naboot /x\n")
    tree = root / f"ostree/boot.1/default/{name}/0/usr/lib/dracut/modules.d/90stipple"
    if ours: tree.mkdir(parents=True, exist_ok=True); (tree / "stipple-start.sh").write_text("x")
    elif tree.exists(): shutil.rmtree(tree)


def sound(tmp, texts):
    """GRUB's own checker reads every file."""
    for name, text in texts.items():
        f = tmp / name; f.write_text(text)
        run = subprocess.run(["grub2-script-check", str(f)], capture_output=True, text=True)
        assert run.returncode == 0, name + run.stderr


def entry(menu, name): return menu.split(f"--id {name} {{\n")[1].split("\n}\n")[0]


def test_versions_newest_first(pc):
    version(pc.root, 10, "newest"); assert [v["version"] for v in bootmenu.kernels()] == ["10", "2", "1"]
    assert bootmenu.kernels()[1]["linux"] == "/ostree/default-new/vmlinuz-7"


def test_menu(pc, tmp_path):
    out = bootmenu.files(ON, WINDOWS, "ABCD-1234", bootmenu.kernels()); sound(tmp_path, out)
    menu = out["menu.cfg"]
    assert "set default=stipple" in menu and "set timeout=5" in menu
    windows = entry(menu, "windows"); assert "rdinit=/stipple-start stipple.start=windows:0003" in windows and "default-new" in windows and "chainloader" not in windows
    stipple = entry(menu, "stipple"); assert stipple.index("default-old") < stipple.index("else") < stipple.index("default-new") and "stipple.start" not in stipple
    assert "[ ! -f /loader.0/entries/ostree-2.conf" in out["start.cfg"]
    assert out["more.cfg"].index("(new)") < out["more.cfg"].index("(old)") < out["more.cfg"].index("BIOS settings")


@pytest.mark.parametrize("settings, windows", [({**ON, "menu": False}, WINDOWS), (ON, None)])
def test_no_menu_without_a_choice(pc, tmp_path, settings, windows):
    out = bootmenu.files(settings, windows, "ABCD-1234", bootmenu.kernels()); sound(tmp_path, out)
    assert list(out) == ["start.cfg"] and "hidden" in out["start.cfg"]


def test_windows_when_the_newest_version_is_not_ours(pc):
    version(pc.root, 3, "bazzite", ours=False)
    assert "default-new" in entry(bootmenu.files(ON, WINDOWS, "ABCD-1234", bootmenu.kernels())["menu.cfg"], "windows")


def test_windows_straight(pc):
    for name in ("old", "new"): version(pc.root, {"old": 1, "new": 2}[name], name, ours=False)
    none = entry(bootmenu.files(ON, WINDOWS, "ABCD-1234", bootmenu.kernels())["menu.cfg"], "windows")
    assert "chainloader /EFI/Microsoft/Boot/bootmgfw.efi" in none and "--set=root ABCD-1234" in none
    version(pc.root, 2, "new"); assert "chainloader" in entry(bootmenu.files(ON, WINDOWS, "ABCD-1234", bootmenu.kernels(), direct=True)["menu.cfg"], "windows")
    assert "chainloader" not in entry(bootmenu.files(ON, WINDOWS, "", bootmenu.kernels(), direct=True)["menu.cfg"], "windows")


def test_strange_options_cannot_break_out(pc, tmp_path):
    version(pc.root, 3, "odd", options="""a=$(x) b=`y` c="z" d='q' e;halt f} g{ h|i j>k $ignition_firstboot l\\m n&o #p""")
    (pc.root / "boot/loader.0/entries/ostree-3.conf").write_text((pc.root / "boot/loader.0/entries/ostree-3.conf").read_text().replace("(odd)", "(odd' { halt } Ä$x)"))
    out = bootmenu.files(ON, WINDOWS, "ABCD-1234", bootmenu.kernels()); sound(tmp_path, out)
    line = next(x for x in out["more.cfg"].splitlines() if "default-odd/vmlinuz" in x)
    # a shell reads single quotes the same way: every word has to come back as it was
    words = subprocess.run(["bash", "-c", "ignition_firstboot='$ignition_firstboot'; printf '%s\\n' " + line.split(" ", 3)[3]], capture_output=True, text=True).stdout.split("\n")
    assert words[-2:] == ["ostree=/ostree/boot.1/default/odd/0", ""] and {"a=$(x)", "b=`y`", 'c="z"', "d='q'", "e;halt", "f}", "g{", "h|i", "j>k", "$ignition_firstboot", "l\\m", "n&o", "#p"} <= set(words)


@pytest.mark.parametrize("screens, first", [([], ("1920x1080", "1")), ([("card1-DP-1", "3840x2160\n1920x1080\n", "connected")], ("3840x2160", "2")), ([("card1-DP-1", "2560x1440\n", "connected"), ("card1-HDMI-A-1", "3840x2160\n", "disconnected")], ("2560x1440", "1.5")),
                                            ([("card0-eDP-1", "1366x768\n", "connected")], ("1366x768", "1")), ([("card0-Virtual-1", "", "connected")], ("1920x1080", "1")), ([("card0-DP-1", "640x480\n", "connected")], ("1920x1080", "1"))])
def test_screens(pc, screens, first):
    for s in screens: pc.screen(*s)
    assert bootmenu.screens()[0] == first and bootmenu.screens()[-1] == ("auto", "1")


def test_hook_leaves_the_rest_alone():
    mine = "set mine=1\n# a note"
    once = bootmenu.hooked(mine); assert once.startswith(mine + "\n") and once.count("start.cfg") == 2
    assert bootmenu.hooked(once) == once and bootmenu.hooked(once + "set later=1\n").startswith(mine + "\nset later=1\n")


def test_writing(pc):
    (pc.root / "boot/grub2/custom.cfg").write_text("set mine=1\n"); pc.screen("card1-DP-1", "2560x1440\n")
    bootmenu.write(ON, WINDOWS, "ABCD-1234"); mine = pc.root / "boot/grub2/stipple"
    assert sorted(f.name for f in mine.iterdir()) == ["look-1", "look-1.5", "menu.cfg", "more.cfg", "start.cfg"] and pc.grub("custom.cfg").startswith("set mine=1\n") and (mine / "look-1.5/theme.txt").read_text() == "1.5"
    before = {f: f.stat().st_mtime_ns for f in mine.rglob("*")}; bootmenu.write(ON, WINDOWS, "ABCD-1234"); assert before == {f: f.stat().st_mtime_ns for f in mine.rglob("*")}
    (pc.root / bootmenu.THEMES / "1/theme.txt").write_text("changed"); bootmenu.write(ON, WINDOWS, "ABCD-1234"); assert (mine / "look-1/theme.txt").read_text() == "changed"
    bootmenu.write(ON, None, ""); assert [f.name for f in mine.iterdir()] == ["start.cfg"]


FIRMWARE = "BootCurrent: 0001\nTimeout: 1 seconds\nBootOrder: 0003,0001\nBoot0001* Fedora\tHD(1,GPT,aaaa1111-0000-0000-0000-000000000001,0x800,0x64000)/\\EFI\\fedora\\shimx64.efi\nBoot0003* Windows Boot Manager\tHD(1,GPT,aaaa1111-0000-0000-0000-000000000001,0x800,0x64000)/\\EFI\\Microsoft\\Boot\\bootmgfw.efi57494e44\n"
DISKS = json.dumps({"blockdevices": [{"name": "nvme0n1", "type": "disk", "size": 500 << 30, "rm": False, "start": None, "children": [{"name": "nvme0n1p1", "type": "part", "size": 200 << 20, "start": 2048, "fstype": "vfat", "uuid": "12AB-34CD", "partuuid": "aaaa1111-0000-0000-0000-000000000001", "parttypename": "EFI System", "mountpoints": ["/boot/efi"]}]}]})


def test_refresh_and_settings(pc):
    pc.says("efibootmgr", FIRMWARE); pc.says("lsblk", DISKS)
    assert bootmenu.main(["refresh"]) == 0 and (pc.root / bootmenu.FLAG).read_text() == "0003\n" and "stipple.start=windows:0003" in pc.grub("stipple/menu.cfg")
    (pc.root / "etc/stipple").mkdir(parents=True); (pc.root / "etc/stipple/boot.json").write_text('{"direct": true, "other": 1}')
    assert bootmenu.main(["menu", "on", "0", "windows"]) == 0
    assert json.loads((pc.root / "etc/stipple/boot.json").read_text()) == {"direct": True, "other": 1, "menu": True, "wait": 1, "default": "windows"}
    assert "set default=windows" in pc.grub("stipple/menu.cfg") and "--set=root 12AB-34CD" in pc.grub("stipple/menu.cfg")
    pc.says("efibootmgr", FIRMWARE.split("Boot0003")[0]); assert bootmenu.main(["refresh"]) == 0 and not (pc.root / bootmenu.FLAG).exists() and not (pc.root / "boot/grub2/stipple/menu.cfg").exists()


def test_update_while_turning_off(pc):
    """The system has switched to an update a moment ago: a new list next to the old one, and the link points there."""
    pc.says("efibootmgr", FIRMWARE); pc.says("lsblk", DISKS); assert bootmenu.main(["updated"]) == 0 and not (pc.root / "boot/grub2/stipple").exists()        # there was no menu
    assert bootmenu.main(["refresh"]) == 0; before, asked = pc.grub("stipple/menu.cfg"), pc.log("efibootmgr")
    assert bootmenu.main(["updated"]) == 0 and pc.grub("stipple/menu.cfg") == before and pc.log("efibootmgr") == asked                                         # no update: nothing to do
    shutil.copytree(pc.root / "boot/loader.0", pc.root / "boot/loader.1"); f = pc.root / "boot/loader.1/entries/ostree-2.conf"; (pc.root / "boot/loader.1/entries/ostree-3.conf").write_text(f.read_text().replace("version 2", "version 3").replace("new", "newest"))
    version_tree = pc.root / "ostree/boot.1/default/newest/0/usr/lib/dracut/modules.d/90stipple"; version_tree.mkdir(parents=True); (version_tree / "stipple-start.sh").write_text("x")
    (pc.root / "boot/loader").unlink(); (pc.root / "boot/loader").symlink_to("loader.1")
    assert bootmenu.main(["updated"]) == 0; menu, start = pc.grub("stipple/menu.cfg"), pc.grub("stipple/start.cfg")
    assert "/ostree/default-newest/vmlinuz-7" in entry(menu, "stipple") and "/loader.1/entries/ostree-3.conf" in start and "stipple.start=windows:0003" in entry(menu, "windows")
    assert bootmenu.main(["updated"]) == 0 and pc.grub("stipple/menu.cfg") == menu


def test_the_list_cannot_be_read(pc):
    """Then nobody knows if Windows is still there, and the menu has to stay."""
    pc.says("efibootmgr", FIRMWARE); pc.says("lsblk", DISKS); assert bootmenu.main(["refresh"]) == 0; before = pc.grub("stipple/menu.cfg")
    pc.says("efibootmgr", "EFI variables are not supported on this system.", 2); assert bootmenu.main(["refresh"]) == 1 and pc.grub("stipple/menu.cfg") == before and (pc.root / bootmenu.FLAG).exists()


@pytest.mark.parametrize("argv", [[], ["menu"], ["menu", "on", "x", "stipple"], ["menu", "on", "-1", "stipple"], ["menu", "maybe", "5", "stipple"], ["menu", "on", "5", "linux"], ["refresh", "x"]])
def test_only_what_it_knows(pc, argv): assert bootmenu.main(argv) == 2 and not (pc.root / "boot/grub2/stipple").exists()


def test_back_to_the_front(pc):
    pc.says("efibootmgr", FIRMWARE); assert bootmenu.main(["first"]) == 0 and pc.log("efibootmgr").splitlines()[-1] == "-q -o 0001,0003"
    pc.says("efibootmgr", "BootOrder: 0003\nBoot0003* Windows Boot Manager\tx\n"); assert bootmenu.main(["first"]) == 1


def test_no_grub(pc): shutil.rmtree(pc.root / "boot/grub2"); pc.says("efibootmgr", FIRMWARE); pc.says("lsblk", DISKS); assert bootmenu.main(["refresh"]) == 1


@pytest.mark.parametrize("argv, code, last", [(["0003"], 0, "-q -n 0003"), (["none"], 0, "-q -N"), (["0009"], 1, ""), (["3"], 2, None), (["0003;x"], 2, None), ([], 2, None), (["0003", "0001"], 2, None)])
def test_next_time(pc, argv, code, last):
    pc.says("efibootmgr", FIRMWARE); script = (SRC / "usr/libexec/stipple/boot-once").read_text().replace("PATH=/usr/bin", f"PATH={pc.tools}:/usr/bin"); f = pc.tools / "boot-once"; f.write_text(script)
    assert subprocess.run(["bash", str(f), *argv], capture_output=True).returncode == code
    assert (pc.log("efibootmgr").splitlines() or [None])[-1] == last


def variables(folder, entries):
    folder.mkdir()
    for number, name, path in entries: (folder / f"Boot{number}-{ID}").write_bytes(b"\x07\0\0\0\x01\0\0\0\x62\0" + (name + "\0").encode("utf-16-le") + b"\x04\x04\x46\0" + (path + "\0").encode("utf-16-le") + b"\x7f\xff\x04\0WINDOWS\0\x01\0")


@pytest.mark.parametrize("asked, there, wanted", [("0003", [("0001", "Fedora", "\\EFI\\fedora\\shimx64.efi"), ("0003", "Windows Boot Manager", "\\EFI\\Microsoft\\Boot\\bootmgfw.efi")], b"\x03\x00"),
                                                  ("0003", [("0001", "Fedora", "\\EFI\\fedora\\shimx64.efi"), ("0A1B", "Windows Boot Manager", "\\EFI\\MICROSOFT\\BOOT\\BOOTMGFW.EFI")], b"\x1b\x0a"),
                                                  ("0001", [("0001", "Fedora", "\\EFI\\fedora\\shimx64.efi"), ("0012", "Windows Boot Manager", "\\EFI\\Microsoft\\Boot\\bootmgfw.efi")], b"\x12\x00"),
                                                  ("0003", [("0001", "Fedora", "\\EFI\\fedora\\shimx64.efi")], None), ("", [], None)])
@pytest.mark.parametrize("shell", ["bash", "dash"])
def test_handing_over(tmp_path, asked, there, wanted, shell):
    if not shutil.which(shell): pytest.skip("not here")
    variables(tmp_path / "vars", there); run = subprocess.run([shell, str(SRC / "usr/lib/dracut/modules.d/90stipple/stipple-start.sh"), asked], env={**os.environ, "STIPPLE_EFIVARS": str(tmp_path / "vars")})
    next_one = tmp_path / "vars" / f"BootNext-{ID}"
    if wanted: assert run.returncode == 0 and next_one.read_bytes() == b"\x07\0\0\0" + wanted
    else: assert run.returncode == 1 and not next_one.exists()


# --- the window -----------------------------------------------------------------------------------------------------------
class Session:
    """A desktop that is asked to restart. answers: what isShuttingDown says, one after the other (None: nobody there any more)."""
    def __init__(self, monkeypatch, answers):
        self.did, self.answers, self.now = [], list(answers), 0.0
        monkeypatch.setattr(boots, "_run", self.run); monkeypatch.setattr(boots.time, "sleep", self.sleep); monkeypatch.setattr(boots.time, "time", lambda: self.now); monkeypatch.setenv("XDG_CURRENT_DESKTOP", "KDE")
    def sleep(self, seconds): self.now += seconds
    def run(self, argv, limit=20):
        if argv[0] == "efibootmgr": return 0, FIRMWARE
        if argv[0] == "pkexec": self.did.append(argv[2]); return 0, ""
        if "logoutAndReboot" in argv: self.did.append("restart"); return 0, ""
        if "isShuttingDown" in argv:
            if not self.answers: raise SystemExit("switched off")
            a = self.answers.pop(0); return (1, "no such service") if a is None else (0, f"b {str(a).lower()}")
        raise AssertionError(argv)


def test_restart_called_off(monkeypatch):
    pc = Session(monkeypatch, [False, True, True, False])
    with pytest.raises(boots.Trouble, match="called off"): boots.to_windows()
    assert pc.did == ["0003", "restart", "none"]


def test_restart_goes_through(monkeypatch):
    pc = Session(monkeypatch, [False, True, True, None, None])
    with pytest.raises(SystemExit): boots.to_windows()
    assert pc.did == ["0003", "restart"]                # nothing is taken back while the desktop closes


def test_restart_never_began(monkeypatch):
    pc = Session(monkeypatch, [False] * 60)
    with pytest.raises(boots.Trouble): boots.to_windows()
    assert pc.did == ["0003", "restart", "none"] and pc.now >= 45


def test_disk_picture():
    from stipple import boot_app
    P = boots.Partition; GB = 10 ** 9
    disk = {"name": "sda", "model": "Fast One", "size": 1000 * GB, "parts": [P("sda1", "vfat", size=GB, role="start"), P("sda2", "", size=GB, role="start"), P("sda3", "ntfs", size=498 * GB, role="windows"), P("sda4", "ext4", size=2 * GB, role="stipple"), P("sda5", "btrfs", size=400 * GB, role="stipple"), P("", size=98 * GB, role="free")]}
    out = boot_app.picture([disk])[0]
    assert [(p["role"], round(p["share"], 3)) for p in out["parts"]] == [("start", .002), ("windows", .498), ("stipple", .402), ("free", .098)]
    assert [(x["name"], x["size"]) for x in out["legend"]] == [("Stipple", "402 GB"), ("Windows", "498 GB"), ("Empty", "98 GB")] and out["size"] == "1 TB"


def test_windows_drives():
    from stipple import boot_app
    P = boots.Partition; GB = 1 << 30
    parts = [P("sda3", "ntfs", "Basic data partition", 400 * GB, role="windows"), P("sda4", "bitlocker", "", 90 * GB, role="windows"), P("sda5", "ntfs", "Games", 90 * GB, role="windows", where="/run/media/me/Games"), P("sda6", "ntfs", "tiny", GB, role="windows")]
    assert [(d["id"], d["name"], d["locked"], d["open"]) for d in boot_app.drives([{"parts": parts}])] == [("sda3", "Windows", False, False), ("sda4", "Data", True, False), ("sda5", "Games", False, True)]


@pytest.mark.parametrize("said, result", [("Mounted /dev/sda3 at /run/media/me/My Windows", "/run/media/me/My Windows"), ("Mounted /dev/sda3 at /run/media/me/Windows.\n", "/run/media/me/Windows"),
                                          ("Error mounting /dev/sda3: GDBus.Error:org.freedesktop.UDisks2.Error.AlreadyMounted: Device /dev/sda3 is already mounted at `/run/media/me/C'.\n", "/run/media/me/C"),
                                          ("Error mounting /dev/sda3: GDBus.Error:org.freedesktop.UDisks2.Error.NotAuthorizedDismissed: The authentication dialog was dismissed", "password"), ("Error mounting: wrong fs type, bad option, bad superblock", "Restart instead of Shut down")])
def test_opening_a_drive(monkeypatch, said, result):
    monkeypatch.setattr(boots, "_run", lambda argv, limit=20: (0 if said.startswith("Mounted") else 1, said))
    if result.startswith("/"): assert boots.open_drive(boots.Partition("sda3")) == result
    else:
        with pytest.raises(boots.Trouble, match=result): boots.open_drive(boots.Partition("sda3"))
