#!/usr/bin/python3
"""Test bench only: runs saved commands for real, without a screen.   commands.py quick|ubuntu   (as tester, see linux.sh)"""
import os
import pathlib
import subprocess
import sys
import tempfile
import time

os.environ["QT_QPA_PLATFORM"] = "offscreen"
sys.dont_write_bytecode = True
sys.path.insert(0, "/src/system_files/usr/lib/stipple")
from PyQt6.QtTest import QTest
from stipple import command_app, commands, distro, entries, linuxapps, linuxfile, ui
from stipple.commands import Command

app = ui.application("os.stipple.command", "test")
bad = 0


def ok(what, good, more="") -> None:
    global bad
    bad += not good
    print(f"{'PASS' if good else 'FAIL'}  {what}{f'  ({more})' if more and not good else ''}", flush=True)


def go(text, wait=15.0, stop=0.0, **more):
    """Runs it to its end and gives back the page."""
    page = command_app.Run(Command("x", "X", text, **more), pathlib.Path("/none.svg"))
    page.gone = False
    page.quit = lambda: setattr(page, "gone", True)
    begun = time.time(); page.ready(); stopped = False
    while time.time() - begun < wait and not page.gone and page.get("phase") == "run":
        QTest.qWait(40)
        if stop and not stopped and time.time() - begun > stop: page.stop(); stopped = True
    page.took = time.time() - begun
    return page


def quick():
    p = go("echo hello; printf '10%%\\r55%%\\r100%%\\n'; echo wrong >&2; exit 3")
    ok("output, progress lines and the error code", p.get("output") == "hello\n100%\nwrong\n" and p.get("code") == 3 and p.get("ended") == "Ended with error 3", (p.get("output"), p.get("ended")))
    p = go("printf '\\033[31mred\\033[0m \\033]0;title\\007done'")
    ok("colours do not show up as rubbish", p.get("output") == "red done", repr(p.get("output")))
    p = go("sleep 37", stop=0.4)
    ok("Stop ends it", p.get("ended") == "Stopped" and p.get("code") == 0 and p.took < 3, (p.get("ended"), p.took))
    p = go("trap '' TERM; sleep 38 & while true; do sleep 0.1; done", stop=0.4)
    ok("Stop also ends one that will not listen", p.get("ended") == "Stopped" and p.took < 6, (p.get("ended"), p.took))
    time.sleep(0.3)
    ok("nothing is left running", not subprocess.run(["pgrep", "-f", "^sleep 3[78]$"], capture_output=True, text=True).stdout)
    p = go("true", shows="nothing"); ok("a quiet one ends without a window", p.gone and p.get("phase") == "done", p.get("phase"))
    p = go("echo oops; false", shows="nothing"); ok("a quiet one speaks up when it fails", not p.gone and p.get("phase") == "failed" and "oops" in p.get("output"), p.get("phase"))
    folder = tempfile.mkdtemp(prefix="a folder ")
    p = go("pwd", folder=folder); ok("runs in the chosen folder", p.get("output").strip() == folder, p.get("output"))
    p = go("pwd", folder="/not/there"); ok("a missing folder falls back to home", p.get("output").strip() == os.path.realpath(pathlib.Path.home()), p.get("output"))
    fake = pathlib.Path(tempfile.mkdtemp()); (fake / "sudo").write_text('#!/bin/sh\necho "sudo got: $* with $SUDO_ASKPASS"\n'); (fake / "sudo").chmod(0o755)
    p = go(f"PATH={fake}:$PATH; sudo dnf check; echo 'sudo ls' > /tmp/inner.sh; bash /tmp/inner.sh")
    ok("sudo asks in a dialog, also inside scripts", p.get("output").count("sudo got: -A ") == 2 and "/usr/libexec/stipple/askpass" in p.get("output"), p.get("output"))
    p = go("read -r x; echo \"got [$x]\""); ok("a question without an answer does not hang", p.get("output") == "got []\n" and p.took < 3, p.get("output"))
    p = go("seq 1 60000", wait=20); ok("a lot of output", p.get("output").endswith("60000\n") and len(p.get("output")) <= 200_000 and p.took < 12, p.took)
    p = command_app.Run(Command("x", "X", "echo hi", ask=True), pathlib.Path("/none.svg")); p.ready(); QTest.qWait(200)
    ok("asks first, when it should", p.get("phase") == "ask" and p.process is None)
    e = command_app.Editor(); e.set("text", "sudo apt install gimp"); QTest.qWait(300)
    ok("the editor reads what was typed", e.get("where") == "ubuntu" and e.get("name") == "Gimp" and "GIMP" in e.get("hint")["title"], (e.get("where"), e.get("name"), e.get("hint")))
    e.set("name", "Paint"); e.set("glyph", "wand"); e.save()
    c = commands.load("paint"); entry = linuxfile.desktop_entry((entries.folder() / "stipple-command-paint.desktop").read_text())
    ok("saved, with a Start menu entry", c and c.where == "ubuntu" and entry["Exec"] == "stipple command run paint" and pathlib.Path(entry["Icon"]).is_file(), entry)
    e.set("text", "echo changed"); QTest.qWait(300); e.save()
    ok("changed, and still the same app", commands.load("paint").text == "echo changed" and len(commands.commands()) == 1 and commands.load("paint").added == c.added)
    run = subprocess.run(["desktop-file-validate", str(entries.folder() / "stipple-command-paint.desktop")], capture_output=True, text=True); ok("the entry is valid", "error" not in run.stdout, run.stdout)
    e.remove("paint"); ok("removed", not commands.commands() and not (entries.folder() / "stipple-command-paint.desktop").exists())


def ubuntu():
    p = go("sudo apt-get install -y sl && echo it is $(. /etc/os-release; echo $NAME)", wait=float(os.environ.get("LIMIT", "100")) - 8, where="ubuntu")
    ok("a command for Ubuntu runs in Ubuntu", "it is Ubuntu" in p.get("output"), p.get("output")[-400:])
    mine = [a for a in linuxapps.apps() if a.package == "sl"]
    ok("what it installed is in the list", mine and p.get("code") == 0, (p.get("ended"), p.get("status")))
    print("     ", f"{p.took:.0f} s", p.get("ended"), flush=True)
    for a in mine: linuxapps.forget(a)


globals()[sys.argv[1]]()
os._exit(bad > 0)
