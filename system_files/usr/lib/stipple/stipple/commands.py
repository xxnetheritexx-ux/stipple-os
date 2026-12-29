"""Commands that were turned into apps."""
from __future__ import annotations

import json
import os
import pathlib
import shutil
import time
from dataclasses import asdict, dataclass

from . import data, distro, dots, entries, linuxapps, slug

SHOWS = ("window", "terminal", "nothing")
# sudo inside a window: ask for the password in a dialog, because there is no terminal to type it in
PREPARE = 'export SUDO_ASKPASS=/usr/libexec/stipple/askpass; sudo() { command sudo -A "$@"; }; export -f sudo; '


@dataclass
class Command:
    slug: str
    name: str
    text: str
    glyph: str = "terminal"
    ink: str = "white"
    shows: str = "window"           # window: our own window with its output. terminal: Konsole. nothing: only says when it failed
    where: str = ""                 # "" here, or the box: ubuntu fedora arch
    folder: str = ""
    ask: bool = False               # ask before it starts
    added: float = 0.0

    @property
    def picture(self) -> pathlib.Path: return data("commands", f"{self.slug}.svg")
    @property
    def ident(self) -> str: return f"stipple-command-{self.slug}"


def load(name: str) -> Command | None:
    try: raw = json.loads(data("commands", f"{slug(name)}.json").read_text())
    except (OSError, ValueError): return None
    try: return Command(**{k: v for k, v in raw.items() if k in Command.__dataclass_fields__})
    except TypeError: return None


def commands() -> list[Command]:
    place = data("commands")
    found = [load(p.stem) for p in place.glob("*.json")] if place.is_dir() else []
    return sorted((c for c in found if c), key=lambda c: c.name.lower())


def free(name: str) -> str:
    base, n = slug(name, "command"), 2
    if not data("commands", f"{base}.json").exists(): return base
    while data("commands", f"{base}-{n}.json").exists(): n += 1
    return f"{base}-{n}"


def save(command: Command) -> None:
    command.added = command.added or time.time()
    dots.write(command.glyph, command.ink, command.picture)
    target = data("commands", f"{command.slug}.json")
    temporary = target.with_suffix(".tmp")
    temporary.write_text(json.dumps(asdict(command), indent=1)); temporary.replace(target)
    entries.write(command.ident, name=command.name, argv=["stipple", "command", "run", command.slug], icon=str(command.picture), comment=command.text.splitlines()[0] if command.text else "", categories="Utility;",
                  wmclass="os.stipple.command", extra={"X-Stipple-Command": command.slug}, actions={"edit": ("Change or remove", ["stipple", "command", "show", command.slug])})
    entries.refresh()


def forget(command: Command) -> None:
    entries.remove(command.ident)
    for ending in ("json", "svg"): data("commands", f"{command.slug}.{ending}").unlink(missing_ok=True)
    entries.refresh()


def folder(text: str) -> pathlib.Path:
    path = pathlib.Path(os.path.expanduser(text)) if text else pathlib.Path.home()
    return path if path.is_dir() else pathlib.Path.home()


def argv(command: Command) -> list[str]:
    """What runs, without the window around it."""
    script = command.text if command.where or command.shows == "terminal" else PREPARE + command.text
    run = ["bash", "-lc", script]
    if not command.where: return run
    return distro.argv(distro.SYSTEMS[command.where], run, tty=command.shows == "terminal")


def in_terminal(command: Command) -> list[str]:
    return linuxapps.in_terminal(argv(command), command.name, folder(command.folder))


def has(tool: str) -> bool:
    return shutil.which(tool) is not None or os.path.exists(f"/home/linuxbrew/.linuxbrew/bin/{tool}")
