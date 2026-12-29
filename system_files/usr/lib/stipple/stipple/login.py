"""stipple login: runs in the background after every login (/etc/xdg/autostart/os.stipple.login.desktop).

The first time it brings over people who used Bazzite before, and says hello. After that it only speaks up when something needs the person.
"""
from __future__ import annotations

import os
import pathlib
import shutil
import subprocess
import time

from . import SHARE, steamfiles

LOOK, GTK = "os.stipple.desktop", "@import 'stipple.css';"
STEAM = pathlib.Path("/usr/share/stipple/steam-autostart.desktop")


def _home(name: str, usual: str) -> pathlib.Path: return pathlib.Path(os.environ.get(name) or pathlib.Path.home() / usual)
def config() -> pathlib.Path: return _home("XDG_CONFIG_HOME", ".config")
def marks() -> pathlib.Path: return _home("XDG_STATE_HOME", ".local/state") / "stipple"


def once(name: str) -> bool:
    """True the first time somebody asks for this name."""
    mark = marks() / name
    if mark.exists(): return False
    mark.parent.mkdir(parents=True, exist_ok=True); mark.touch(); return True


def _run(*argv: str, limit: float = 60) -> int:
    try: return subprocess.run(argv, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=limit).returncode
    except (OSError, subprocess.TimeoutExpired): return 127


def moved_in() -> None:
    """Somebody who had Bazzite before has its desktop saved in the home folder (/etc/xdg/plasma-workspace/env/stipple.sh has found it). New people get ours by themselves."""
    if not (marks() / "old-desktop").exists(): return
    keep = marks() / "before-stipple"; keep.mkdir(parents=True, exist_ok=True)
    for name in ("plasma-org.kde.plasma.desktop-appletsrc", "kdeglobals", "kwinrc", "plasmarc", "kscreenlockerrc"):
        if (config() / name).is_file(): shutil.copy2(config() / name, keep / name)
    _run("plasma-apply-lookandfeel", "--apply", LOOK, "--resetLayout"); (marks() / "old-desktop").unlink(missing_ok=True)


def gtk() -> None:
    """GTK's newer apps, like the App Store, only look at this one file. It is a copy because apps from the store can't see /usr."""
    css = config() / "gtk-4.0/gtk.css"; ours, copy = SHARE / "gtk/gtk-4.0.css", css.with_name("stipple.css")
    if not copy.is_file() or copy.read_bytes() != ours.read_bytes(): copy.parent.mkdir(parents=True, exist_ok=True); shutil.copyfile(ours, copy)
    try: now = css.read_text()
    except OSError: now = "@import 'colors.css';\n"
    if GTK in now or css.is_symlink(): return
    lines = [l for l in now.splitlines() if "kde_window_geometry" not in l]; last = max((i for i, l in enumerate(lines) if l.strip().startswith("@import")), default=-1)
    css.parent.mkdir(parents=True, exist_ok=True); css.write_text("\n".join([*lines[:last + 1], GTK, *lines[last + 1:]]) + "\n")


def steam() -> None:
    """Steam starts along with the desktop once somebody has signed in to it. Before that, its window would only be in the way. Whoever turns this off in Steam keeps it off."""
    entry = config() / "autostart/steam.desktop"
    if not STEAM.is_file() or not (steamfiles.folder() / "config/loginusers.vdf").is_file() or not once("steam-autostart") or entry.exists(): return
    entry.parent.mkdir(parents=True, exist_ok=True); shutil.copyfile(STEAM, entry)


def main(argv: list[str]) -> int:
    first = once("moved-in-1")
    if first: moved_in()
    gtk(); steam()
    if not (marks() / "welcome").exists():
        time.sleep(0 if argv else 2); subprocess.Popen(["stipple", "welcome"], start_new_session=True)
        return 0                                                    # one thing at a time
    time.sleep(0 if argv else 12)                                   # let the desktop come up first
    _run("stipple", "steam", "tell", limit=600); _run("stipple", "shield", "--login", limit=600)
    return 0
