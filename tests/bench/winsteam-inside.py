"""Test bench only: the person's side, inside the virtual PC."""
import json
import os
import pathlib
import subprocess
import sys
import time

sys.path.insert(0, "/usr/lib/stipple")
from stipple import steamfiles, wingames

KEY, WHAT = os.environ.get("KEY", ""), os.environ.get("WHAT", "first")
bad = 0


def check(what, ok, more=""):
    global bad
    bad += not ok; print("ok  " if ok else "FAIL", what, more if not ok else "", flush=True)


def sha(p): return subprocess.run(["sha256sum", p], capture_output=True, text=True).stdout.split()[0]


if WHAT == "gone": wingames.switch(False); check("one person off", True); sys.exit()
if WHAT == "next":
    r = wingames.login(); games = {g["name"]: g["state"] for g in r["games"]}; check("games now", games == {"Größe & Co: Ünïcode": "ready", "Moon Racer": "ready", "Third One": "ready"}, games)
    c = next(pathlib.Path(l.text("path")) for l in steamfiles.libraries() if l.text("label") == "Windows") / "steamapps"; racer = c / "common/Moon Racer"
    check("Windows' update arrived", racer.joinpath("Game.exe").read_bytes()[:6] == b"newnew" and racer.joinpath("bin/engine.dll").stat().st_size == 4000 and "width=2560" in racer.joinpath("settings.ini").read_text(), os.listdir(racer))
    check("my own settings file is kept aside", [p.read_text() for p in c.parent.glob("older/*/**/settings.ini")] == ["[video]\nwidth=3840\n"], list(c.parent.glob("older/**/*")))
    check("my saves stayed", (c / "compatdata/1001/pfx/dosdevices/c:").is_symlink()); check("the one gone in Windows", not (c / "common/PaperBoats").exists() and not (c / "appmanifest_1002.acf").exists())
    check("the new one is news", "Third One" in [g["name"] for g in wingames.news()[0]], wingames.report().get("fresh")); check("told once", wingames.news()[0] == []); print("ALL GOOD" if not bad else f"{bad} BAD"); sys.exit(bool(bad))
begun = time.time(); r = wingames.login(); print(f"login took {time.time() - begun:.1f} s"); print(json.dumps(r, ensure_ascii=False)[:1500])
check("games", [g["name"] for g in r["games"]] == ["Größe & Co: Ünïcode", "Moon Racer", "Paper Boats"], r["games"])
if WHAT == "other":
    check("no drive for people who are no administrators", all(not d["folder"] for d in r["drives"]) and not os.path.exists("/run/media/other"), r["drives"]); print("ALL GOOD" if not bad else f"{bad} BAD"); sys.exit(bool(bad))
check("drives", [(d["name"], d["state"], d["bitlocker"]) for d in r["drives"]] == [("Windows", "open", False), ("Games", "open", False), ("Drive H", "locked", True)], r["drives"])
libs = {l.text("label"): pathlib.Path(l.text("path")) for l in steamfiles.libraries()}; c, d = libs["Windows"] / "steamapps", libs["Games"] / "steamapps"
if WHAT == "first":
  check("read", (c / "common/Moon Racer/settings.ini").read_text().startswith("[video]") and (c / "workshop/content/1001/5/mod.txt").read_text() == "a mod")
  check("compressed files", (d / "common/Größe & Co/squeezed/text.txt").read_text().count("again") == 40000)
  check("belongs to me", all(os.stat(p).st_uid == os.stat(p).st_gid == 1000 for p in (c, c / "common/Moon Racer/Game.exe")))
  check("hidden parts", not any((c / n).exists() for n in ("downloading", "libraryfolders.vdf", "appmanifest_228980.acf")))
  app = steamfiles.parse((c / "appmanifest_1002.acf").read_text()).block("AppState"); check("marked for Proton", app.block("MountedConfig").text("platform_override_source") == "windows" and r["tools"] == {"1002": "proton_experimental"}, r["tools"])
  check("cover", r["games"][1]["cover"].endswith("1001.jpg") and os.path.getsize(r["games"][1]["cover"]) > 1000)
  (c / "common/Moon Racer/settings.ini").write_text("[video]\nwidth=3840\n"); (c / "common/Moon Racer/bin/engine.dll").unlink(); (c / "compatdata/1001/pfx/dosdevices").mkdir(parents=True); (c / "compatdata/1001/pfx/dosdevices/c:").symlink_to("../drive_c")
  (c / "downloading").mkdir(); (c / "downloading/new.pak").write_bytes(b"n" * 100000); os.rename(c / "downloading/new.pak", c / "common/Moon Racer/data/Level 1.pak"); check("a Steam update lands", (c / "common/Moon Racer/data/Level 1.pak").stat().st_size == 100000)
  drive = pathlib.Path(r["drives"][0]["folder"]); check("drive in Files", (drive / "Users/Me/Documents/private.txt").read_text() == "a secret" and str(drive) == "/run/media/tester/Windows", drive)
  for name, place in (("drive", drive / "x"), ("drive's game", drive / "Program Files (x86)/Steam/steamapps/common/Moon Racer/settings.ini")):
    try: place.write_text("x"); check(f"{name} is read-only", False)
    except OSError as e: check(f"{name} is read-only", e.errno == 30, e)
  check("Windows' own copy untouched", (drive / "Program Files (x86)/Steam/steamapps/common/Moon Racer/settings.ini").read_text() == "[video]\nwidth=1920\n")
  check("nothing left open", not any(l.split()[4].startswith("/run/stipple") for l in open("/proc/self/mountinfo")))
  begun = time.time(); again = wingames.connect(); print(f"second time took {time.time() - begun:.1f} s"); check("again", [g["state"] for g in again["games"]] == ["ready"] * 3 and (c / "common/Moon Racer/settings.ini").read_text() == "[video]\nwidth=3840\n" and not (c / "common/Moon Racer/bin/engine.dll").exists())
