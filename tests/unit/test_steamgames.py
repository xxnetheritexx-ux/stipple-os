"""Steam games that are installed in Windows, on made-up drives."""
import json
import os
import pathlib
import stat
import struct
import tempfile
import time

import pytest

from stipple import drives, games, steamfiles, wingames
from stipple.steamfiles import Block

NOW = time.time()


def acf(appid, name, folder, flags=4, build="100", depots=None, more="", size=5000):
    d = "".join(f'\t\t"{k}"\n\t\t{{\n\t\t\t"manifest"\t\t"{v}"\n\t\t\t"size"\t\t"10"\n\t\t}}\n' for k, v in (depots or {str(int(appid) + 1): build + "7"}).items())
    return (f'"AppState"\n{{\n\t"appid"\t\t"{appid}"\n\t"universe"\t\t"1"\n\t"LauncherPath"\t\t"C:\\\\Program Files (x86)\\\\Steam\\\\steam.exe"\n\t"name"\t\t"{name}"\n\t"StateFlags"\t\t"{flags}"\n\t"installdir"\t\t"{folder}"\n'
            f'\t"SizeOnDisk"\t\t"{size}"\n\t"buildid"\t\t"{build}"\n\t"TargetBuildID"\t\t"{build}"\n\t"BytesToDownload"\t\t"77"\n\t"InstalledDepots"\n\t{{\n{d}\t}}\n\t"UserConfig"\n\t{{\n\t\t"language"\t\t"german"\n\t}}\n\t"MountedConfig"\n\t{{\n\t\t"language"\t\t"german"\n\t}}\n{more}}}\n')


def put(place, text, age=1000.0):
    place.parent.mkdir(parents=True, exist_ok=True); place.write_text(text) if isinstance(text, str) else place.write_bytes(text); os.utime(place, (NOW - age, NOW - age)); return place


@pytest.fixture
def tmp_path():
    """In memory: a container's own disk is layered already and does not take the marks of another layer."""
    with tempfile.TemporaryDirectory(dir="/dev/shm") as place: yield pathlib.Path(place)


@pytest.fixture
def lib(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path / "home")); (tmp_path / "home").mkdir(exist_ok=True)
    low = tmp_path / "win/steamapps"
    for appid, name, folder in (("10", "Alpha", "Alpha Game"), ("20", "Beta", "beta"), ("30", "Gamma", "Gamma")): put(low / f"appmanifest_{appid}.acf", acf(appid, name, folder))
    for f, text in (("common/Alpha Game/a.exe", "old a"), ("common/Alpha Game/data/x.pak", "old x"), ("common/Alpha Game/save.ini", "win save"), ("common/Beta/b.exe", "b"), ("common/Gamma/g.exe", "g"), ("downloading/10/part", "x"), ("libraryfolders.vdf", "x"), ("workshop/content/10/1/mod", "m"), ("workshop/downloads/1", "x")): put(low / f, text)
    return wingames.Library("aaaaaaaa-bbbbbbbb", "Windows", low, None, tmp_path / "home/lib")


def shown(lib, rel):
    """What overlayfs would show for a file: None if it is not there."""
    parts = pathlib.PurePath(rel).parts; up, low, through = lib.upper, lib.lower, True
    for i, part in enumerate(parts):
        up, low = up / part, low / part
        if wingames._absent(up): return None
        if up.is_dir() and wingames._alone(up): through = False
    if up.is_file(): return up.read_text()
    return low.read_text() if through and low.is_file() else None


def app(lib, appid): return steamfiles.parse(shown(lib, f"appmanifest_{appid}.acf")).block("AppState")
def go(lib, elsewhere=(), facts=None, wanted=frozenset()): g, f = wingames.prepare(lib, set(elsewhere), facts or {a: ("game", frozenset({"windows"})) for a in ("10", "20", "30")}, wanted); return {x.appid: x for x in g}, f


