"""disk/answers.py: which disk may the installer use, and when does it have to ask."""
import importlib.util
import json
import pathlib
import subprocess

import pytest

GB, HASH = 10 ** 9, "$6$abcdefgh1234$" + "A" * 86
ROOT = pathlib.Path(__file__).parents[2]


@pytest.fixture
def answers(tmp_path, monkeypatch):
    monkeypatch.setenv("STIPPLE_MEDIUM", str(tmp_path / "medium")); monkeypatch.setenv("STIPPLE_OUT", str(tmp_path / "out.ks")); (tmp_path / "medium/stipple").mkdir(parents=True)
    spec = importlib.util.spec_from_file_location("answers", ROOT / "disk/answers.py"); module = importlib.util.module_from_spec(spec); spec.loader.exec_module(module); return module


def disk(name="nvme0n1", ptuuid="d-1", gap=200, **more):
    """A PC with Windows: start partition, Windows, then empty room, then our installer, then Windows' own rescue system."""
    p = lambda n, start, size, uuid: {"name": f"{name}p{n}", "type": "part", "start": int(start * GB / 512), "size": int(size * GB), "partuuid": uuid}
    return {"name": name, "type": "disk", "pttype": "gpt", "ptuuid": ptuuid, "ro": False, "size": 1000 * GB, "children": [p(1, 0.001, 0.1, "e"), p(3, 0.2, 980.8 - gap, "c"), p(4, 981, 15, "OURS"), p(5, 996.1, 3.8, "r")], **more}


GOOD = {"disk": "D-1", "partition": "ours", "freed": 200 * GB, "language": "de_DE.UTF-8", "keyboard": "de (nodeadkeys)", "timezone": "Europe/Berlin", "name": "alex", "full": "Alex O'Neil", "password": HASH}


def run(answers, tmp_path, monkeypatch, given, disks):
    if given is not None: (tmp_path / "medium/stipple/answers.json").write_text(given if isinstance(given, str) else json.dumps(given), encoding="utf-8")
    monkeypatch.setattr(answers, "disks", lambda: disks); answers.main(); return (tmp_path / "out.ks").read_text().splitlines()


def test_everything_answered(answers, tmp_path, monkeypatch):
    assert run(answers, tmp_path, monkeypatch, GOOD, [disk(), disk("sda", "d-2", children=[])]) == ["lang de_DE.UTF-8", "keyboard --xlayouts='de (nodeadkeys)'", "timezone Europe/Berlin --utc", f"user --name=alex --groups=wheel --password={HASH} --iscrypted --gecos='Alex ONeil'",
        "rootpw --lock", "ignoredisk --only-use=nvme0n1", "clearpart --none", "autopart --type=btrfs --noswap", "firstboot --disable", "reboot"]


def test_usb_stick(answers, tmp_path, monkeypatch): assert run(answers, tmp_path, monkeypatch, None, [disk()]) == [""]


@pytest.mark.parametrize("change, disks", [
    ({}, [disk(ptuuid="d-9")]), ({}, [disk(gap=20)]), ({}, []), ({}, [disk(), disk("sda", "d-2", children=disk()["children"])]), ({}, [disk(pttype="dos")]), ({}, [disk(ro=True)]), ({}, [disk("nvme0n1; rm")]),
    ({"partition": ""}, [disk()]), ({"partition": "other"}, [disk()]), ({"freed": 10 * GB}, [disk()]), ({"freed": 300 * GB}, [disk()]), ({"disk": ""}, [disk()])])
def test_asks_when_the_disk_looks_different(answers, tmp_path, monkeypatch, change, disks):
    lines = run(answers, tmp_path, monkeypatch, {**GOOD, **change}, disks); assert not any(w in " ".join(lines) for w in ("autopart", "ignoredisk", "clearpart", "reboot")) and "timezone Europe/Berlin --utc" in lines


@pytest.mark.parametrize("keys, line", [("us,ru (phonetic)", "keyboard --xlayouts='us','ru (phonetic)' --switch='grp:alt_shift_toggle'"), ("fr", "keyboard --xlayouts='fr'")])
def test_two_keyboards(answers, tmp_path, monkeypatch, keys, line):
    out = run(answers, tmp_path, monkeypatch, GOOD | {"keyboard": keys}, [disk(), disk("sda", "d-2", children=[])]); assert line in out and out[-1] == "reboot"


@pytest.mark.parametrize("change", [{"keyboard": "us,ru,de"}, {"keyboard": "us,"}, {"keyboard": "us,ru' --x='"}, {"name": "root"}, {"name": "a b"}, {"password": "secret"}, {"password": HASH + "\nreboot"}, {"language": "x"}, {"keyboard": "de'; reboot"}, {"timezone": "../etc"}])
def test_strange_answers_are_left_out(answers, tmp_path, monkeypatch, change):
    lines = run(answers, tmp_path, monkeypatch, {**GOOD, **change}, [disk()]); assert "reboot" not in lines and "autopart --type=btrfs --noswap" in lines and "/etc" not in " ".join(lines)


def test_broken_file(answers, tmp_path, monkeypatch): assert run(answers, tmp_path, monkeypatch, "{nonsense", [disk()]) == [""]
def test_with_a_byte_order_mark(answers, tmp_path, monkeypatch): assert "reboot" in run(answers, tmp_path, monkeypatch, "\ufeff" + json.dumps(GOOD), [disk()])


def test_settings_for_the_iso():
    import tomllib
    made = subprocess.run(["python3", str(ROOT / "disk/make.py"), "ghcr.io/someone/stipple-os:latest"], capture_output=True, text=True, check=True).stdout; script = tomllib.loads(made)["customizations"]["installer"]["kickstart"]["contents"]
    assert "registry ghcr.io/someone/stipple-os:latest\n" in script and script.count("%end") == 5 and script.index("set sysroot.bootloader none") > script.index("\n%pre-install ") and "clearpart --none" in script and "KICKSTART" not in made
    assert "\nbootloader --append=\"bluetooth.disable_ertm=1\"\n" in script and script.index("rm -f /etc/systemd/system/default.target") > script.index("\n%post ")      # no extra restart, and always a desktop
    assert subprocess.run(["python3", str(ROOT / "disk/make.py"), "ghcr.io/x/y:latest; reboot"], capture_output=True).returncode


def test_the_look_travels_inside(tmp_path):
    import re, sys, tomllib
    made = subprocess.run(["python3", str(ROOT / "disk/make.py"), "ghcr.io/x/y:latest"], capture_output=True, text=True, check=True).stdout; script = tomllib.loads(made)["customizations"]["installer"]["kickstart"]["contents"]
    part = re.search(r"^%pre --interpreter=/usr/bin/python3 --log=/tmp/stipple-look.log\n(.*?)^%end", script, re.M | re.S)[1]; subprocess.run([sys.executable, "-c", part], env={"STIPPLE_ROOT": str(tmp_path)}, check=True)
    pictures = tmp_path / "usr/share/anaconda/pixmaps"; css = (pictures / "fedora.css").read_text(); assert css == (ROOT / "disk/look/stipple.css").read_text() and len(made) < 90_000          # small: the installer reads all of it before it draws anything
    assert all((pictures / name).is_file() for name in re.findall(r'url\("([\w.]+)"\)', css)) and {p.name for p in (tmp_path / "usr/share/fonts/stipple").iterdir()} == {"Doto.ttf", "SpaceMono-Regular.ttf"}
    assert css.count("{") == css.count("}")