if WHAT == "back":
  (c / "appmanifest_1002.acf").unlink(); subprocess.run(["rm", "-r", c / "common/PaperBoats"], check=True); got = wingames.connect(); check("uninstalled here", {g["name"]: g["state"] for g in got["games"]}["Paper Boats"] == "removed" and got["tools"] == {} and not (c / "common/PaperBoats").exists(), got["games"])
  got = wingames.connect(wanted={"1002"}); check("brought back", {g["name"]: g["state"] for g in got["games"]}["Paper Boats"] == "ready" and (c / "common/PaperBoats/Game.exe").stat().st_size == 4000 and got["tools"], got["games"])
if WHAT == "locked":
    part = "cccccccc-0000-4000-8000-000000000003"
    check("wrong key", wingames.connect({part: "111111 " * 8})["drives"][2]["state"] == "wrong key"); begun = time.time(); got = wingames.connect({part: KEY}); print(f"unlocking took {time.time() - begun:.1f} s"); check("BitLocker", got["drives"][2]["state"] == "open", got["drives"][2])
    check("its game", "Locked Racer" in [g["name"] for g in got["games"]], got["games"]); check("readable", any((pathlib.Path(l.text("path")) / "steamapps/common/Locked Racer/Game.exe").exists() for l in steamfiles.libraries()))
    os.sync(); again = wingames.connect(); check("stays open without the key", again["drives"][2]["state"] == "open" and len(again["games"]) == 4, again["drives"][2]); wingames.switch(False); check("locked again", not [n for n in os.listdir("/dev/mapper") if n.startswith("stipple")], os.listdir("/dev/mapper")); wingames.switch(True)
    check("with the password too", wingames.connect({part: "anaconda"})["drives"][2]["state"] == "open")
if WHAT == "off":
  with open(c / "common/Moon Racer/settings.ini") as held:
      try: wingames.switch(False); check("says no while a game runs", False)
      except wingames.Trouble as e: check("says no while a game runs", "still running" in str(e), e)
  wingames.switch(False); check("off", not os.path.ismount(c) and len(steamfiles.libraries()) == 1 and not any("ntfs" in l for l in open("/proc/self/mountinfo")), [l for l in open("/proc/self/mountinfo") if "ntfs" in l]); check("the drive is locked again", not [n for n in os.listdir("/dev/mapper") if n.startswith("stipple")])
if WHAT == "tricks":
    H = "/usr/libexec/stipple/windows-games"; run = lambda *a, **k: subprocess.run(["pkexec", H, *a], input=k.get("text", ""), capture_output=True, text=True); mine = c.parent; mounts = lambda: open("/proc/self/mountinfo").read()
    for a in (["join", "../../../etc"], ["join", ""], ["join", "/etc"], ["join"], ["join", "zzzzzzzz-zzzzzzzz"], ["part", ".."], ["boo"], []): p = run(*a); check(f"refuses {a}", p.returncode not in (0, 1) and "Traceback" not in p.stderr, (p.returncode, p.stderr[-200:]))
    for t in ("[]", "{", '{"keys": 5}', '{"keys": {"x": ["y"]}}'): p = run("attach", text=t); check(f"survives {t}", "Traceback" not in p.stderr, p.stderr[-300:])
    check("setup", run("attach", text="{}").returncode == 0 and run("part", mine.name).returncode == 0, run("part", mine.name).stderr); before = os.stat("/etc").st_dev
    os.rename(mine / "steamapps", mine / "was"); (mine / "steamapps").symlink_to("/etc"); p = run("join", mine.name); check("no mount over /etc", p.returncode != 0 and os.stat("/etc").st_dev == before, (p.returncode, p.stderr)); (mine / "steamapps").unlink(); os.rename(mine / "was", mine / "steamapps")
    os.rename(mine / "changes", mine / "was"); (mine / "changes").symlink_to("/etc"); p = run("join", mine.name); check("no writing layer in /etc", p.returncode != 0 and f"{mine}/steamapps " not in mounts(), (p.returncode, p.stderr)); (mine / "changes").unlink(); os.rename(mine / "was", mine / "changes")
    os.rename(mine, mine.with_name("was")); mine.symlink_to("/root"); p = run("join", mine.name); check("no folder of somebody else", p.returncode != 0, (p.returncode, p.stderr)); mine.unlink(); os.rename(mine.with_name("was"), mine)
    p = run("join", mine.name); check("and works again", p.returncode == 0 and (c / "common/Moon Racer/settings.ini").exists(), (p.returncode, p.stderr)); check("closes", run("done").returncode == 0)
print("ALL GOOD" if not bad else f"{bad} BAD"); sys.exit(bool(bad))