def test_first_time(lib):
    before = sorted((str(p), p.stat().st_mtime_ns, p.read_bytes() if p.is_file() else b"") for p in lib.lower.rglob("*"))
    found, force = go(lib); assert [g.name for g in found.values()] == ["Alpha", "Beta", "Gamma"] and force == set() and {g.state for g in found.values()} == {"ready"}
    a = app(lib, "10"); assert (a.text("StateFlags"), a.text("installdir"), a.get("LauncherPath"), a.text("BytesToDownload"), a.text("TargetBuildID"), a.text("buildid")) == ("4", "Alpha Game", None, "0", "0", "100")
    for part in ("UserConfig", "MountedConfig"): assert a.block(part).items == [["language", "german"], ["platform_override_dest", "linux"], ["platform_override_source", "windows"]]
    assert app(lib, "20").text("installdir") == "Beta"                          # the way the folder is really written
    assert shown(lib, "common/Alpha Game/a.exe") == "old a" and shown(lib, "workshop/content/10/1/mod") == "m"
    assert [shown(lib, x) for x in ("downloading/10/part", "libraryfolders.vdf", "workshop/downloads/1")] == [None] * 3
    assert before == sorted((str(p), p.stat().st_mtime_ns, p.read_bytes() if p.is_file() else b"") for p in lib.lower.rglob("*"))
    assert stat.S_IMODE(lib.merged.stat().st_mode) == 0o555


def test_what_is_left_out(lib):
    put(lib.lower / "appmanifest_228980.acf", acf("228980", "Steamworks Common Redistributables", "Steamworks Shared")); put(lib.lower / "common/Steamworks Shared/x", "x")
    put(lib.lower / "appmanifest_40.acf", acf("40", "Half", "Half", flags=1026)); put(lib.lower / "common/Half/x", "x"); put(lib.lower / "appmanifest_50.acf", acf("50", "No Folder", "Nope")); put(lib.lower / "appmanifest_60.acf", acf("60", "Sly", "../../../etc"))
    put(lib.lower / "appmanifest_70.acf", "garbage {"); put(lib.lower / "appmanifest_80.acf", acf("80", "SDK", "SDK")); put(lib.lower / "common/SDK/x", "x"); put(lib.lower / "appmanifest_90.acf", acf("91", "Wrong number", "Beta"))
    facts = {a: ("game", frozenset({"windows"})) for a in ("10", "20", "30")} | {"80": ("tool", frozenset({"windows"}))}
    found, _ = go(lib, elsewhere={"30"}, facts=facts); assert set(found) == {"10", "20"}
    assert [shown(lib, f"appmanifest_{n}.acf") for n in ("228980", "40", "50", "60", "70", "80", "90", "30")] == [None] * 8
    found, _ = go(lib, facts=facts); assert set(found) == {"10", "20", "30"} and app(lib, "30")            # no longer installed here for real: Windows' one shows again


def test_linux_version(lib):
    facts = {"10": ("game", frozenset({"windows", "linux"})), "20": ("game", frozenset({"windows"}))}
    assert go(lib, facts=facts)[1] == {"10", "30"}                              # both systems, and the one nobody knows


def test_waiting_update_in_windows(lib):
    put(lib.lower / "appmanifest_10.acf", acf("10", "Alpha", "Alpha Game", flags=1030, more='\t"StagedDepots"\n\t{\n\t\t"11"\n\t\t{\n\t\t\t"manifest"\t\t"5"\n\t\t}\n\t}\n')); go(lib); a = app(lib, "10"); assert a.text("StateFlags") == "4" and a.get("StagedDepots") is None


def test_updated_here_then_in_windows(lib):
    go(lib)
    # Steam updates it here
    put(lib.upper / "common/Alpha Game/a.exe", "new a", 500); put(lib.upper / "common/Alpha Game/fresh.dll", "f", 500); put(lib.upper / "appmanifest_10.acf", acf("10", "Alpha", "Alpha Game", build="200", size=6000)); put(lib.upper / "common/Alpha Game/save.ini", "my save", 400)
    found, _ = go(lib); assert (found["10"].state, found["10"].size) == ("updated", 6000) and shown(lib, "common/Alpha Game/a.exe") == "new a" and app(lib, "10").text("buildid") == "200"
    # later Windows updates it further, and a save is newer there
    put(lib.lower / "common/Alpha Game/a.exe", "newest a", 100); put(lib.lower / "common/Alpha Game/save.ini", "newer win save", 90); put(lib.lower / "appmanifest_10.acf", acf("10", "Alpha", "Alpha Game", build="300"))
    found, _ = go(lib); assert found["10"].state == "ready" and app(lib, "10").text("buildid") == "300" and app(lib, "10").block("MountedConfig").text("platform_override_source") == "windows"
    assert shown(lib, "common/Alpha Game/a.exe") == "newest a" and shown(lib, "common/Alpha Game/save.ini") == "newer win save"
    assert [p.read_text() for p in (lib.place / "older").rglob("save.ini")] == ["my save"]                 # nothing small is ever lost


