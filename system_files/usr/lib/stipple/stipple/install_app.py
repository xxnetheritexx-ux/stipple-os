"""stipple install: what opens for a Linux app file, and the list of apps that came from files.

    stipple install                 the list
    stipple install FILE            a double-click
    stipple install run APP         a Start menu entry
    stipple install show APP        its settings
"""
from __future__ import annotations

import pathlib
import shlex
import shutil
import subprocess
import tempfile
import threading

from PyQt6.QtCore import pyqtSlot

from . import distro, entries, guard, linuxapps, linuxfile, shelltext, size_text, slug, ui
from .linuxapps import Trouble
from .windows_app import better, local

IDENT = "os.stipple.install"
STORE = "io.github.kolunmi.Bazaar"


class Open(ui.Page):
    def __init__(self):
        super().__init__(phase="wait", kind="", name="", label="", note="", picture="", summary="", ready=False, virus={}, origin="", protect=False, files=False, online=True, keep=False, runs=False, gets=False,
                         similar="", notices=[], status="Starting", amount="", title="", text="", log="", infected=False, shows=False, command="", done="", again=False)
        self.look = pathlib.Path(tempfile.mkdtemp(prefix="stipple-look-"))
        self.info: linuxfile.LinuxFile | None = None
        self.app: linuxapps.App | None = None
        self.old: linuxapps.App | None = None
        self.other: dict | None = None
        self.stopped = threading.Event()

    # looking at the file

    def file(self, path: pathlib.Path) -> None:
        self.path = path
        if not path.is_file(): return self.dead("The file is gone", "It was moved or deleted.")
        self.later(self._look, then=self._looked)

    def _look(self) -> tuple:
        info = linuxfile.inspect(self.path, self.look)
        picture = linuxfile.take_icon(info, self.look, self.look / "picture") if info.kind != "archive" else None
        text = ""
        if info.kind == "script": text = self.path.read_bytes()[:1 << 18].decode(errors="replace").split("\n__ARCHIVE")[0]
        elif info.kind == "entry": text = info.command
        reading = None
        if text and "\0" not in text: reading = shelltext.read(text) if info.kind == "entry" else shelltext.Reading(text=text, risks=shelltext.look_over(text))
        return info, str(picture) if picture else "", linuxapps.similar(info), reading

    def _looked(self, found: tuple) -> None:
        info, picture, self.old, reading = found
        self.info = info
        kind = info.kind
        if kind == "flatpak":
            ui.start(["gtk-launch", STORE, str(self.path)])
            return self.leave()
        if kind == "other" and str(self.path).lower().endswith(linuxfile.ARCHIVES):                     # an archive without a program in it
            ui.start(["ark", str(self.path)])
            return self.leave()
        if kind == "broken": return self.dead("This file is damaged", "It is incomplete. Download it again.")
        if kind == "snap": return self.dead("This is a Snap package", "Snaps need Ubuntu. Most of these apps are in the App Store too.", {"run": ["gtk-launch", STORE], "action": "Open the App Store"})
        if kind == "library": return self.dead("This is only a part of a program", "Programs load it by themselves. There is nothing to open.")
        if kind == "other": return self.dead("This is not an app", "Nothing here knows how to open it.")
        if not info.runs_here: return self.dead(f"This is made for {'ARM' if info.arch.startswith('arm') else info.arch or 'other'} processors", "Get the version for x86_64, also called amd64, from the same website.")

        notices = []
        self.other = better(info.package or info.name) if kind in ("deb", "rpm", "appimage", "archive") else None
        if self.other and self.other.get("id") and not self.other.get("instead"):
            notices.append(self._notice("info", "", f"{self.other['name']} is in the App Store too. There it stays up to date by itself.", f"Get {self.other['name']} there", "other"))
        if kind in ("deb", "rpm"):
            system = distro.SYSTEMS[distro.FOR[kind]]
            first = "" if distro.exists(system) else " Setting that up takes a few minutes the first time."
            if "epicgames" in info.package.replace("-", ""):
                self.other = {"run": ["stipple", "fortnite"]}
                notices = [self._notice("warn", "For Fortnite, take the AppImage", "The anti-cheat cannot work from inside a package like this one. Fortnite Setup gets the right version for you.", "Open Fortnite Setup", "other")]
            else: notices.append(self._notice("info", "", f"This is made for {system.name}, so it gets a small {system.name} next to your system.{first}"))
            if info.system: notices.append(self._notice("warn", "", "It brings a service or driver of its own. Those cannot start from there, so parts of it may not work."))
        if reading:
            for risk in reading.risks[:3]: notices.append(self._notice("bad" if risk.level == "stop" else "warn", risk.title, risk.text))
        if kind == "appimage" and "epic" in info.name.lower(): pass
        label = {"appimage": "Linux app", "deb": "Package for Ubuntu", "rpm": "Package for Fedora", "elf": "Program", "script": "Script", "entry": "Shortcut", "archive": "Linux app"}[kind]
        note = [info.publisher, f"Version {info.version}" if info.version else "", size_text(info.size) if kind != "entry" else ""]
        self.put(phase="ask", kind=kind, name=info.name, label=label, note=" · ".join(n for n in note if n), picture=picture, summary=info.summary, notices=notices, origin=info.origin,
                 similar=self.old.name if self.old else "", runs=kind in ("appimage", "elf", "script", "entry"), gets=kind in ("appimage", "deb", "rpm", "archive", "elf", "script", "entry"),
                 protect=kind == "elf", shows=kind in ("script", "entry"), command=reading.text if reading and kind == "entry" else "",
                 virus={"mark": "wait", "title": "Virus check", "text": "Looking through the file"})
        self.later(guard.scan, self.path, self.stopped, then=self._scanned)

    @staticmethod
    def _notice(tone: str, title: str, text: str, action: str = "", do: str = "") -> dict:
        return {"tone": tone, "title": title, "text": text, "action": action, "do": do}

    def _scanned(self, scan: guard.Scan) -> None:
        show = {"clean": ("good", "No known virus", ""), "infected": ("bad", "This file is harmful", f"The virus check found “{scan.found}”."),
                "unknown": ("none", "Virus check not possible yet", "The virus list is still being downloaded. This happens in the background after the first start.")}[scan.state]
        self.put(virus=dict(zip(("mark", "title", "text"), show)), infected=scan.state == "infected", ready=True)

    def dead(self, title: str, text: str, other: dict | None = None) -> None:
        self.other = other
        self.put(phase="dead", title=title, text=text, notices=[self._notice("info", "", "", other["action"], "other")] if other else [])

    # what the person decides

    @pyqtSlot(str, bool)
    def set(self, name: str, value: bool) -> None: self.put(**{name: value})

    @pyqtSlot()
    def other_version(self) -> None:
        if not self.other: return
        if self.other.get("run"): ui.start(self.other["run"])
        else: self.visit(f"appstream://{self.other['id']}")
        self.leave()

    @pyqtSlot()
    def read(self) -> None: ui.start(["kate", str(self.path)])

    @pyqtSlot()
    def throw_away(self) -> None:
        subprocess.run(["gio", "trash", "--", str(self.path)], check=False)
        self.leave()

    @pyqtSlot()
    def leave(self) -> None:
        self.stopped.set()
        linuxfile.clean(self.look)
        self.quit()

    @pyqtSlot()
    def once(self) -> None:
        """Run it where it is, without keeping anything."""
        self.stopped.set()
        info, s = self.info, self.get
        app = linuxapps.App(slug=slug(info.name), name=info.name, kind=info.kind, main=info.path.name, graphical=info.graphical, protected=s("protect"), files=s("files"), online=s("online"))
        def work():
            if info.kind == "entry": return subprocess.Popen(["gio", "launch", str(self.path)], start_new_session=True), None
            linuxfile.make_runnable(self.path)
            return linuxapps.start_at(app, self.path, self.look), app
        self.put(phase="run", status="Starting", amount="")
        self.later(work, then=lambda r: self._watch(r[0]), failed=self._failed)

    @pyqtSlot()
    def install(self) -> None:
        self.stopped.set()
        s = self.get
        self.put(phase="run", status="Installing", amount="")
        def work():
            if self.info.kind in ("deb", "rpm"): return linuxapps.install(self.info, self.look, self._say, self.old)
            if self.info.kind == "entry": return self._keep_entry()
            return linuxapps.keep(self.info, self.look, protected=s("protect"), files=s("files"), online=s("online"), old=self.old)
        self.later(work, then=self._installed, failed=self._failed)

    def _keep_entry(self) -> None:
        """A .desktop file only needs to be in the right folder."""
        target = entries.folder() / f"{slug(self.path.stem)}.desktop"
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(self.path, target); target.chmod(0o755)
        entries.refresh()

    def _say(self, text: str | None, size: int | None = None) -> None:
        if text: self.put(status=text, amount="")
        if size: self.put(amount=size_text(size))

    def _installed(self, app: linuxapps.App | None) -> None:
        self.app = app
        name = app.name if app else self.info.name
        if app and app.kind == "package" and not app.shown:
            text = f"It has no window. In a terminal, type {app.commands[0]} to use it." if app.commands else "It has no window and no command of its own. Other programs use it."
            done = "Open a terminal" if app.commands else ""
        else: text, done = "You find it in the Start menu.", "Open"
        self.put(phase="done", name=name, title=f"{name} is ready", text=text, done=done, picture=(app.icon if app else "") or self.get("picture"))

    def _failed(self, error: Exception) -> None:
        log = linuxapps.data("apps-log.txt")
        known = isinstance(error, Trouble)
        self.put(phase="failed", title=f"{self.info.name if self.info else 'This'} did not install" if self.get("status") != "Starting" else f"{self.info.name} did not start",
                 text=str(error) if known else f"Something unexpected happened: {error}", log=str(log) if log.is_file() and self.info and self.info.kind in ("deb", "rpm") else "")

    @pyqtSlot()
    def play(self) -> None:
        if self.app and self.app.kind == "package" and not self.app.shown: ui.start(["konsole"]); return self.leave()
        if not self.app: ui.start(["gtk-launch", slug(self.path.stem)]); return self.leave()
        self.entry(self.app)

    # running

    def entry(self, app: linuxapps.App) -> None:
        self.app = app
        if app.kind == "package":
            if app.shown: ui.start(["gtk-launch", app.shown[0]])
            return self.leave()
        if not app.program.is_file(): return self.dead(f"{app.name} is gone", "Its program file was moved or deleted. Install it again.")
        self.put(phase="run", name=app.name, picture=app.icon, status="Starting", log=str(app.log))
        self.later(linuxapps.start, app, then=self._watch, failed=self._failed)

    def _watch(self, process: subprocess.Popen) -> None:
        """Stay until it is clear that it runs. Only a program that stops with an error right away needs us."""
        def wait():
            try: return process.wait(3.5)
            except subprocess.TimeoutExpired: return 0
        self.later(wait, then=self._started)

    def _started(self, code: int) -> None:
        if code in (0, None): return self.leave()
        log = self.app.log if self.app else self.look / "log.txt"
        said = log.read_text(errors="replace").strip().splitlines() if log.is_file() else []
        name = self.app.name if self.app else self.info.name
        self.put(phase="failed", title=f"{name} did not start", text=linuxapps.why(said) or f"It stopped with error {code}.", log=str(log) if said else "")

    @pyqtSlot()
    def settings(self) -> None:
        ui.start(["stipple", "install", "show", self.app.slug]); self.leave()


