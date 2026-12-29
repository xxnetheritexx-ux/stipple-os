"""The security centre on made-up computers."""
import json
import os
import pathlib
import shutil
import threading
import time

import pytest

from stipple import anticheat, guard, shield

NOW = time.time(); DAY = 86400


def answers(monkeypatch, **said):
    """What the system's tools say. key: tool, or tool_firstword. value: text or (code, text)"""
    asked = []
    def run(argv, limit=25):
        asked.append(argv)
        for key in (f"{argv[0]}_{argv[1]}_{argv[-1]}".replace("-", "_").replace(".", "_") if len(argv) > 1 else argv[0], f"{argv[0]}_{argv[1]}".replace("-", "_") if len(argv) > 1 else "", argv[0].replace("-", "_")):
            if key in said: return said[key] if isinstance(said[key], tuple) else (0, said[key])
        return 1, ""
    monkeypatch.setattr(shield, "_run", run)
    return asked


def deployments(*items): return json.dumps({"deployments": [{"version": v, "timestamp": int(NOW - age * DAY), "booted": "b" in f, "staged": "s" in f} for v, age, f in items]})


@pytest.mark.parametrize("items, mark, words, do, back", [
    ([("45.3", 1, "b"), ("45.2", 8, "")], "good", "yesterday", "update", "45.2"),
    ([("45.4", 0, "s"), ("45.3", 1, "b"), ("45.2", 8, "")], "warn", "next restart", "restart", "45.2"),
    ([("45.3", 50, "b")], "warn", "online often enough", "update", None),
    ([("45.2", 8, ""), ("45.3", 1, "b")], "warn", "go back", "restart", None),
    ([], "none", "does not update", "", None)])
def test_updates(monkeypatch, items, mark, words, do, back):
    answers(monkeypatch, rpm_ostree=deployments(*items) if items else (1, "error: This system was not booted via libostree."))
    all_ = shield.versions(); row = shield.updates(all_)
    assert (row.mark, row.do) == (mark, do) and words in row.note
    assert (shield.before(all_).name if shield.before(all_) else None) == back


def test_days(): assert [shield.day(NOW - n * DAY, NOW) for n in (0, 1, 5)] == ["today", "yesterday", "5 days ago"] and shield.day(1_600_000_000, NOW) == "13 September 2020"


def test_progress():
    line = json.dumps({"time": "x", "level": "INFO", "msg": "Updating", "module": "system", "status": "running", "title": "System", "description": "Bootc", "progress": 0, "total": 4, "step_progress": 40.0, "overall": 10.0})
    assert shield.progress(line) == ("The system", 0.1)
    assert [shield.progress(x) for x in ("Starting service", '{"msg": "Waiting"}', "[1]", '{"msg": "Updating", "title": "Flatpak", "overall": "?"}')] == [None, None, None, ("Your apps", 0.0)]


def test_network(monkeypatch):
    asked = answers(monkeypatch, nmcli="aaa:bridge:virbr0\nbbb:802-11-wireless:Fritz\\:Box 7590 \\\\o/\n", nmcli___get_values="FedoraWorkstation\n")
    net = shield.network(); assert (net.name, net.ident, net.home) == ("Fritz:Box 7590 \\o/", "bbb", True)
    assert ["nmcli", "--get-values", "connection.zone", "connection", "show", "bbb"] in asked


def test_home_network(monkeypatch):
    asked = answers(monkeypatch, nmcli=""); shield.set_home(shield.Network("Home", "bbb"), True); shield.set_home(shield.Network("Home", "bbb"), False)
    assert [a[-1] for a in asked] == ["FedoraWorkstation", ""]
    answers(monkeypatch, nmcli=(4, "Error: Failed to modify connection: Insufficient privileges"))
    with pytest.raises(shield.Trouble, match="password"): shield.set_home(shield.Network("Home", "bbb"), True)


def test_firewall_and_login(monkeypatch):
    answers(monkeypatch, systemctl="active\n"); assert shield.firewall(shield.Network("x", "y")).mark == "good" and "home" in shield.firewall(shield.Network("x", "y", True)).note and shield.remote().do == "remote"
    answers(monkeypatch, systemctl=(3, "inactive\n")); assert shield.firewall(shield.Network()).do == "firewall" and shield.remote() is None


@pytest.mark.parametrize("age, fresh, mark, do", [(1, True, "good", ""), (20, True, "warn", ""), (None, True, "warn", ""), (None, False, "bad", "freshclam"), (1, False, "bad", "freshclam")])
def test_virus_list(monkeypatch, tmp_path, age, fresh, mark, do):
    monkeypatch.setattr(guard, "VIRUS_DB", tmp_path); answers(monkeypatch, systemctl="active" if fresh else (3, "inactive"))
    if age is not None: (tmp_path / "daily.cld").write_bytes(("ClamAV-VDB:" + time.strftime("%d %b %Y %H-%M +0000", time.gmtime(NOW - age * DAY)) + ":27000:2000000:90:x:y:z:1").ljust(512).encode())
    row = shield.viruses(); assert (row.mark, row.do) == (mark, do)