def test_played_here_keeps_its_save(lib):
    go(lib); put(lib.upper / "common/Alpha Game/save.ini", "played here", 10); go(lib); assert shown(lib, "common/Alpha Game/save.ini") == "played here"
    put(lib.lower / "appmanifest_10.acf", acf("10", "Alpha", "Alpha Game").replace('"universe"', '"LastPlayed"\t\t"99"\n\t"universe"')); assert go(lib)[0]["10"].state == "ready" and shown(lib, "common/Alpha Game/save.ini") == "played here"


def test_removed_here_and_brought_back(lib):
    go(lib); wingames._hide(lib.upper / "appmanifest_10.acf"); wingames._hide(lib.upper / "common/Alpha Game"); wingames._hide(lib.upper / "appmanifest_20.acf")
    (lib.upper / "common/Beta").mkdir(parents=True); wingames._hide(lib.upper / "common/Beta/b.exe")
    found, _ = go(lib); assert found["10"].state == found["20"].state == "removed" and shown(lib, "common/Alpha Game/a.exe") is None
    found, _ = go(lib, elsewhere={"10"}); assert "10" not in found
    found, _ = go(lib); assert found["10"].state == "removed"                   # still the person's own wish
    found, _ = go(lib, wanted={"10", "20"}); assert found["10"].state == "ready" and shown(lib, "common/Alpha Game/a.exe") == "old a" and shown(lib, "common/Beta/b.exe") == "b" and app(lib, "20")


def test_uninstalled_in_windows(lib):
    go(lib); put(lib.upper / "common/Alpha Game/save.ini", "keep me", 10); big = put(lib.upper / "common/Alpha Game/huge.pak", b"", 10); os.truncate(big, wingames.SMALL + 1); put(lib.upper / "compatdata/10/pfx/save", "prefix")
    import shutil; shutil.rmtree(lib.lower / "common/Alpha Game"); (lib.lower / "appmanifest_10.acf").unlink()
    found, _ = go(lib); assert "10" not in found and shown(lib, "appmanifest_10.acf") is None and not big.exists()
    assert (lib.upper / "common/Alpha Game/save.ini").read_text() == "keep me" and (lib.upper / "compatdata/10/pfx/save").exists()


def test_deleted_file_comes_back_when_windows_renews_it(lib):
    go(lib); (lib.upper / "common/Alpha Game").mkdir(parents=True); wingames._hide(lib.upper / "common/Alpha Game/data"); go(lib); assert shown(lib, "common/Alpha Game/data/x.pak") is None
    put(lib.lower / "common/Alpha Game/data/x.pak", "renewed", -60); go(lib); assert shown(lib, "common/Alpha Game/data/x.pak") == "renewed"


def test_installed_from_scratch_here(lib):
    go(lib); own = lib.upper / "common/Alpha Game"; own.mkdir(parents=True)
    try: os.setxattr(own, "user.overlay.opaque", b"y")
    except OSError: pytest.skip("no attributes on this disk")
    put(own / "a.exe", "mine", 5000); put(lib.upper / "appmanifest_10.acf", acf("10", "Alpha", "Alpha Game", build="999")); found, _ = go(lib)
    assert found["10"].state == "updated" and shown(lib, "common/Alpha Game/a.exe") == "mine" and app(lib, "10").text("buildid") == "999"


# --- Steam's files ---------------------------------------------------------------------------------------------------------------------------------------------------
CONFIG = '"InstallConfigStore"\n{\n\t"Software"\n\t{\n\t\t"Valve"\n\t\t{\n\t\t\t"Steam"\n\t\t\t{\n\t\t\t\t"ConnectCache"\n\t\t\t\t{\n\t\t\t\t\t"ab12"\t\t"0102\\\\\\"x"\n\t\t\t\t}\n\t\t\t\t"CompatToolMapping"\n\t\t\t\t{\n\t\t\t\t\t"0"\n\t\t\t\t\t{\n\t\t\t\t\t\t"name"\t\t"proton-stable"\n\t\t\t\t\t\t"config"\t\t""\n\t\t\t\t\t\t"priority"\t\t"75"\n\t\t\t\t\t}\n\t\t\t\t\t"20"\n\t\t\t\t\t{\n\t\t\t\t\t\t"name"\t\t"GE-Proton11-20"\n\t\t\t\t\t\t"config"\t\t""\n\t\t\t\t\t\t"priority"\t\t"250"\n\t\t\t\t\t}\n\t\t\t\t}\n\t\t\t\t"last"   "odd  spacing"\n\t\t\t}\n\t\t}\n\t}\n}\n'


