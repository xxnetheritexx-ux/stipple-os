#!/usr/bin/python3
"""Test bench only: keeps and installs real Linux packages.   linux.py appimage|archive|deb|rpm|names   (as tester, see linux.sh)"""
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile
import time

sys.dont_write_bytecode = True
sys.path.insert(0, "/src/system_files/usr/lib/stipple")
from stipple import distro, entries, linuxapps, linuxfile

F = pathlib.Path("/tmp/linux")
bad = 0


def ok(what: str, good, more="") -> None:
    global bad
    bad += not good
    print(f"{'PASS' if good else 'FAIL'}  {what}{f'  ({more})' if more and not good else ''}", flush=True)


def say(text, size=None):
    if text: print(f"      … {text}", flush=True)


def look(name: str):
    room = pathlib.Path(tempfile.mkdtemp())
    return linuxfile.inspect(next(F.glob(name)), room), room


def entry(ident): return linuxfile.desktop_entry((entries.folder() / f"{ident}.desktop").read_text())


def appimage():
    info, room = look("nvim*")
    app = linuxapps.keep(info, room)
    e = entry(app.shown[0])
    ok("AppImage kept", app.program.is_file() and os.access(app.program, os.X_OK) and e["Name"] == "Neovim", e)
    ok("it has its icon", pathlib.Path(e["Icon"]).is_file(), e["Icon"])
    ok("it runs in a terminal, because it has no window", e["Exec"] == f"stipple install run {app.slug}" and "konsole" in linuxapps.in_terminal(linuxapps.command(app), "x")[0], e["Exec"])
    run = subprocess.run([*linuxapps.command(app), "--version"], capture_output=True, text=True, timeout=30, env={**os.environ, "APPIMAGE_EXTRACT_AND_RUN": "1"})
    ok("it starts", run.stdout.startswith("NVIM v"), run.stderr[-300:])
    app.protected = True; app.save(); linuxapps.publish(app)
    run = subprocess.run([*linuxapps.command(app), "--headless", "-c", "lua io.write(vim.fn.getcwd(), ' ', tostring(vim.uv.fs_stat(vim.env.HOME .. '/Downloads')))", "-c", "qa"], capture_output=True, text=True, timeout=30)
    ok("protected, it starts and cannot see my files", run.returncode == 0 and "nil" in run.stdout + run.stderr, run.stdout + run.stderr[-300:])
    again = linuxapps.similar(info)
    ok("a newer file replaces it", again and again.slug == app.slug and linuxapps.keep(info, room, old=again).protected, again)
    linuxapps.forget(app)
    ok("removed without leftovers", not app.room.exists() and not (entries.folder() / f"{app.shown[0]}.desktop").exists())


def gui():
    info, room = look("LocalSend*.AppImage")
    app = linuxapps.keep(info, room)
    e = entry(app.shown[0])
    ok("AppImage with a window starts directly", e["Exec"].split()[0] == str(app.program) and e.get("StartupWMClass") == "org.localsend.localsend_app", e)
    linuxapps.forget(app)


def archive():
    info, room = look("LocalSend*.tar.gz")
    app = linuxapps.keep(info, room)
    ok("archive unpacked", app.program.is_file() and app.program.name == "localsend_app" and (app.program.parent / "lib").is_dir(), app.program)
    e = entry(app.shown[0])
    ok("Start menu entry", e["Name"] == "LocalSend", e)
    linuxapps.forget(app)
    ok("removed", not app.room.exists())


def deb():
    system = distro.SYSTEMS["ubuntu"]
    t = time.time(); distro.ensure(system, say); ok(f"Ubuntu box ready in {time.time() - t:.0f} s", distro.exists(system))
    info, room = look("bat*.deb")
    app = linuxapps.install(info, room, say)
    ok(".deb without a window: its command works", app.commands == ["bat"] and "bat 0." in subprocess.run([str(pathlib.Path.home() / ".local/bin/bat"), "--version"], capture_output=True, text=True, stdin=subprocess.DEVNULL).stdout, app)
    linuxapps.forget(app)
    ok("removed again", not (pathlib.Path.home() / ".local/bin/bat").exists() and not distro.contents(system, "bat"))
    info, room = look("LocalSend*.deb")
    t = time.time(); app = linuxapps.install(info, room, say)
    e = entry(app.shown[0]) if app.shown else {}
    ok(f".deb with a window: in the Start menu ({time.time() - t:.0f} s)", e.get("Name") == "LocalSend" and "distrobox" in e.get("Exec", "") and e.get("X-Stipple-App") == app.slug, f"{app} {e}")
    ok("its icon is there", app.icon and pathlib.Path(app.icon).is_file(), app.icon)
    try: distro.install(system, names=["no-such-thing-at-all"]); ok("unknown name is refused", False)
    except distro.Trouble as why: ok("unknown name is refused in plain words", "nothing called" in str(why), why)
    linuxapps.forget(app)
    ok("removed again", not app.room.exists() and not (entries.folder() / f"{app.shown[0]}.desktop").exists())


def rpm():
    info, room = look("xeyes*.rpm")
    ok("reads the package", info.kind == "rpm" and info.name == "xeyes" and info.version == "1.3.1", (info.kind, info.name, info.version))
    begun = time.time()
    app = linuxapps.install(info, room, say, None)
    print(f"      {time.time() - begun:.0f} s", flush=True)
    ok("it is in the Fedora box", app.system == "fedora" and bool(distro.contents(distro.SYSTEMS["fedora"], app.package)), app)
    run = subprocess.run(distro.argv(distro.SYSTEMS["fedora"], ["xeyes", "-version"]), capture_output=True, text=True, timeout=60)
    ok("it starts there", "xeyes" in run.stdout + run.stderr, run.stdout + run.stderr)
    ok("the box really is Fedora", "Fedora" in distro.ask(distro.SYSTEMS["fedora"], ["cat", "/etc/os-release"]))
    linuxapps.forget(app)
    ok("removed again", not app.room.exists() and not distro.contents(distro.SYSTEMS["fedora"], app.package))


for part in sys.argv[1:]: print(f"== {part}", flush=True); globals()[part]()
sys.exit(bad)
