"""stipple command: paste a terminal command, see what it does, run it or turn it into an app.

    stipple command                 the window
    stipple command show COMMAND    change a saved one
    stipple command run COMMAND     a Start menu entry
"""
from __future__ import annotations

import os
import pathlib
import re
import signal
import subprocess
import threading
import time

from PyQt6.QtCore import QTimer, pyqtSlot
from PyQt6.QtGui import QGuiApplication

from . import commands, distro, dots, linuxapps, shelltext, size_text, ui
from .commands import Command
from .distro import Trouble
from .windows_app import better

IDENT = "os.stipple.command"
ICONS = ["terminal", "play", "download", "update", "wand", "gear", "film", "music", "camera", "gamepad", "globe", "cloud", "folder", "trash", "bolt", "power", "restart", "moon", "sun", "clock", "bell", "monitor", "usb", "key", "shield", "star", "heart", "dice"]


class Editor(ui.Page):
    def __init__(self, chosen: str = ""):
        super().__init__(apps=[], chosen="", text="", name="", glyph="terminal", ink="white", shows="window", where="", folder="", ask=False, steps=[], risks=[], wrong="", worst="", sure=False, only=False, hint={}, icons=ICONS, inks=list(dots.INKS),
                         editing=False, saved="", tool="")
        self.timer = QTimer(self); self.timer.setSingleShot(True); self.timer.setInterval(180); self.timer.timeout.connect(self._read)
        self.named = False                                  # the person typed a name, so we stop guessing one
        self.other: dict | None = None
        self.refresh(); self.pick(chosen)

    def refresh(self) -> None:
        self.put(apps=[{"slug": c.slug, "name": c.name, "note": c.text.splitlines()[0][:60] if c.text else "", "picture": str(c.picture)} for c in commands.commands()])

    @pyqtSlot(str)
    def pick(self, name: str) -> None:
        c = commands.load(name) if name else None
        self.named = bool(c)
        c = c or Command("", "", "")
        self.put(chosen=c.slug, editing=bool(c.slug), text=c.text, name=c.name, glyph=c.glyph, ink=c.ink, shows=c.shows, where=c.where, folder=c.folder, ask=c.ask, sure=False, saved="")
        self._read(first=True)

    @pyqtSlot(str, "QVariant")
    def set(self, name: str, value) -> None:
        if value == self.get(name): return
        self.put(**{name: value, "saved": ""})
        if name == "text": self.put(sure=False); self.timer.start()
        if name == "name": self.named = bool(value)

    @pyqtSlot()
    def paste(self) -> None:
        text = QGuiApplication.clipboard().text()
        if text.strip(): self.put(text=shelltext.tidy(text)[:20000]); self._read()

    def _read(self, first: bool = False) -> None:
        r = shelltext.read(self.get("text"))
        self.reading = r
        new = {"steps": [{"text": s.text, "glyph": s.glyph} for s in r.steps[:12]], "risks": [{"level": k.level, "title": k.title, "text": k.text} for k in r.risks[:4]], "wrong": r.error, "worst": r.worst, "only": r.only_installs}
        hint, self.other = {}, None
        if r.wanted and not r.wanted[0].remove:
            want = r.wanted[0]
            self.other = {"id": want.names[0], "name": r.name} if want.tool == "flatpak" and want.names[0].count(".") > 1 else better(want.names[0].split("/")[-1])
            if self.other and self.other.get("id"): hint = {"title": f"{self.other['name']} is in the App Store", "text": "It installs with one click there, and stays up to date by itself.", "action": f"Get {self.other['name']} there"}
            elif want.system: hint = {"title": f"This is written for {distro.SYSTEMS[want.system].name}", "text": f"Stipple runs it in a small {distro.SYSTEMS[want.system].name} next to your system, so it works as it would there. Apps it installs appear in your Start menu.", "action": ""}
        missing = next((w.tool for w in r.wanted if not w.system and not commands.has(w.tool)), "")
        if missing and not hint: hint = {"title": f"{missing} is not on this system", "text": "Choose Ubuntu or Fedora below to run it there instead.", "action": ""}
        new["hint"] = hint
        if not first:
            system = next((w.system for w in r.wanted if w.system), "")
            if not self.get("editing"):
                new["where"] = system
                new["shows"] = "terminal" if r.asks else "window"
                if not self.named: new["name"] = r.name
        self.put(**new)

    @pyqtSlot()
    def other_version(self) -> None:
        if self.other and self.other.get("id"): self.visit(f"appstream://{self.other['id']}")

    def _now(self) -> Command:
        g = self.get
        return Command(g("chosen") or "", (g("name") or "").strip() or self.reading.name or "Command", shelltext.tidy(g("text")), g("glyph"), g("ink"), g("shows"), g("where"), g("folder"), g("ask"))

    @pyqtSlot()
    def run(self) -> None:
        """Once, without saving it."""
        c = self._now(); c.slug = c.slug or "once"
        where = commands.data("commands", "once"); where.mkdir(parents=True, exist_ok=True)
        import json
        from dataclasses import asdict
        file = where / f"{os.getpid()}-{int(time.time())}.json"; file.write_text(json.dumps(asdict(c)))
        dots.write(c.glyph, c.ink, file.with_suffix(".svg"))
        ui.start(["stipple", "command", "run", str(file)])

    @pyqtSlot()
    def save(self) -> None:
        c = self._now()
        old = commands.load(c.slug) if c.slug else None
        c.slug = c.slug or commands.free(c.name); c.added = old.added if old else 0
        commands.save(c)
        self.refresh(); self.put(chosen=c.slug, editing=True, name=c.name, saved=f"{c.name} is in your Start menu"); self.named = True

    @pyqtSlot(str)
    def remove(self, name: str) -> None:
        c = commands.load(name)
        if c: commands.forget(c)
        self.refresh(); self.pick("")