@pytest.mark.parametrize("text", [CONFIG.replace('"last"   ', '"last"\t\t'), acf("1", "x", "y"), '"a"\n{\n}\n', ""])
def test_same_after_reading_and_writing(text): assert steamfiles.parse(text).dump() == text
@pytest.mark.parametrize("text", ['"a"\n{', '}', '"a"', '{ }', '"a" "b" }'])
def test_damaged(text):
    with pytest.raises(ValueError): steamfiles.parse(text)


def test_tools(tmp_path):
    file = tmp_path / "config/config.vdf"; put(file, CONFIG); file.chmod(0o600)
    assert steamfiles.proton(tmp_path) == "proton-stable" and steamfiles.set_tools({"10": "proton-stable", "20": "proton-stable"}, {}, tmp_path) == {"10": "proton-stable"}       # what the person chose stays
    new = file.read_text(); assert '"last"   "odd  spacing"' in new and '"0102\\\\\\"x"' in new and stat.S_IMODE(file.stat().st_mode) == 0o600
    tools = steamfiles.parse(new); 
    for step in steamfiles.MAPPING: tools = tools.block(step)
    assert tools.keys() == ["0", "20", "10"] and tools.block("10").items == [["name", "proton-stable"], ["config", ""], ["priority", "250"]] and (tmp_path / "config/config.vdf.before-stipple").read_text() == CONFIG
    steamfiles.set_tools({}, {"10": "proton-stable", "20": "proton-stable"}, tmp_path); assert '"10"' not in file.read_text() and "GE-Proton11-20" in file.read_text()


def test_tools_before_steam_ever_ran(tmp_path):
    assert steamfiles.set_tools({}, {}, tmp_path) == {} and not (tmp_path / "config").exists()
    assert steamfiles.proton(tmp_path) == "proton_experimental" and steamfiles.set_tools({"10": "proton_experimental"}, {}, tmp_path); steamfiles.parse((tmp_path / "config/config.vdf").read_text())


def test_library_folders(tmp_path):
    root = tmp_path / "Steam"; ours = str(tmp_path / "ours") + "/"; (tmp_path / "ours/one").mkdir(parents=True)
    assert steamfiles.set_libraries(ours, {ours + "one": ("Windows", {"10": 5})}, root)                    # first start: Steam's own folder is number 0
    got = steamfiles.libraries(root); assert [l.text("path") for l in got] == [str(root), ours + "one"] and got[1].block("apps").items == [["10", "5"]] and len(got[1].text("contentid")) >= 18
    assert steamfiles.parse((tmp_path / "ours/one/libraryfolder.vdf").read_text()).block("libraryfolder").text("contentid") == got[1].text("contentid")
    assert not steamfiles.set_libraries(ours, {ours + "one": ("Windows", {"10": 5})}, root)                # nothing new, nothing written
    old = '"libraryfolders"\n{\n\t"contentstatsid"\t\t"-7"\n\t"0"\n\t{\n\t\t"path"\t\t"/s"\n\t\t"apps"\n\t\t{\n\t\t\t"5"\t\t"6"\n\t\t}\n\t}\n\t"1"\n\t{\n\t\t"path"\t\t"%sgone"\n\t}\n\t"2"\n\t{\n\t\t"path"\t\t"/mnt/x"\n\t}\n}\n' % ours
    for d in ("config", "steamapps"): put(root / d / "libraryfolders.vdf", old)
    assert steamfiles.set_libraries(ours, {}, root); after = steamfiles.parse((root / "steamapps/libraryfolders.vdf").read_text()).block("libraryfolders")
    assert after.keys() == ["contentstatsid", "0", "1"] and [l.text("path") for l in steamfiles.libraries(root)] == ["/s", "/mnt/x"] and after.block("0").block("apps").items == [["5", "6"]]


def _bin(d, names=None):
    out = b""
    for k, v in d.items():
        key = struct.pack("<I", names.index(k)) if names is not None else k.encode() + b"\0"
        out += b"\0" + key + _bin(v, names) + b"\x08" if isinstance(v, dict) else b"\2" + key + struct.pack("<I", v) if isinstance(v, int) else b"\1" + key + v.encode() + b"\0"
    return out


