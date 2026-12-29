"""stipple steam: the Steam games that are installed in Windows, in Steam here.

    stipple steam              the window
    stipple steam login        connects them. Runs at every login, before Steam starts
    stipple steam tell         says so when there is something new
    stipple steam check        after signing in to Steam: does it still know them?
    stipple steam status       what is there, as text
"""
from __future__ import annotations

import subprocess
import time

from PyQt6.QtCore import pyqtSlot

from . import size_text, steamfiles, ui, wingames

IDENT = "os.stipple.steam"
STATES = {"ready": "", "updated": "Newer here than in Windows", "removed": "You removed it here"}


def summary(report: dict) -> dict:
    """The few numbers that other windows show too."""
    here = [g for g in report.get("games", []) if g["state"] != "removed"]
    locked = [d for d in report.get("drives", []) if d["state"] in ("locked", "wrong key")]
    return {"count": len(here), "saves": size_text(sum(g["size"] for g in here)) if here else "", "locked": [{"part": d["part"], "name": d["name"]} for d in locked], "waiting": bool(report.get("waiting")), "seen": int(report.get("seen", 0))}


def teaser() -> dict:
    """One line for the Welcome and Dual boot windows. Empty without a Windows drive."""
    drives = wingames.windows_drives()
    if not drives: return {}
    now = summary(wingames.report()) if wingames.is_on() else {"count": 0, "locked": [], "saves": "", "seen": 0}
    if now["count"]: return {"title": f"{now['count']} Steam game{'' if now['count'] == 1 else 's'} from Windows", "note": f"In Steam here too. That is {now['saves']} you don't have to download again.", "action": "Show"}
    if now["locked"]: return {"title": "Steam games from Windows", "note": "Your Windows drive is locked. Unlock it once, and its games work here without a download.", "action": "Unlock"}
    return {"title": "Steam games from Windows", "note": "What you installed there shows up in Steam here, without a download.", "action": "Look"}


def start_steam() -> None: ui.start(["bazzite-steam"])


def again(keys: dict | None = None, wanted: frozenset = frozenset(), close: bool = False) -> dict:
    """Connects everything once more. Steam has to be closed for that, and comes back afterwards."""
    was = bool(steamfiles.running())
    if was and close and not steamfiles.stop(): raise wingames.Trouble("Steam did not close. Is a game still running?")
    try: return wingames.connect({**wingames.saved_keys([d["part"] for d in wingames.windows_drives() if d["bitlocker"]]), **(keys or {})}, wanted)
    finally:
        if was and close: start_steam()


class Steam(ui.Page):
    def __init__(self):
        super().__init__(loading=True, busy="", wrong="", wrongkey="", on=wingames.is_on(), games=[], gone=[], count=0, saves="", locked=[], other=[], waiting=False, seen=0, drives=0, used="")

    def ready(self) -> None: self.look()

    @pyqtSlot()
    def look(self) -> None:
        if wingames.is_on() and wingames.windows_drives(): self.later(again, then=self._show, failed=self._bad)
        else: self._show(wingames.report() if wingames.is_on() else {})

    def _show(self, report: dict) -> None:
        rows = [{**g, "size": size_text(g["size"]), "note": STATES.get(g["state"], "")} for g in report.get("games", [])]
        self.put(loading=False, busy="", on=wingames.is_on(), games=[r for r in rows if r["state"] != "removed"], gone=[r for r in rows if r["state"] == "removed"], drives=len(report.get("drives", [])) or len(wingames.windows_drives()),
                 other=[d["name"] for d in report.get("drives", []) if d["state"] in ("busy", "unreadable")], **summary(report))
        self.later(wingames.used, then=lambda n: self.put(used=size_text(n) if n > 5 << 20 else ""))

    def _bad(self, error: Exception) -> None: self.put(loading=False, busy="", wrong=str(error) if isinstance(error, wingames.Trouble) else f"That did not work ({error})")

    def do(self, text: str, work, *args) -> None:
        if self.get("busy"): return
        self.put(busy=text, wrong="", wrongkey=""); self.later(work, *args, then=self._show, failed=self._bad)

    @pyqtSlot(str, str)
    def unlock(self, part: str, key: str) -> None:
        def work() -> dict:
            report = again({part: key.strip()}, close=True)
            if any(d["part"] == part and d["state"] == "open" for d in report["drives"]): wingames.save_key(part, key.strip())
            else: self._call.emit(lambda: self.put(wrongkey=part), ())
            return report
        self.do("Opening the drive", work)

    @pyqtSlot()
    def restart(self) -> None: self.do("Restarting Steam", lambda: again(close=True))
    @pyqtSlot(str)
    def bring(self, appid: str) -> None: self.do("Bringing it back", lambda: again(wanted=frozenset({appid}), close=True))
    @pyqtSlot()
    def steam(self) -> None: start_steam()

    @pyqtSlot(bool)
    def set_on(self, on: bool) -> None:
        def work() -> dict:
            if on: wingames.switch(True); return again(close=True)
            was = bool(steamfiles.running())
            if was and not steamfiles.stop(): raise wingames.Trouble("Steam did not close. Is a game still running?")
            try: wingames.switch(False)
            finally:
                if was: start_steam()
            return {}
        self.put(on=on); self.do("One moment", work)

    @pyqtSlot()
    def forget(self) -> None: self.do("Deleting", lambda: (wingames.forget(), {})[1])


def tell() -> None:
    """After a login: says something, but only when there is something new."""
    news, locked = wingames.news()
    if news:
        size = size_text(sum(g["size"] for g in news)); title = f"{news[0]['name']} is in Steam here too" if len(news) == 1 else f"{len(news)} games from Windows are in Steam here too"
        text = f"Installed already. That is {size} you don't have to download again."
    elif locked: title, text = "Your Windows drive is locked", "Unlock it once with its recovery key, and its Steam games work here too."
    else: return
    if _ask(title, text, "Show"): ui.start(["stipple", "steam"])


def check() -> None:
    """Somebody signed in to Steam. The first time, that can make it forget the games from Windows."""
    time.sleep(8)
    if wingames.forgotten() and _ask("Your games from Windows are ready", "Steam has to restart once to show them.", "Restart Steam"): again(close=True)


def _ask(title: str, text: str, action: str) -> bool:
    return subprocess.run(["notify-send", "--app-name=Steam", "--icon=stipple-windows", f"--action=yes={action}", "--expire-time=20000", title, text], capture_output=True, text=True).stdout.strip() == "yes"


def main(argv: list[str]) -> int:
    if argv[:1] == ["login"]:
        try: print(f"{summary(wingames.login())['count']} games from Windows")
        except wingames.Trouble as e: print(e)                                  # Steam still has to start
        return 0
    if argv[:1] == ["tell"]: tell(); return 0
    if argv[:1] == ["check"]: check(); return 0
    if argv[:1] == ["status"]:
        now = wingames.report()
        for d in now.get("drives", []): print(f"{d['name']}: {d['state']}")
        for g in now.get("games", []): print(f"  {g['name']}  {size_text(g['size'])}  {STATES.get(g['state'], '')}".rstrip())
        return 0
    return ui.run(Steam(), "Steam", ident=IDENT, name="Games from Windows")
