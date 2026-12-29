"""stipple shield: security and updates at a glance.

    stipple shield              the window
    stipple shield --check      the same as text
    stipple shield --login      says something only if something is really wrong (runs after every login)
"""
from __future__ import annotations

import pathlib
import subprocess
import threading

from PyQt6.QtCore import QStandardPaths, pyqtSlot

from . import anticheat, boots, shield, ui
from .windows_app import local

IDENT = "os.stipple.shield"
MARKS = {"good": "ok", "warn": "! ", "bad": "!!", "none": "- "}


class Shield(ui.Page):
    def __init__(self):
        super().__init__(loading=True, rows=[], open=0, network="", home=False, before="", back=False, busy="", share=-1.0, wrong="",
                         scanning=False, done=0, all=0, at="", where="", hits=[], scanned=False)
        self.stop, self.net = threading.Event(), shield.Network()

    def ready(self) -> None: self.refresh()

    @pyqtSlot()
    def refresh(self) -> None: self.later(shield.look, then=self._show, failed=lambda e: self.put(loading=False, wrong=f"The checks did not finish ({e})"))

    def _show(self, found) -> None:
        rows, versions, self.net = found
        old = shield.before(versions)
        # what needs doing comes first
        rank = {"bad": 0, "warn": 1}
        rows = sorted(rows, key=lambda r: rank.get(r.mark, 2))
        self.put(loading=False, rows=[r.__dict__ for r in rows], open=sum(r.mark in rank for r in rows), network=self.net.name, home=self.net.home,
                 before=f"{old.name}, from {shield.day(old.made)}" if old and old.made else old.name if old else "", back=shield.rolled_back(versions))

    def do(self, text: str, work, *args, then=None) -> None:
        if self.get("busy") or self.get("scanning"): return
        self.put(busy=text, share=-1.0, wrong="")
        def good(result): self.put(busy="", share=-1.0); then(result) if then else self.refresh()
        def bad(error): self.put(busy="", share=-1.0, wrong=str(error) if isinstance(error, (shield.Trouble, boots.Trouble, anticheat.Trouble)) else f"That did not work ({error})"); self.refresh()
        self.later(work, *args, then=good, failed=bad)

    @pyqtSlot(str)
    def act(self, what: str) -> None:
        """The button of a row."""
        match what:
            case "restart": self.do("Restarting", boots.restart)
            case "bios": self.do("Restarting", boots.restart, True)
            case "update": self.do("Looking for updates", shield.update, lambda text, share: self.put(busy=text, share=share))
            case "firewall": self.do("Turning on the firewall", shield.firewall_on)
            case "remote": self.do("Turning it off", shield.remote_off)
            case "freshclam": self.do("Turning it on", shield.freshclam_on)
            case "key": self.do("Asking the computer", anticheat.add_key)
            case "screen": ui.start(["systemsettings", "kcm_screenlocker"])
            case "apps": ui.start(["systemsettings", "kcm_app-permissions"])
            case "windows" | "fortnite": ui.start(["stipple", what])

    @pyqtSlot(bool)
    def set_home(self, on: bool) -> None: self.do("One moment", shield.set_home, self.net, on)
    @pyqtSlot()
    def go_back(self) -> None: self.do("Getting the version before ready", shield.go_back)

    @pyqtSlot(str)
    def scan(self, where: str) -> None:
        """downloads, home, or a folder that was picked"""
        if self.get("busy") or self.get("scanning"): return
        downloads = QStandardPaths.writableLocation(QStandardPaths.StandardLocation.DownloadLocation)
        folder = {"downloads": pathlib.Path(downloads or pathlib.Path.home() / "Downloads"), "home": pathlib.Path.home()}.get(where) or pathlib.Path(local(where))
        if not folder.is_dir(): return self.put(wrong="That folder is not there any more.")
        self.stop = stop = threading.Event()
        self.put(scanning=True, scanned=False, done=0, all=0, at="", hits=[], wrong="", where={"downloads": "Downloads", "home": "All your files"}.get(where, folder.name))
        def good(hits): self.put(scanning=False, scanned=not stop.is_set(), hits=hits)
        def bad(error): self.put(scanning=False, wrong=str(error) if isinstance(error, shield.Trouble) else f"The scan stopped ({error})")
        self.later(shield.scan, folder, lambda done, all_, name: self.put(done=done, all=all_, at=name), stop, then=good, failed=bad)

    @pyqtSlot()
    def stop_scan(self) -> None: self.stop.set()

    @pyqtSlot(int)
    def delete(self, index: int) -> None:
        hits = list(self.get("hits"))
        try: pathlib.Path(hits[index]["path"]).unlink(missing_ok=True)
        except (OSError, IndexError) as e: return self.put(wrong=f"It could not be deleted ({getattr(e, 'strerror', '') or e})")
        self.put(hits=[h for i, h in enumerate(hits) if i != index])

    @pyqtSlot(int)
    def folder_of(self, index: int) -> None: self.show(str(pathlib.Path(self.get("hits")[index]["path"]).parent))


def main(argv: list[str]) -> int:
    if "--check" in argv:
        for r in shield.look()[0]: print(f"{MARKS[r.mark]}  {r.title}: {r.note}")
        return 0
    if "--login" in argv:
        bad = [r for r in shield.look()[0] if r.mark == "bad"]
        if bad: subprocess.run(["notify-send", "--app-name=Shield", "--icon=stipple-shield", "--urgency=critical" if any(r.ident == "start" for r in bad) else "--urgency=normal", bad[0].title if len(bad) == 1 else f"{len(bad)} things need you", "\n".join(r.note for r in bad) + "\nOpen Shield to fix it."])
        return 0
    return ui.run(Shield(), "Shield", ident=IDENT, name="Shield")