INFO = {570: {"appinfo": {"appid": 570, "common": {"name": "Dota 2", "type": "game", "oslist": "windows,macos,linux"}}}, 80: {"appinfo": {"appid": 80, "common": {"name": "SDK", "type": "Tool", "oslist": "windows"}}}, 99: {"appinfo": {"appid": 99}}}
NAMES = ["appinfo", "appid", "common", "name", "type", "oslist"]


@pytest.mark.parametrize("magic", [0x07564427, 0x07564428, 0x07564429, 0x0756442A])
def test_what_steam_knows(tmp_path, magic):
    names = NAMES if magic >= 0x07564429 else None; table = b"\0".join(n.encode() for n in NAMES) + b"\0"
    if magic == 0x0756442A:
        for appid, info in INFO.items():
            blob = bytes(20) + _bin(info, names) + b"\x08"; extra = bytes(61); index = struct.pack("<4I", appid, 0, len(blob), len(extra)) + extra; shard = steamfiles._shard(appid)
            put(tmp_path / f"appinfo/appinfo_{shard:02x}.vdf", struct.pack("<11I", magic, 1, shard, 256, 1, len(index), len(NAMES), len(table), len(blob), 0, 0) + index + table + blob)
    else:
        body = b""
        for appid, info in INFO.items(): rest = struct.pack("<IIQ", 2, 1, 0) + bytes(20) + struct.pack("<I", 7) + (bytes(20) if magic >= 0x07564428 else b"") + _bin(info, names) + b"\x08"; body += struct.pack("<II", appid, len(rest)) + rest
        body += struct.pack("<I", 0); head = struct.pack("<II", magic, 1) + (struct.pack("<q", 16 + len(body)) if names else b""); put(tmp_path / "appinfo.vdf", head + body + (struct.pack("<I", len(NAMES)) + table if names else b""))
    assert steamfiles.facts(tmp_path, {"570", "80", "99", "12345"}) == {"570": ("game", frozenset({"windows", "macos", "linux"})), "80": ("tool", frozenset({"windows"}))}


def test_no_app_list(tmp_path): assert steamfiles.facts(tmp_path, {"570"}) == {}; put(tmp_path / "appinfo.vdf", b"nonsense, not a list of apps"); assert steamfiles.facts(tmp_path, {"570"}) == {}


# --- everything together, with a stand-in for the helper --------------------------------------------------------------------------------------------------------------
@pytest.fixture
def pc(lib, tmp_path, monkeypatch):
    home = tmp_path / "home"; asked = []; (home / ".local/share/Steam/config").mkdir(parents=True); put(home / ".local/share/Steam/config/config.vdf", CONFIG)
    def helper(*argv, stdin=""):
        asked.append(argv)
        return json.dumps({"drives": [{"part": "p1", "name": "Windows", "size": 9, "bitlocker": False, "state": "open", "folder": ""}], "libraries": [{"id": lib.ident, "drive": "Windows", "path": "x", "apps": str(lib.lower), "cache": ""}]}) if argv[0] == "attach" else ""
    monkeypatch.setattr(wingames, "_helper", helper); monkeypatch.setattr(steamfiles, "running", lambda: 0); helper.asked = asked; helper.root = home / ".local/share/Steam"
    return helper


def test_connect(pc, lib):
    got = wingames.connect(); assert [g["name"] for g in got["games"]] == ["Alpha", "Beta", "Gamma"] and not got["waiting"] and [a[0] for a in pc.asked] == ["attach", "join", "done"]
    libs = steamfiles.libraries(pc.root); assert libs[1].text("path") == str(wingames.base() / lib.ident) and libs[1].text("label") == "Windows" and libs[1].block("apps").keys() == ["10", "20", "30"]
    assert got["tools"] == {"10": "proton-stable", "30": "proton-stable"}       # 20 has the person's own choice already
    again = wingames.connect(); assert again["tools"] == got["tools"]
    wingames.switch(False); assert len(steamfiles.libraries(pc.root)) == 1 and '"10"' not in (pc.root / "config/config.vdf").read_text() and pc.asked[-1] == ("detach",) and not wingames.is_on() and wingames.login() == {}
    wingames.forget(); assert not wingames.base().exists()


def test_connect_while_steam_runs(pc, lib, monkeypatch):
    monkeypatch.setattr(steamfiles, "running", lambda: 77); before = (pc.root / "config/config.vdf").read_text(); got = wingames.connect()
    assert got["waiting"] and got["seen"] == 3 and (pc.root / "config/config.vdf").read_text() == before and [a[0] for a in pc.asked] == ["attach", "done"] and not lib.place.exists()


