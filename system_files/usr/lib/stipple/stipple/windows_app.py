"""stipple windows: what opens for a Windows file, the card while it starts, and the list of all Windows apps.

    stipple windows                       the list
    stipple windows open FILE             a double-click
    stipple windows run APP [PROGRAM]     a Start menu entry
    stipple windows show APP              its settings
    stipple windows prepare [--update]    download or renew Proton, without a window
"""
from __future__ import annotations

import json
import os
import pathlib
import shlex
import subprocess
import sys
import threading
import time
from urllib.parse import unquote, urlparse

from PyQt6.QtCore import QTimer, pyqtSlot

from . import SHARE, guard, size_text, ui, windows, winfile
from .windows import Trouble

IDENT = "os.stipple.windows"


def better(name: str) -> dict | None:
    """Is there a version of this made for Linux?"""
    want = "".join(c for c in name.lower() if c.isalnum())
    try: table = json.loads((SHARE / "alternatives.json").read_text())
    except (OSError, ValueError): return None
    for entry in table:
        if any(want == key or len(key) >= 5 and want.startswith(key) for key in entry["match"]): return entry
    return None


# --- a file, or a Start menu entry --------------------------------------------------------------------------------------------

class Open(ui.Page):
    def __init__(self):
        super().__init__(phase="wait", name="", label="", note="", picture="", go="", ready=False, publisher={}, virus={}, options=False, protect=True, files=False, online=True, keep=True,
                         keeps=False, similar="", update=True, notices=[], status="Starting", amount="", title="", text="", again=False, log="", infected=False)
        self.app: windows.App | None = None
        self.program: windows.Program | None = None
        self.path: pathlib.Path | None = None
        self.info: winfile.WinFile | None = None
        self.other: dict | None = None
        self.new = False                                    # this file made a new entry in the library
        self.seen = threading.Event()                       # a window of the program is on the screen
        self.stopped = threading.Event()

    # looking at the file

    def file(self, path: pathlib.Path) -> None:
        self.path = path
        app = windows.owner(path)
        if path.suffix.lower() == ".lnk":
            cut = winfile.shortcut(path) if path.is_file() else None
            real = windows.find_file(app, cut.target) if app and cut else None
            if not real: return self.dead("This shortcut leads nowhere", "It points to a program on another Windows computer, or to one that was removed.")
            self.app, self.path = app, real
            return self.launch(shlex.split(cut.arguments.replace("\\", "\\\\")) if cut.arguments else [])
        if not path.is_file(): return self.dead("The file is gone", "It was moved or deleted.")
        if app and path.suffix.lower() == ".exe":
            self.app = app
            return self.launch([])
        self.put(name=winfile.title(path.stem), note="Having a look")
        self.later(self._look, then=self._looked)

    def _look(self) -> tuple:
        info = winfile.inspect(self.path)
        picture = pathlib.Path(os.environ.get("XDG_RUNTIME_DIR") or "/tmp") / f"stipple/look-{os.getpid()}.png"
        found = info.kind in ("exe", "msi") and winfile.icon(self.path, picture)
        return info, str(picture) if found else "", windows.similar(info) if info.installer else None

    def _looked(self, found: tuple) -> None:
        info, picture, similar = found
        self.info = info
        if info.kind == "broken": return self.dead("This file is damaged", "It is incomplete or not a Windows program at all. Download it again.")
        if info.kind == "other": return self.dead("This is not a Windows program", "Nothing here knows how to run it.")
        if info.kind == "store": return self.dead("This is a Microsoft Store package", "Those only open in the Microsoft Store. Look for the app in the App Store here, or for a normal .exe on its website.")
        if info.kind == "dos": return self.dead("This is from the DOS days", "Programs this old run in DOSBox-X, which is free in the App Store.", {"id": "com.dosbox_x.DOSBox-X", "name": "DOSBox-X"})
        if info.arm: return self.dead("This is made for ARM processors", "Get the version for x64 or “Intel/AMD 64-bit” from the same website.")
        notices, block = [], winfile.blocked_by_anticheat(info.name)
        self.other = better(info.name)
        if self.other:
            has = self.other.get("why") or f"There is a {self.other['name']} made for Linux. It is easier to keep up to date and usually runs better."
            notices.append({"tone": "warn" if self.other.get("instead") else "info", "title": "", "text": has, "action": self.other.get("action") or f"Get {self.other['name']}", "do": "other"})
        if block:
            notices.append({"tone": "warn", "title": "This game may not let you in", "text": f"Its anti-cheat ({block}) keeps Linux players out. You can still install it, but playing online will most likely fail.", "action": "", "do": ""})
        kind = {"msi": "Installer", "bat": "Script"}.get(info.kind) or ("Installer" if info.installer else "Game" if info.game else "Windows program")
        note = [f"{info.bits}-bit" if info.bits else "", f"Version {info.version}" if info.version else "", size_text(info.size)]
        self.put(phase="ask", name=info.name, label=kind, note=" · ".join(n for n in note if n), picture=picture, notices=notices, similar=similar.name if similar else "",
                 go="Install" if info.installer else "Open", keeps=not info.installer and info.kind == "exe", options=True, ready=False,
                 publisher={"mark": "wait", "title": "Publisher", "text": "Checking the signature"}, virus={"mark": "wait", "title": "Virus check", "text": "Looking through the file"})
        self.app = similar
        self.later(guard.signature, self.path, then=self._signed)
        self.later(guard.scan, self.path, self.stopped, then=self._scanned)

    def _signed(self, sign: guard.Signature) -> None:
        said = self.info.publisher
        show = {
            "verified": ("good", sign.signer, "This is really from them."),
            "unknown": ("warn", sign.signer or said or "Unknown", "It is signed, but nobody we trust confirms who that is."),
            "broken": ("bad", "Changed after it was signed", "Someone altered this file, or the download went wrong. Better not open it."),
            "none": ("none", f"Says it is from {said}" if said else "Unknown", "It is not signed, so nobody confirms where it comes from."),
        }[sign.state]
        self.put(publisher=dict(zip(("mark", "title", "text"), show)), files=sign.state == "verified", infected=self.get("infected") or sign.state == "broken")
        self.trusted = sign.state == "verified"
        self._ready()

    def _scanned(self, scan: guard.Scan) -> None:
        show = {"clean": ("good", "No known virus", ""), "infected": ("bad", "This file is harmful", f"The virus check found “{scan.found}”."),
                "unknown": ("none", "Virus check not possible yet", "The virus list is still being downloaded. This happens in the background after the first start.")}[scan.state]
        self.put(virus=dict(zip(("mark", "title", "text"), show)), infected=self.get("infected") or scan.state == "infected")
        self.scanned = True
        self._ready()

    trusted = None
    scanned = False

    def _ready(self) -> None:
        """A known publisher does not have to wait for the virus check. Everyone else does."""
        self.put(ready=self.trusted is not None and (self.scanned or self.trusted))

    def dead(self, title: str, text: str, other: dict | None = None) -> None:
        self.other = other
        self.put(phase="dead", title=title, text=text, again=False, notices=[{"tone": "info", "title": "", "text": "", "action": f"Get {other['name']}", "do": "other"}] if other else [])

    # what the person decides

    @pyqtSlot(str, bool)
    def set(self, name: str, value: bool) -> None:
        self.put(**{name: value})

    @pyqtSlot()
    def other_version(self) -> None:
        if not self.other: return
        if self.other.get("run"): ui.start(self.other["run"])
        else: self.visit(f"appstream://{self.other['id']}")
        self.leave()

    @pyqtSlot()
    def throw_away(self) -> None:
        subprocess.run(["gio", "trash", "--", str(self.path)], check=False)
        self.leave()

    @pyqtSlot()
    def leave(self) -> None:
        self.stopped.set()
        self.quit()

    @pyqtSlot()
    def go(self) -> None:
        self.stopped.set()
        s = self.get
        if not (self.app and s("update")):
            self.app = windows.create(self.info, protected=s("protect"), files=s("files"), online=s("online"))
            self.new = True
        self.launch([])

    # running

    def entry(self, app: windows.App, ident: str) -> None:
        self.app = app
        self.program = next((p for p in app.programs if p.ident == ident), app.programs[0] if app.programs else None)
        if not self.program: return self.dead(f"{app.name} has nothing to open", "Its files are gone. Install it again.")
        self.path = app.path(self.program)
        if not self.path.is_file(): return self.dead(f"{self.program.name} is gone", "Its program file was moved or deleted. Install it again.")
        self.launch(shlex.split(self.program.arguments.replace("\\", "\\\\")) if self.program.arguments else [], app.find(self.program.folder) if self.program.folder else None)

    def launch(self, arguments: list[str], folder: pathlib.Path | None = None) -> None:
        app = self.app
        picture = str(app.picture) if app.picture.is_file() else self.get("picture")
        self.put(phase="run", name=self.program.name if self.program else app.name, picture=picture, status="Starting", amount="", log=str(app.log))
        installer = bool(self.info and self.info.installer)
        kind = self.info.kind if self.info else "exe"
        self.arguments = arguments, folder

        def work():
            threading.Thread(target=self._watch, daemon=True).start()
            if self.info and not installer and kind == "exe" and self.new and self.get("keep"): windows.keep(app, self.path, self.info)
            target = app.path(app.programs[0]) if self.new and app.programs else self.path
            return windows.launch(app, target, kind, arguments, folder=folder, writes=bool(self.info) and not installer, say=self._say, finished=self._finished if installer else lambda result: None)
        self.later(work, then=self._ended, failed=self._failed)

    def _say(self, text: str | None, size: int | None = None) -> None:
        if text: self.put(status=text, amount="")
        if size: self.put(amount=size_text(size))

    def _watch(self) -> None:
        """Take the card away once the program has a window of its own."""
        from . import xwindows
        found = xwindows.wait_for_new(self.stopped_watching)
        if not found: return
        self.seen.set()
        if self.get("phase") == "run": self.put(phase="away")
        if self.app and found.startswith("steam_app_") and found != self.app.wmclass:
            self.app.shown_as = found                       # the dock should group the window with its Start menu entry
            if self.app.programs: self.app.save(); windows.publish(self.app)

    def stopped_watching(self) -> bool:
        return self.get("phase") not in ("run", "away")

    def _finished(self, result: windows.Result) -> None:
        """The installer itself ended. It may have started the new app, so say what is new right away."""
        if windows.settle(self.app): self._installed()

    def _installed(self) -> None:
        app = self.app
        n = len(app.programs)
        self.put(phase="done", name=app.name, picture=str(app.picture) if app.picture.is_file() else self.get("picture"), title=f"{app.name} is ready",
                 text="You find it in the Start menu." if n == 1 else f"You find it in the Start menu, with {n} entries.")

    def _ended(self, result: windows.Result) -> None:
        app = self.app
        app.save()
        if self.info and self.info.installer:
            if self.get("phase") == "done": return
            if windows.settle(app): return self._installed()
            if self.new: windows.forget(app)
            return self.put(phase="failed", title="Nothing was installed", text="The setup ended without adding a program." if result.code == 0 or self.seen.is_set() else
                            "The setup stopped with an error. Trying again without protection sometimes helps.", again=True)
        if self.new and not self.get("keep"): windows.forget(app)
        if result.code != 0 and result.seconds < 15 and not self.seen.is_set():
            return self.put(phase="failed", title=f"{app.name} closed right away", text="It ended with an error before showing a window. Its settings have fixes that often help, such as Visual C++.", again=True)
        self.quit()

    def _failed(self, error: Exception) -> None:
        if not isinstance(error, (Trouble, OSError, subprocess.SubprocessError)): sys.excepthook(type(error), error, error.__traceback__)
        self.put(phase="failed", title="That did not work", text=str(error) if isinstance(error, Trouble) else f"Something went wrong: {error}", again=True)

    @pyqtSlot()
    def hide(self) -> None:
        self.put(phase="away")

    @pyqtSlot()
    def retry(self) -> None:
        if self.info and self.new and not self.app.room.exists(): self.go(); return
        self.launch(*self.arguments)

    @pyqtSlot()
    def play(self) -> None:
        ui.start(["stipple", "windows", "run", self.app.slug])
        self.done()

    @pyqtSlot()
    def settings(self) -> None:
        ui.start(["stipple", "windows", "show", self.app.slug])
        self.done()

    @pyqtSlot()
    def done(self) -> None:
        """Close the last sheet. If the program still runs, stay in the background and look after it."""
        if self.app and windows.running(self.app): self.put(phase="away")
        else: self.quit()