class Run(ui.Page):
    """A command at work, and what it says."""
    def __init__(self, command: Command, picture: pathlib.Path):
        super().__init__(phase="ask" if command.ask else "run", name=command.name, command=command.text, picture=str(picture), status="Running", amount="", output="", code=0, ended="", quiet=command.shows == "nothing", place=distro.SYSTEMS[command.where].name if command.where else "")
        self.command = command
        self.process: subprocess.Popen | None = None
        self.pending: list[str] = []
        self.lock = threading.Lock()
        self.timer = QTimer(self); self.timer.setInterval(120); self.timer.timeout.connect(self._show)

    def ready(self) -> None:
        if not self.command.ask: self.go()

    @pyqtSlot()
    def go(self) -> None:
        c = self.command
        self.put(phase="run", status="Running", output="", ended="", code=0, amount="")
        self.lines: list[str] = []
        self.started = time.time()
        if c.shows == "terminal" and not c.where:
            ui.start(commands.in_terminal(c)); return self.quit()
        self.timer.start()
        self.later(self._work, then=self._over, failed=self._failed)

    def _work(self) -> int:
        c = self.command
        if c.where:
            system = distro.SYSTEMS[c.where]
            distro.ensure(system, self._say)
            if c.shows == "terminal": ui.start(commands.in_terminal(c)); return -1
        self.put(status="Running", amount="")
        self.process = subprocess.Popen(commands.argv(c), cwd=commands.folder(c.folder), stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, start_new_session=True, env={**os.environ, "TERM": "dumb", "NO_COLOR": "1", "PYTHONUNBUFFERED": "1"})
        for raw in iter(lambda: self.process.stdout.read1(65536), b""):
            with self.lock: self.pending.append(raw.decode(errors="replace"))
        code = self.process.wait()
        if code == 0 and c.where:                                              # apps it installed belong in the Start menu
            self.new = []
            for want in shelltext.read(c.text).wanted:
                for package in want.names if want.system == c.where and not want.remove else []:
                    if re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9+._-]*", package):
                        self.put(status="Adding it to the Start menu")
                        try: self.new.append(linuxapps.adopt(distro.SYSTEMS[c.where], package))
                        except Trouble: pass
        return code

    def _say(self, text: str | None, size: int | None = None) -> None:
        if text: self.put(status=text, amount="")
        if size: self.put(amount=size_text(size))

    def _show(self) -> None:
        with self.lock: text, self.pending = "".join(self.pending), []
        if not text: return
        text = re.sub(r"\x1b\[[0-9;?]*[A-Za-z]|\x1b\][^\x07]*\x07|\x1b[()][A-Z0-9]", "", text)
        old = self.get("output") + text
        if "\r" in old: old = "\n".join(line.rstrip("\r").rsplit("\r", 1)[-1] for line in old.split("\n"))       # progress bars write over their line
        self.put(output=old[-200_000:])

    new: list = []

    def _over(self, code: int) -> None:
        if code == -1: return self.quit()
        self._show(); self.timer.stop()
        took = time.time() - self.started
        stopped = code in (-15, -9, -2, 130, 143)
        shown = [a for a in self.new if a.shown]
        text = f"{shown[0].name} is in your Start menu" if shown else "Stopped" if stopped else "Finished" if code == 0 else f"Ended with error {code}"
        self.put(phase="done", code=0 if stopped else code, ended=text, amount=f"{took:.0f} s" if took < 100 else f"{took / 60:.0f} min")
        if self.command.shows == "nothing":
            if code and not stopped: return self.put(phase="failed")            # quiet ones only open a window when something went wrong
            self.quit()

    def _failed(self, error: Exception) -> None:
        self.timer.stop()
        self.put(phase="failed" if self.command.shows == "nothing" else "done", code=1, ended=str(error) if isinstance(error, Trouble) else "It could not start", output=self.get("output") or ("" if isinstance(error, Trouble) else str(error)))

    @pyqtSlot()
    def stop(self) -> None:
        if self.process and self.process.poll() is None:
            for sign, wait in ((signal.SIGTERM, 3), (signal.SIGKILL, 0)):
                try: os.killpg(self.process.pid, sign)
                except ProcessLookupError: return
                if sign == signal.SIGTERM:
                    threading.Timer(wait, lambda: self.process.poll() is None and os.killpg(self.process.pid, signal.SIGKILL)).start(); return

    @pyqtSlot()
    def leave(self) -> None:
        """Closing the window ends the command, like closing a terminal does."""
        self.stop(); self.quit()


def main(argv: list[str]) -> int:
    if argv[:1] == ["run"] and len(argv) > 1:
        file = pathlib.Path(argv[1])
        if file.suffix == ".json" and file.is_file():                          # a command that is only run once
            import json
            command = Command(**json.loads(file.read_text())); picture = file.with_suffix(".svg")
            file.unlink()
        else:
            command = commands.load(argv[1]); picture = command.picture if command else None
        if not command: print("There is no such command."); return 1
        return ui.run(Run(command, picture), "Output", ident=IDENT, name=command.name, stay=True)
    return ui.run(Editor(argv[1] if argv[:1] == ["show"] and len(argv) > 1 else ""), "Command", ident=IDENT, name="Command to App")
