"""stipple arcade: all games on one full screen, made for a controller, a keyboard or a mouse.

    stipple arcade              full screen
    stipple arcade --window     in a window
"""
from __future__ import annotations

import os
import pathlib
import subprocess
import sys
import time

from PyQt6.QtCore import QEvent, QTimer, pyqtSignal, pyqtSlot
from PyQt6.QtGui import QGuiApplication

from . import entries, games, size_text, ui

IDENT = "os.stipple.arcade"
AUTOSTART = pathlib.Path(os.environ.get("XDG_CONFIG_HOME") or pathlib.Path.home() / ".config") / "autostart/os.stipple.arcade.desktop"
TABS = {"All": None, "Steam": {"Steam"}, "Epic": {"Epic"}, "GOG": {"GOG"}, "Amazon": {"Amazon"}, "Lutris": {"Lutris", "Heroic"}, "Windows": {"Windows"}, "Linux": {"Linux"}}


def ago(when: float) -> str:
    if not when: return "Never played"
    days = int((time.time() - when) // 86400)
    if days < 1: return "Played today" if time.localtime(when).tm_yday == time.localtime().tm_yday else "Played yesterday"
    if days < 2: return "Played yesterday"
    if days < 14: return f"Played {days} days ago"
    if days < 60: return f"Played {days // 7} weeks ago"
    return f"Played {days // 30} months ago" if days < 700 else f"Played {days // 365} years ago"


def hours(minutes: int) -> str:
    return "" if minutes < 1 else f"{minutes} min" if minutes < 90 else f"{minutes / 60:.0f} h" if minutes >= 600 else f"{minutes / 60:.1f} h"


class Arcade(ui.Page):
    pad = pyqtSignal(str)

    def __init__(self, full: bool = True):
        super().__init__(games=[], tabs=["All"], tab="All", query="", loading=True, starting="", picture="", brand="", full=full, autostart=AUTOSTART.is_file(), total=0)
        self.all: list[games.Game] = []
        self.launched = 0.0

    def ready(self) -> None:
        from .pad import Pad
        self.controller = Pad(self)
        self.controller.pressed.connect(self._pressed)
        self.controller.changed.connect(lambda brand: self.put(brand=brand))
        QGuiApplication.instance().applicationStateChanged.connect(self._state)
        self.refresh()

    def _pressed(self, name: str) -> None:
        if QGuiApplication.applicationState().value == 4: self.pad.emit(name)                 # 4: active. While a game is open, its buttons are not ours

    def _state(self, state) -> None:
        if state.value != 4 and self.get("starting"): self.put(starting="")                     # the game has a window now
        if state.value == 4 and self.launched and time.time() - self.launched > 5: self.launched = 0; self.refresh()

    @pyqtSlot()
    def refresh(self) -> None: self.later(games.everything, then=self._found)

    def _found(self, found: list) -> None:
        self.all = found
        have = {g.source for g in found}
        tabs = [name for name, sources in TABS.items() if sources is None or sources & have]
        self.put(tabs=tabs if len(tabs) > 2 else ["All"], loading=False, total=len(found))
        if self.get("tab") not in tabs: self.put(tab="All")
        self._filter()

    def _filter(self) -> None:
        want, query = TABS[self.get("tab")], self.get("query").lower()
        shown = [g for g in self.all if (want is None or g.source in want) and query in g.name.lower()]
        self.put(games=[{"ident": g.ident, "name": g.name, "source": g.source, "cover": _address(g.cover), "hero": _address(g.hero), "icon": g.icon, "facts": [t for t in (ago(g.played), hours(g.minutes), size_text(g.size) if g.size else "") if t]} for g in shown])

    @pyqtSlot(str)
    def choose(self, tab: str) -> None: self.put(tab=tab); self._filter()

    @pyqtSlot(int)
    def turn(self, way: int) -> None:
        tabs = self.get("tabs"); self.choose(tabs[(tabs.index(self.get("tab")) + way) % len(tabs)])

    @pyqtSlot(str)
    def search(self, text: str) -> None: self.put(query=text); self._filter()

    @pyqtSlot(str)
    def play(self, ident: str) -> None:
        game = next((g for g in self.all if g.ident == ident), None)
        if not game or self.get("starting"): return
        games.started(game); self.launched = time.time()
        self.put(starting=game.name, picture=_address(game.cover) or game.icon)
        if not ui.start(game.run): self.put(starting="")
        self.after(20000, lambda: self.put(starting=""))

    @pyqtSlot(str)
    def menu(self, what: str) -> None:
        if what in ("suspend", "reboot", "poweroff"): ui.start(["systemctl", what])
        elif what == "steam": ui.start(["bazzite-steam-bpm"] if _has("bazzite-steam-bpm") else ["steam", "-gamepadui"])
        elif what == "store": ui.start(["steam", "steam://store"])
        elif what == "epic": ui.start(["flatpak", "run", "com.heroicgameslauncher.hgl"]) if _flatpak("com.heroicgameslauncher.hgl") else self.visit("appstream://com.heroicgameslauncher.hgl")
        elif what == "fortnite": ui.start(["stipple", "fortnite"])
        elif what == "apps": ui.start(["gtk-launch", "io.github.kolunmi.Bazaar"])
        elif what == "autostart":
            if AUTOSTART.is_file(): AUTOSTART.unlink()
            else: AUTOSTART.parent.mkdir(parents=True, exist_ok=True); AUTOSTART.write_text("[Desktop Entry]\nType=Application\nName=Arcade\nExec=stipple arcade\nIcon=stipple-arcade\n")
            self.put(autostart=AUTOSTART.is_file())


def _has(tool: str) -> bool:
    import shutil
    return shutil.which(tool) is not None


def _flatpak(ident: str) -> bool:
    return any((pathlib.Path(p) / "app" / ident).is_dir() for p in ("/var/lib/flatpak", pathlib.Path.home() / ".local/share/flatpak"))


def _address(path: str) -> str:
    return pathlib.Path(path).as_uri() if path.startswith("/") else path


def main(argv: list[str]) -> int:
    return ui.run(Arcade("--window" not in argv), "Arcade", ident=IDENT, name="Arcade")
