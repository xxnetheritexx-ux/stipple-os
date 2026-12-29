"""stipple welcome: the first few minutes. Pick a look, get apps, connect the game shops, learn the few things that are different from Windows."""
from __future__ import annotations

import json
import os
import pathlib
import subprocess
import threading

from PyQt6.QtCore import pyqtSlot

from . import SHARE, boots, steam_app, ui
from .arcade_app import AUTOSTART

IDENT = "os.stipple.welcome"
WALLPAPERS = (("StippleOrbit", "Orbit"), ("StippleVoid", "Void"), ("StippleField", "Field"), ("StipplePaper", "Paper"))
PAPERS = pathlib.Path("/usr/share/wallpapers")
ICONS = [pathlib.Path("/usr/share/icons") / d for d in ("Stipple/apps/scalable", "YAMIS/apps/scalable")]


def seen() -> pathlib.Path:
    """This file is there once the person has been through it."""
    return pathlib.Path(os.environ.get("XDG_STATE_HOME") or pathlib.Path.home() / ".local/state") / "stipple/welcome"


def icon(name: str) -> str:
    return next((str(d / f"{name}.svg") for d in ICONS if (d / f"{name}.svg").is_file()), "")


def _run(argv: list[str], limit: float = 30) -> tuple[int, str]:
    try: run = subprocess.run(argv, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace", timeout=limit)
    except (OSError, subprocess.TimeoutExpired) as e: return 127, str(e)
    return run.returncode, run.stdout


def installed() -> set[str]: return set(_run(["flatpak", "list", "--app", "--columns=application"])[1].split())
def online() -> bool: return _run(["nmcli", "networking", "connectivity"])[1].strip() in ("full", "limited", "unknown")


class Welcome(ui.Page):
    def __init__(self):
        self.groups = json.loads((SHARE / "starters.json").read_text())
        super().__init__(groups=[], picked=[], online=True, states={}, left=0, wallpapers=[{"id": i, "name": n, "picture": str(PAPERS / i / "contents/screenshot.jpg")} for i, n in WALLPAPERS if (PAPERS / i).is_dir()],
                         wallpaper=WALLPAPERS[0][0], console=AUTOSTART.is_file(), windows=False, closing=False, fromwin={})
        self.queue: list[tuple[str, str]] = []; self.lock = threading.Lock(); self.busy = False; self.failed: list[str] = []; self.done = 0

    def ready(self) -> None: self.look()

    @pyqtSlot()
    def look(self) -> None: self.later(lambda: (installed(), online(), bool(boots.firmware().windows), steam_app.teaser()), then=self._show)

    def _show(self, found) -> None:
        have, net, windows, fromwin = found
        self.put(online=net, windows=windows, fromwin=fromwin, groups=[{"name": g["name"], "apps": [{"id": a["id"], "name": a["name"], "icon": icon(a.get("icon") or a["id"]), "have": a["id"] in have} for a in g["apps"]]} for g in self.groups])

    @pyqtSlot(str)
    def pick(self, ident: str) -> None:
        now = list(self.get("picked")); now.remove(ident) if ident in now else now.append(ident)
        self.put(picked=now)

    @pyqtSlot(str)
    def paper(self, ident: str) -> None:
        if ident not in dict(WALLPAPERS): return
        self.put(wallpaper=ident)
        self.later(_run, ["plasma-apply-wallpaperimage", str(PAPERS / ident)])

    @pyqtSlot(bool)
    def set_console(self, on: bool) -> None:
        """Start with the game library, like a console."""
        if on: AUTOSTART.parent.mkdir(parents=True, exist_ok=True); AUTOSTART.write_text("[Desktop Entry]\nType=Application\nName=Arcade\nExec=stipple arcade\nIcon=stipple-arcade\n")
        else: AUTOSTART.unlink(missing_ok=True)
        self.put(console=on)

    # --- apps ---------------------------------------------------------------------------------------------------------------
    @pyqtSlot()
    def install(self) -> None:
        """What was picked. It goes on in the background while the person reads on."""
        names = {a["id"]: a["name"] for g in self.groups for a in g["apps"]}
        states = dict(self.get("states"))
        with self.lock:
            for ident in self.get("picked"):
                if states.get(ident) not in ("waiting", "working", "done"): states[ident] = "waiting"; self.queue.append((ident, names[ident]))
            begin, self.busy = not self.busy and bool(self.queue), self.busy or bool(self.queue)
        self.put(states=states, picked=[], left=len(self.queue))
        if begin: self.later(self._install, then=self._installed)

    def _install(self) -> None:
        while True:
            with self.lock:
                if not self.queue: self.busy = False; return
                ident, name = self.queue.pop(0)
            self._call.emit(self._state, (ident, "working"))
            code, said = _run(["flatpak", "install", "--system", "--noninteractive", "--assumeyes", "--or-update", "flathub", ident], limit=3600)
            if code: self.failed.append(name)
            else: self.done += 1
            self._call.emit(self._state, (ident, "failed" if code else "done"))

    def _state(self, ident: str, state: str) -> None:
        self.put(states={**self.get("states"), ident: state}, left=len(self.queue) + (state == "working"))

    def _installed(self, _=None) -> None:
        if self.busy: return
        self.put(left=0)
        if self.get("closing"): self._tell(); self.quit()

    def _tell(self) -> None:
        text = f"{self.done} app{'' if self.done == 1 else 's'} ready in your Start menu." if self.done else ""
        if self.failed: text += f" These did not work: {', '.join(self.failed)}. You find them in the App Store."
        _run(["notify-send", "--app-name=Welcome", "--icon=stipple-welcome", "Your apps are here" if self.done else "The apps could not be installed", text.strip()])

    # --- the rest -------------------------------------------------------------------------------------------------------------
    @pyqtSlot(str)
    def go(self, what: str) -> None:
        argv = {"steam": ["bazzite-steam"], "heroic": ["flatpak", "run", "com.heroicgameslauncher.hgl"], "fortnite": ["stipple", "fortnite"], "arcade": ["stipple", "arcade"], "store": ["gtk-launch", "io.github.kolunmi.Bazaar"],
                "shield": ["stipple", "shield"], "boot": ["stipple", "boot"], "fromwin": ["stipple", "steam"], "network": ["systemsettings", "kcm_networkmanagement"], "command": ["stipple", "command"]}.get(what)
        if argv: ui.start(argv)

    @pyqtSlot()
    def closed(self) -> None:
        """The window is gone. Apps that are still on their way get finished first."""
        mark = seen(); mark.parent.mkdir(parents=True, exist_ok=True); mark.write_text("1\n")
        if self.busy: self.put(closing=True)
        else: self.quit()


def main(argv: list[str]) -> int: return ui.run(Welcome(), "Welcome", ident=IDENT, name="Welcome", stay=True)