class Library(ui.Page):
    def __init__(self, chosen: str = ""):
        super().__init__(apps=[], chosen="", details={}, busy="", amount="", problem="", boxes=[])
        self.refresh(chosen)

    def refresh(self, want: str = "") -> None:
        found = linuxapps.apps()
        label = {"appimage": "AppImage", "archive": "Archive", "elf": "Program", "script": "Script"}
        self.put(apps=[{"slug": a.slug, "name": a.name, "note": f"Lives in {distro.SYSTEMS[a.system].name}" if a.system else label.get(a.kind, "App"), "picture": a.icon if a.icon.startswith("/") and pathlib.Path(a.icon).is_file() else ""} for a in found])
        self.later(lambda: [{"key": b.key, "name": b.name} for b in distro.boxes()], then=lambda boxes: self.put(boxes=boxes))
        names = [a.slug for a in found]
        self.select(want if want in names else self.get("chosen") if self.get("chosen") in names else names[0] if names else "")

    @pyqtSlot(str)
    def select(self, name: str) -> None:
        app = linuxapps.load(name) if name else None
        self.put(chosen=name, problem="", details={} if not app else {
            "slug": app.slug, "name": app.name, "publisher": app.publisher, "version": app.version, "picture": app.icon if app.icon.startswith("/") else "", "kind": app.kind, "protected": app.protected, "files": app.files, "online": app.online,
            "system": distro.SYSTEMS[app.system].name if app.system else "", "commands": app.commands, "windowed": app.kind != "package" or bool(app.shown)})

    @pyqtSlot(str)
    def open(self, name: str) -> None:
        app = linuxapps.load(name)
        if app and app.kind == "package" and not app.shown: ui.start(["konsole"])
        else: ui.start(["stipple", "install", "run", name])

    @pyqtSlot(str, str, bool)
    def set(self, name: str, key: str, value: bool) -> None:
        app = linuxapps.load(name)
        if app and key in ("protected", "files", "online"): setattr(app, key, value); app.save(); self.later(linuxapps.publish, app); self.select(name)

    @pyqtSlot(str)
    def folder(self, name: str) -> None:
        app = linuxapps.load(name)
        if app: self.show(str(app.room / "app"))

    @pyqtSlot(str)
    def remove(self, name: str) -> None:
        app = linuxapps.load(name)
        if not app or self.get("busy"): return
        self.put(busy=f"Removing {app.name}", problem="")
        self.later(linuxapps.forget, app, then=lambda _: self._over(), failed=self._over)

    @pyqtSlot(str)
    def renew(self, key: str) -> None:
        if self.get("busy"): return
        system = distro.SYSTEMS[key]
        self.put(busy=f"Updating {system.name}", problem="")
        say = lambda text, size=None: self.put(amount=size_text(size) if size else "")
        self.later(lambda: distro.update(system, say), then=lambda _: self._over(), failed=self._over)

    def _over(self, error: Exception | None = None) -> None:
        self.put(busy="", amount="")
        self.refresh()
        if error: self.put(problem=str(error))

    @pyqtSlot(str)
    def add(self, address: str) -> None: ui.start(["stipple", "install", local(address)])


def main(argv: list[str]) -> int:
    if argv[:1] == ["run"] and len(argv) > 1:
        app = linuxapps.load(argv[1]); page = Open()
        page.ready = lambda: page.entry(app) if app else page.dead("This app was removed", "Its Start menu entry was still there.")
        return ui.run(page, "Install", ident=IDENT, name="App Installer", stay=True)
    if argv and argv[0] != "show":
        page = Open(); page.ready = lambda: page.file(pathlib.Path(local(argv[0])))
        return ui.run(page, "Install", ident=IDENT, name="App Installer", stay=True)
    return ui.run(Library(argv[1] if len(argv) > 1 else ""), "InstallLibrary", ident=IDENT, name="Apps from files")
