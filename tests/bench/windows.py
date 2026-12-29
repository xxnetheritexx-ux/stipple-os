#!/usr/bin/python3
"""Test bench only: real Windows programs through the real Proton, with and without the sandbox. Run inside the bench as the test user."""
import os
import pathlib
import shutil
import socket
import sys
import threading
import time

sys.dont_write_bytecode = True
sys.path.insert(0, "/src/system_files/usr/lib/stipple")
from stipple import entries, windows, winfile

SAMPLES = pathlib.Path("/src/tests/unit/samples")
home = pathlib.Path.home()
bad = 0


def check(what, got, want):
    global bad
    ok = got == want
    bad += not ok
    print(("ok   " if ok else "FAIL ") + what + ("" if ok else f"\n     got  {got}\n     want {want}"), flush=True)


def told(app, name):
    path = app.prefix / f"drive_c/{name}.txt"
    return dict(line.split("=") for line in path.read_text().split()) if path.is_file() else {"nothing": app.log.read_text()[-1500:]}


for d in ("Documents", "Downloads", ".ssh"): (home / d).mkdir(exist_ok=True)
(home / "Documents/secret.txt").write_text("private"); (home / ".ssh/id_test").write_text("key"); (home / "Documents/new.txt").unlink(missing_ok=True)
if "keep" not in sys.argv:
    for old in windows.apps(): windows.forget(old)
server = socket.create_server(("127.0.0.1", 0)); port = str(server.getsockname()[1])
parts = sys.argv[1:] or ["install", "box", "both", "open", "msi"]

t = time.time(); said = []
windows.prepare(lambda text, size=None: said.append(text or size))
print(f"     ready after {time.time() - t:.1f} s {said}")

if "install" in parts:
    down = home / "Downloads/PaperBoat-Setup-2.4.1.exe"; shutil.copy(SAMPLES / down.name, down)
    info = winfile.inspect(down)
    app = windows.create(info, protected=True)
    t = time.time(); said = []
    got = windows.launch(app, down, "exe", ["/S"], say=lambda text, size=None: said.append(text))
    print(f"     installed in {time.time() - t:.1f} s, code {got.code} {said}")
    check("installer finds its way into the Start menu", [p.name for p in windows.settle(app)], ["Paper Boat", "Paper Boat (safe mode)"])
    check("entries", sorted(p.name for p in entries.folder().glob("stipple-windows*")), ["stipple-windows-paper-boat-paper-boat-safe-mode.desktop", "stipple-windows-paper-boat.desktop"])
    for p in app.programs: windows.launch(app, app.path(p), "exe", __import__("shlex").split(p.arguments))
    check("installed programs run", (app.prefix / "drive_c/ran.txt").read_text(), 'plain|\nplain|--safe "two words"\n')
    windows.forget(app)
    check("removed", (app.room.exists(), list(entries.folder().glob("stipple-windows*"))), (False, []))

if "box" in parts:
    place = home / "Games/Probe"; place.mkdir(parents=True, exist_ok=True); shutil.copy("/tmp/probe.exe", place / "probe.exe"); exe = place / "probe.exe"
    info = winfile.inspect(exe)
    app = windows.create(info, protected=True, online=False)
    windows.launch(app, exe, "exe", ["a", "0", port], writes=True)
    check("protected, offline", told(app, "a"), {"secret": "no", "change": "no", "keys": "no", "system": "yes", "beside": "yes", "net": "no", "together": "no"})
    app.online = True
    windows.launch(app, exe, "exe", ["b", "0", port])
    check("protected, online, read-only folder", told(app, "b"), {"secret": "no", "change": "no", "keys": "no", "system": "yes", "beside": "no", "net": "yes", "together": "no"})
    app.files = True
    windows.launch(app, exe, "exe", ["c", "0", port])
    check("protected, may use my files", told(app, "c"), {"secret": "yes", "change": "yes", "keys": "no", "system": "yes", "beside": "no", "net": "yes", "together": "no"})
    app.protected = False; (home / "Documents/new.txt").unlink(missing_ok=True)
    windows.launch(app, exe, "exe", ["d", "0", port])
    check("not protected", told(app, "d"), {"secret": "yes", "change": "yes", "keys": "yes", "system": "yes", "beside": "yes", "net": "yes", "together": "no"})

if "both" in parts:
    for protected in (True, False):
        place = home / "Games/Probe"; place.mkdir(parents=True, exist_ok=True); shutil.copy("/tmp/probe.exe", place / "probe.exe"); exe = place / "probe.exe"
        app = windows.create(winfile.inspect(exe), protected=protected)
        t = time.time()
        first = threading.Thread(target=windows.launch, args=(app, exe, "exe", ["one", "12"])); first.start()
        while not (app.prefix / "drive_c/one.txt").is_file() and time.time() - t < 30: time.sleep(0.2)
        check(f"running is noticed (protected={protected})", windows.running(app), True)
        windows.launch(app, exe, "exe", ["two"])
        check("a second program joins the first", told(app, "two").get("together"), "yes")
        check("the first one still runs", windows.running(app), True)
        windows.stop(app); first.join(20)
        check("stop ends it", (first.is_alive(), windows.running(app)), (False, False))

if "msi" in parts:
    app = windows.create(winfile.inspect(SAMPLES / "Boat Tools.msi"), protected=True)
    windows.launch(app, SAMPLES / "Boat Tools.msi", "msi", ["/qn"])
    check("an .msi without shortcuts", [p.exe for p in windows.settle(app)], ["drive_c/Program Files (x86)/Boat Tools/noinfo.exe"])
    windows.launch(app, SAMPLES / "hello.bat", "bat")
    check("a .bat", (app.prefix / "drive_c/ran-bat.txt").is_file(), True)
    windows.launch(app, app.prefix, "fix", ["win81"])
    check("winetricks", "win81" in (app.prefix / "winetricks.log").read_text() if (app.prefix / "winetricks.log").is_file() else app.log.read_text()[-600:], True)

if "keep" not in sys.argv:
    for app in windows.apps(): windows.forget(app)
print("all good" if not bad else f"{bad} failed")
sys.exit(bool(bad))