# --- the list -----------------------------------------------------------------------------------------------------------------------

class Library(ui.Page):
    def __init__(self, chosen: str = ""):
        super().__init__(apps=[], chosen="", details={}, busy="", amount="", proton="", problem="", fixes=[dict(zip(("verb", "name", "note"), f)) for f in windows.FIXES])
        self.want = chosen
        self.timer = QTimer(self); self.timer.timeout.connect(self.refresh); self.timer.start(2500)
        self.refresh()

    def refresh(self) -> None:
        found = windows.apps()
        self.put(apps=[{"slug": a.slug, "name": a.name, "note": a.publisher or ("Game" if a.game else "Windows app"), "picture": str(a.picture) if a.picture.is_file() else "", "running": windows.running(a)} for a in found])
        tool = windows.proton()
        if not self.get("busy"): self.put(proton=tool.name.replace("-x86_64", "") if tool else "")
        if self.want or self.get("chosen") not in [a.slug for a in found]:
            self.select(self.want if self.want in [a.slug for a in found] else found[0].slug if found else "")
            self.want = ""
        else: self._details()

    def _details(self) -> None:
        app = windows.load(self.get("chosen")) if self.get("chosen") else None
        if not app: return self.put(details={})
        old = self.get("details") or {}
        self.put(details={"slug": app.slug, "name": app.name, "publisher": app.publisher, "version": app.version, "picture": str(app.picture) if app.picture.is_file() else "",
                          "protected": app.protected, "files": app.files, "online": app.online, "meter": app.meter, "game": app.game, "running": windows.running(app), "fixes": app.fixes,
                          "programs": [{"ident": p.ident, "name": p.name} for p in app.programs], "size": old.get("size", "") if old.get("slug") == app.slug else ""})

    @pyqtSlot(str)
    def select(self, slug: str) -> None:
        self.put(chosen=slug, problem="")
        self._details()
        app = windows.load(slug) if slug else None
        if app: self.later(self._weigh, app)

    def _weigh(self, app: windows.App) -> None:
        run = subprocess.run(["du", "-sxb", str(app.room)], capture_output=True, text=True)
        text = size_text(int(run.stdout.split()[0])) if run.stdout.strip() else ""
        details = self.get("details") or {}
        if details.get("slug") == app.slug: self.put(details={**details, "size": text})

    @pyqtSlot(str, str)
    def open(self, slug: str, program: str) -> None:
        ui.start(["stipple", "windows", "run", slug, *([program] if program else [])])
        self.after(1500, self.refresh)

    @pyqtSlot(str)
    def stop(self, slug: str) -> None:
        app = windows.load(slug)
        if app: self.later(windows.stop, app, then=lambda _: self.refresh())

    @pyqtSlot(str, str, bool)
    def set(self, slug: str, name: str, value: bool) -> None:
        app = windows.load(slug)
        if app and name in ("protected", "files", "online", "meter"):
            setattr(app, name, value); app.save(); self._details()

    @pyqtSlot(str, str)
    def fix(self, slug: str, verb: str) -> None:
        app = windows.load(slug)
        if not app or self.get("busy"): return
        name = next(f[1] for f in windows.FIXES if f[0] == verb)
        self.put(busy=f"Adding {name}", problem="")
        def work():
            if windows.running(app): raise Trouble(f"Close {app.name} first.")
            app.online, before = True, app.online           # fixes come from the internet
            try: result = windows.launch(app, app.prefix, "fix", [verb], say=lambda text, size=None: self.put(amount=size_text(size) if size else ""))
            finally: app.online = before
            log = app.prefix / "winetricks.log"
            if result.code and not (log.is_file() and verb in log.read_text().split()): raise Trouble(f"{name} could not be added. Its download may be unavailable right now.")
            app.fixes = [*app.fixes, verb]; app.save()
        self.later(work, then=lambda _: self._over(), failed=self._over)

    def _over(self, error: Exception | None = None) -> None:
        self.put(busy="", amount="", problem=str(error) if error else "")
        self.refresh()

    @pyqtSlot(str)
    def folder(self, slug: str) -> None:
        app = windows.load(slug)
        if app: self.show(str(app.prefix / "drive_c"))

    @pyqtSlot(str)
    def log(self, slug: str) -> None:
        app = windows.load(slug)
        if app and app.log.is_file(): self.show(str(app.log))

    @pyqtSlot(str)
    def remove(self, slug: str) -> None:
        app = windows.load(slug)
        if app: self.later(windows.forget, app, then=lambda _: self.refresh(), failed=self._over)

    @pyqtSlot(str)
    def add(self, address: str) -> None:
        ui.start(["stipple", "windows", "open", local(address)])

    @pyqtSlot()
    def update(self) -> None:
        if self.get("busy"): return
        self.put(busy="Updating Proton", problem="")
        say = lambda text, size=None: self.put(**({"busy": text} if text else {}), amount=size_text(size) if size else "")
        self.later(lambda: windows.prepare(say, update=True), then=lambda _: self._over(), failed=self._over)


def local(text: str) -> str:
    """A path, from a path or a file:// address."""
    return unquote(urlparse(text).path) if text.startswith("file://") else os.path.abspath(text)


def main(argv: list[str]) -> int:
    what, rest = (argv[0], argv[1:]) if argv else ("", [])
    if what == "prepare":
        last = [""]
        def say(text, size=None):
            if text and text != last[0]: print(text, flush=True); last[0] = text
        try: windows.prepare(say, update="--update" in rest)
        except Trouble as e: print(e, file=sys.stderr); return 1
        return 0
    if what in ("open", "run") and rest:
        page = Open()
        if what == "open":
            page.ready = lambda: page.file(pathlib.Path(local(rest[0])))
            for more in rest[1:]: ui.start(["stipple", "windows", "open", more])
        else:
            app = windows.load(rest[0])
            page.ready = lambda: page.entry(app, rest[1] if len(rest) > 1 else "") if app else page.dead("This app was removed", "Its Start menu entry was still there.")
        return ui.run(page, "Windows", ident=IDENT, name="Windows app", stay=True)
    page = Library(rest[0] if what == "show" and rest else "")
    return ui.run(page, "WindowsLibrary", ident=IDENT, name="Windows apps")
