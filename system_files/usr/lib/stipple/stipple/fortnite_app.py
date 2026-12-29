"""stipple fortnite: gets this computer ready for Fortnite, one step at a time.

    stipple fortnite            the window
    stipple fortnite --check    say in the terminal what is missing (no password needed)
"""
from __future__ import annotations

import json
import os
import pathlib
import time

from PyQt6.QtCore import QTimer, pyqtSlot

from . import anticheat, boots, data, linuxapps, ui
from .anticheat import Trouble

IDENT = "os.stipple.fortnite"
STEPS = (("key", "Trust the system's key"), ("bios", "Turn on the safety switches"), ("lock", "Set up the protection"), ("check", "Check everything"), ("epic", "Get the Epic Games Launcher"))
AGAIN = pathlib.Path(os.environ.get("XDG_CONFIG_HOME") or pathlib.Path.home() / ".config") / "autostart/os.stipple.fortnite.desktop"
CLOUD = "https://play.geforcenow.com/"


def remember(**new) -> dict:
    file = data("fortnite.json")
    try: old = json.loads(file.read_text())
    except (OSError, ValueError): old = {}
    if new:
        old.update(new); file.parent.mkdir(parents=True, exist_ok=True); file.write_text(json.dumps(old))
    return old


def epic() -> linuxapps.App | None:
    return next((a for a in linuxapps.apps() if "epic" in a.name.lower() and ("launcher" in a.name.lower() or "games" in a.name.lower())), None)


def where(c: anticheat.Computer) -> str:
    """The step that is next."""
    if c.key != "enrolled": return "key"
    if not c.firmware: return "bios"
    if c.options != "set": return "lock"
    if remember().get("passed") != os.uname().release: return "check"
    return "epic" if not epic() else ""


class Fortnite(ui.Page):
    def __init__(self):
        super().__init__(loading=True, fits="", danger=False, step="", steps=[], busy="", wrong="", key="missing", options="missing", switches=[], board="", results=[], windows=False, file="", photo="", undo=False)
        self.timer = QTimer(self); self.timer.setInterval(1500); self.timer.timeout.connect(self._watch)
        AGAIN.unlink(missing_ok=True)                                              # it was only for the last restart

    def ready(self) -> None: self.refresh()

    @pyqtSlot()
    def refresh(self) -> None: self.later(self._look, then=self._show)

    def _look(self):
        c = anticheat.look()
        return c, where(c), bool(boots.firmware().windows)

    def _show(self, found) -> None:
        c, step, windows = found
        self.computer = c
        at = [k for k, _ in STEPS].index(step) if step else len(STEPS)
        self.put(loading=False, fits=c.fits, danger=c.danger, step=step, key=c.key, options=c.options, switches=anticheat.switches(c), board=c.board, windows=windows, undo=c.options != "missing",
                 steps=[{"id": k, "title": t, "state": "done" if i < at else "now" if i == at else "later"} for i, (k, t) in enumerate(STEPS)])
        if step == "epic": self._watch(); self.timer.start()
        else: self.timer.stop()

    def _do(self, text: str, work, then=None) -> None:
        if self.get("busy"): return
        self.put(busy=text, wrong="")
        def good(result): self.put(busy=""); (then or (lambda r: self.refresh()))(result)
        def bad(error): self.put(busy="", wrong=str(error) if isinstance(error, Trouble) else f"That did not work ({error})")
        self.later(work, then=good, failed=bad)

    @pyqtSlot()
    def add_key(self) -> None: self._do("Asking the computer", anticheat.add_key)
    @pyqtSlot()
    def set_up(self) -> None: self._do("Setting it up, this takes a minute", anticheat.set_up)
    @pyqtSlot()
    def take_back(self) -> None: self._do("Taking it back", anticheat.undo, lambda r: (remember(passed=""), self.refresh()))

    @pyqtSlot()
    def check(self) -> None: self._do("Checking", anticheat.check, self._checked)

    def _checked(self, found: list) -> None:
        good = all(r.state == "pass" for r in found)
        self.put(results=[{"title": anticheat.NAMES.get(r.title, r.title), "state": r.state, "hint": " ".join(r.hints) if r.state != "pass" else ""} for r in found])
        if good: remember(passed=os.uname().release)
        self.refresh()

    @pyqtSlot(bool)
    def restart(self, menu: bool) -> None:
        """Comes back here after the restart."""
        AGAIN.parent.mkdir(parents=True, exist_ok=True)
        AGAIN.write_text("[Desktop Entry]\nType=Application\nName=Fortnite Setup\nExec=stipple fortnite\nIcon=stipple-fortnite\n")
        self.later(boots.restart, menu)

    def _watch(self) -> None:
        """Has the launcher been downloaded, or installed?"""
        if epic(): self.timer.stop(); return self.refresh()
        file = anticheat.launcher_file()
        self.put(file=str(file) if file and not file.with_name(file.name + ".part").exists() and time.time() - file.stat().st_mtime > 2 else "")

    @pyqtSlot()
    def download(self) -> None: self.visit(anticheat.LAUNCHER)
    @pyqtSlot()
    def install(self) -> None: ui.start(["stipple", "install", self.get("file")])
    @pyqtSlot()
    def play(self) -> None:
        app = epic()
        if app: linuxapps.start(app)
    @pyqtSlot()
    def cloud(self) -> None: self.visit(CLOUD)
    @pyqtSlot()
    def in_windows(self) -> None: ui.start(["stipple", "boot", "windows"])


def main(argv: list[str]) -> int:
    if "--check" in argv:
        c = anticheat.look()
        print(c.fits or "\n".join([f"{'x' if s['on'] else ' '}  {s['name']}" for s in anticheat.switches(c)] + [f"{'x' if c.key == 'enrolled' else ' '}  Key ({c.key})", f"{'x' if c.options == 'set' else ' '}  Protection ({c.options})", f"Next step: {where(c) or 'none, all done'}"]))
        return 0
    return ui.run(Fortnite(), "Fortnite", ident=IDENT, name="Fortnite Setup")