@pytest.mark.parametrize("c, mark, do", [
    (dict(secure_boot=True, key="enrolled"), "good", ""), (dict(key="missing"), "warn", "key"), (dict(key="unknown"), "warn", "key"), (dict(key="pending"), "warn", "restart"), (dict(key="enrolled"), "warn", "bios"),
    (dict(key="enrolled", lockdown=True), "bad", "fortnite"), (dict(uefi=False), "none", "")])
def test_secure_start(c, mark, do): row = shield.start(anticheat.Computer(**c)); assert (row.mark, row.do) == (mark, do)


@pytest.mark.parametrize("tree, result", [
    ([{"name": "sda", "type": "disk", "mountpoints": [None], "children": [{"name": "sda1", "type": "part", "mountpoints": ["/boot"]}, {"name": "sda2", "type": "part", "mountpoints": [None], "children": [{"name": "luks", "type": "crypt", "mountpoints": ["/var", "/sysroot"]}]}]}], True),
    ([{"name": "sda", "type": "disk", "mountpoints": [None], "children": [{"name": "sda2", "type": "part", "mountpoints": ["/var/home", "/sysroot"]}]}], False), ([], None)])
def test_encryption(monkeypatch, tree, result): answers(monkeypatch, lsblk=json.dumps({"blockdevices": tree})); assert shield.encrypted() is result


@pytest.mark.parametrize("said, mark, words", [({"Autolock": "true", "Timeout": "1"}, "good", "after 1 minute without"), ({"Autolock": "true", "Timeout": "10"}, "good", "after 10 minutes"), ({"Autolock": "false"}, "warn", "never")])
def test_screen(monkeypatch, said, mark, words):
    monkeypatch.setattr(shield, "_run", lambda argv, limit=25: (0, said.get(argv[6], argv[8]))); row = shield.screen(); assert row.mark == mark and words in row.note


# --- looking through a folder ---------------------------------------------------------------------------------------------
EICAR = "X5O!P%@AP[4\\PZX54(P^)7CC)7}$" + "EICAR-STANDARD-ANTIVIRUS-TEST-FILE!$H+H*"


@pytest.fixture
def downloads(tmp_path, monkeypatch):
    """A folder with one harmful file, and the real scanner with a list that only knows that one."""
    import hashlib
    place, lists, tools = tmp_path / "Downloads", tmp_path / "lists", tmp_path / "bin"
    for p in (place / "sub/ünder", place / "steamapps/common", lists, tools): p.mkdir(parents=True)
    (place / "a.txt").write_text("fine"); (place / "sub/ünder/b: c.bin").write_bytes(os.urandom(2000)); (place / "steamapps/common/game.bin").write_text("skipped"); (place / "empty").write_text(""); (place / "link").symlink_to("/etc/passwd")
    (place / "sub/bad: one.com").write_text(EICAR); (lists / "test.hdb").write_text(f"{hashlib.md5(EICAR.encode()).hexdigest()}:{len(EICAR)}:Test.Virus-1\n")
    real = "/usr/bin/clamscan"
    if not os.path.exists(real): pytest.skip("no ClamAV here")
    (tools / "clamscan").write_text(f'#!/bin/sh\nexec {real} -d {lists} "$@"\n'); (tools / "clamscan").chmod(0o755)
    monkeypatch.setenv("PATH", f"{tools}:{os.environ['PATH']}"); monkeypatch.setattr(guard, "VIRUS_DB", lists)
    return place


def test_scan(downloads):
    said = []; hits = shield.scan(downloads, lambda *a: said.append(a), threading.Event())
    assert [(h["name"], h["threat"]) for h in hits] == [("bad: one.com", "Test.Virus-1.UNOFFICIAL")] and hits[0]["path"].endswith("/sub/bad: one.com")
    assert said[0][:2] == (0, 3) and said[-1][:2] == (3, 3)


def test_scan_stops(downloads):
    for i in range(3000): (downloads / f"f{i}").write_bytes(os.urandom(3000))
    stop = threading.Event(); begun = time.time()
    shield.scan(downloads, lambda done, all_, name: done > 5 and stop.set(), stop); assert stop.is_set() and time.time() - begun < 8


def test_scan_without_a_list(tmp_path, monkeypatch):
    monkeypatch.setattr(guard, "VIRUS_DB", tmp_path)
    with pytest.raises(shield.Trouble, match="still being downloaded"): shield.scan(tmp_path, print, threading.Event())
