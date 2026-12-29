"""stipple boot: Windows and Stipple on one computer.

    stipple boot            the window
    stipple boot windows    asks, then restarts into Windows (the Start menu and other apps use this)
"""
from __future__ import annotations

from PyQt6.QtCore import pyqtSlot

from . import boots, leftover, size_text, steam_app, ui
from .boots import Trouble

IDENT = "os.stipple.boot"
NAMES = {"stipple": "Stipple", "windows": "Windows", "other": "Other", "free": "Empty", "start": "Start-up"}
SETTINGS = ("menu", "wait", "default")


def picture(found: list[dict]) -> list[dict]:
    """The disks as the window draws them. Neighbours of the same kind become one."""
    out = []
    for d in found:
        parts, total = [], {}
        for p in d["parts"]:
            if parts and parts[-1]["role"] == p.role: parts[-1]["size"] += p.size
            else: parts.append({"role": p.role, "size": p.size})
            total[p.role] = total.get(p.role, 0) + p.size
        out.append({"name": d["model"] or d["name"], "size": size_text(d["size"]), "parts": [{"role": p["role"], "share": p["size"] / d["size"]} for p in parts],
                    "legend": [{"role": r, "name": NAMES[r], "size": size_text(total[r])} for r in ("stipple", "windows", "other", "free") if r in total]})
    return out


def drives(found: list[dict]) -> list[dict]:
    """The drives of Windows, C: first (it is the biggest one on the disk with the start files, as a rule simply the first)."""
    mine = [p for d in found for p in d["parts"] if p.role == "windows" and p.size > 2 << 30]
    name = lambda p: p.label if p.label and p.label.lower() not in ("basic data partition", "microsoft basic data") else "Windows" if p is mine[0] else "Data"
    return [{"id": p.name, "name": name(p), "size": size_text(p.size), "locked": p.kind == "bitlocker" and not p.where, "open": bool(p.where)} for p in mine]


class Page(ui.Page):
    def do(self, text: str, work, *args, then=None) -> None:
        if self.get("busy"): return
        self.put(busy=text, wrong="")
        def good(result): self.put(busy=""); then(result) if then else None
        def bad(error): self.put(busy="", wrong=str(error) if isinstance(error, Trouble) else f"That did not work ({error})")
        self.later(work, *args, then=good, failed=bad)

    @pyqtSlot()
    def windows(self) -> None: self.do("Restarting into Windows", boots.to_windows)


class Boot(Page):
    def __init__(self):
        super().__init__(loading=True, uefi=True, busy="", wrong="", windows=False, room="", moved=False, next=False, disks=[], drives=[], menu=True, wait=5, default="stipple", changed=False, clock=False, fromwin={}, installer="")
        self.saved = dict(boots.DEFAULTS)

    def ready(self) -> None: self.refresh()

    @pyqtSlot()
    def refresh(self) -> None: self.later(self._look, then=self._show)

    def _look(self):
        return (boots.ROOT / "sys/firmware/efi").is_dir(), boots.firmware(), boots.disks(), boots.settings(), boots.local_clock(), steam_app.teaser(), leftover.find()

    def _show(self, found) -> None:
        uefi, f, disks, saved, clock, fromwin, left = found
        w, own = f.windows, f.stipple
        place = lambda e: f.order.index(e.number) if e.number in f.order else 999
        self.parts = {p.name: p for d in disks for p in d["parts"]}
        self.saved = saved
        self.put(loading=False, uefi=uefi, windows=bool(w), moved=bool(w and own and place(w) < place(own)), next=bool(w and f.next == w.number), disks=picture(disks), drives=drives(disks), clock=clock, fromwin=fromwin, installer=size_text(left["size"]) if left else "", changed=False, **saved)

    @pyqtSlot(str, "QVariant")
    def choose(self, name: str, value) -> None:
        if name not in SETTINGS: return
        self.put(**{name: int(value) if name == "wait" else value})
        self.put(changed=any(self.get(n) != self.saved[n] for n in SETTINGS))

    @pyqtSlot()
    def save(self) -> None: self.do("Saving", boots.save, *(self.get(n) for n in SETTINGS), then=lambda r: self.refresh())
    @pyqtSlot()
    def to_front(self) -> None: self.do("Putting Stipple back in front", boots.first, then=lambda r: self.refresh())
    @pyqtSlot()
    def stay(self) -> None: self.do("One moment", boots.normal, then=lambda r: self.refresh())
    @pyqtSlot()
    def bios(self) -> None: self.do("Restarting", boots.restart, True)
    @pyqtSlot(bool)
    def set_clock(self, on: bool) -> None: self.do("Setting the clock", boots.set_local_clock, on, then=lambda r: self.refresh())
    @pyqtSlot()
    def room(self) -> None: self.do("Making room", boots.room, then=lambda r: self.refresh())
    @pyqtSlot()
    def games(self) -> None: ui.start(["stipple", "steam"])
    @pyqtSlot(str)
    def open(self, name: str) -> None: self.do("Opening the drive", boots.open_drive, self.parts[name], then=lambda place: (self.show(place), self.refresh()))


class ToWindows(Page):
    def __init__(self): super().__init__(busy="", wrong="")


def main(argv: list[str]) -> int:
    if argv[:1] == ["windows"]: return ui.run(ToWindows(), "ToWindows", ident=IDENT, name="Restart into Windows")
    return ui.run(Boot(), "Boot", ident=IDENT, name="Dual Boot")