def test_the_same_game_here_and_there(pc, lib):
    put(pc.root / "steamapps/appmanifest_30.acf", acf("30", "Gamma", "Gamma")); assert [g["appid"] for g in wingames.connect()["games"]] == ["10", "20"]


# --- looking for Steam ------------------------------------------------------------------------------------------------------------------------------------------------------
def test_finds_every_steam_folder(tmp_path):
    c, d = tmp_path / "c", tmp_path / "d"; put(c / "Program Files (x86)/Steam/SteamApps/appmanifest_1.acf", "x"); put(c / "Windows/Steam/steamapps/appmanifest_1.acf", "x"); put(c / "Games/Empty/steamapps/readme.txt", "x")
    put(d / "SteamLibrary/steamapps/appmanifest_2.acf", "x"); put(d / "Spiele/PC/Neu/Steam/steamapps/appmanifest_3.acf", "x"); put(d / "elsewhere/steamapps/appmanifest_4.acf", "x"); (d / "link").symlink_to(d / "elsewhere")
    put(c / "Program Files (x86)/Steam/config/libraryfolders.vdf", '"libraryfolders"\n{\n\t"0"\n\t{\n\t\t"path"\t\t"C:\\\\Program Files (x86)\\\\Steam"\n\t}\n\t"1"\n\t{\n\t\t"path"\t\t"E:\\\\spiele\\\\pc\\\\neu\\\\steam"\n\t}\n\t"2"\n\t{\n\t\t"path"\t\t"E:\\\\..\\\\..\\\\etc"\n\t}\n}\n')
    assert sorted((b.name, str(p.relative_to(b))) for b, p in drives.steam_folders([c, d])) == [("c", "Program Files (x86)/Steam/SteamApps"), ("d", "Spiele/PC/Neu/Steam/steamapps"), ("d", "SteamLibrary/steamapps"), ("d", "elsewhere/steamapps")]


def test_partitions(monkeypatch):
    part = lambda n, fs, **k: {"path": f"/dev/{n}", "type": "part", "fstype": fs, "partuuid": f"AAAAAAAA-0000-0000-0000-00000000000{n[-1]}", "label": k.pop("label", None), "size": k.pop("size", 1 << 40), "children": k.pop("children", None)}
    tree = {"blockdevices": [{"path": "/dev/sda", "type": "disk", "rm": False, "tran": "sata", "children": [part("sda1", "vfat"), part("sda3", "ntfs", label="OS"), part("sda4", "BitLocker", children=[{"path": "/dev/mapper/x", "type": "crypt", "fstype": "ntfs", "label": "D"}]), part("sda5", "ntfs", size=1 << 20)]},
                             {"path": "/dev/sdb", "type": "disk", "rm": True, "tran": "usb", "children": [part("sdb1", "ntfs")]}, {"path": "/dev/sdc", "type": "disk", "rm": False, "tran": "usb", "children": [part("sdc1", "ntfs")]}]}
    monkeypatch.setattr(drives, "run", lambda *a, **k: (0, json.dumps(tree))); assert [(p["path"], p["label"], p["locked"], p["inner"]) for p in drives.partitions()] == [("/dev/sda3", "OS", False, ""), ("/dev/sda4", "D", True, "/dev/mapper/x")]


@pytest.mark.parametrize("key, sent", [("123456 123456 123456 123456 123456 123456 123456 123456", "123456-" * 7 + "123456"), ("123456" * 8, "123456-" * 7 + "123456"), ("my own word", "my own word"), ("", "none")])
def test_recovery_key(monkeypatch, key, sent):
    got = {}; monkeypatch.setattr(drives, "run", lambda *a, stdin="": (got.update(argv=a, stdin=stdin), (2, ""))[1])
    assert drives.unlock({"part": "abcdef12-0", "path": "/dev/x", "inner": ""}, key) == ("wrong key" if key else "locked") and got["stdin"] == sent + "\n" and "--readonly" in got["argv"] and sent not in got["argv"]


@pytest.mark.parametrize("argv", [[], ["join"], ["join", "../../etc"], ["part", "x"], ["rm"], ["join", "aaaaaaaa-bbbbbbbb", "x"]])
def test_helper_refuses(argv, capsys, monkeypatch): monkeypatch.setenv("PKEXEC_UID", "1000"); monkeypatch.setattr(os, "chdir", lambda p: None); assert drives.main(argv) == 64
