"""Small Ubuntu, Fedora and Arch systems next to ours, for packages made for them.

Stipple itself is read-only, which is what keeps it from breaking. A .deb or .rpm therefore goes into a box made with distrobox: it sees the
person's files and screen like any other app, but it cannot change the system.
"""
from __future__ import annotations

import os
import pathlib
import re
import shlex
import shutil
import subprocess
import threading
import time
from dataclasses import dataclass

from . import entries, one_line


class Trouble(Exception):
    """Something went wrong. The message is for the person."""


@dataclass(frozen=True)
class System:
    key: str
    name: str
    image: str

    @property
    def box(self) -> str:
        return f"stipple-{self.key}"


SYSTEMS = {s.key: s for s in (
    System("ubuntu", "Ubuntu", "ghcr.io/ublue-os/ubuntu-toolbox:latest"),
    System("fedora", "Fedora", "ghcr.io/ublue-os/fedora-toolbox:latest"),
    System("arch", "Arch Linux", "ghcr.io/ublue-os/arch-toolbox:latest"),
)}
FOR = {"deb": "ubuntu", "rpm": "fedora"}
CLEAN = {k: v for k, v in os.environ.items() if k not in ("LD_LIBRARY_PATH", "LD_PRELOAD", "PYTHONPATH")}


def received() -> int:
    """Bytes that came in over the network since the start."""
    total = 0
    try: lines = pathlib.Path("/proc/net/dev").read_text().splitlines()[2:]
    except OSError: return 0
    for line in lines:
        name, _, numbers = line.partition(":")
        if name.strip() != "lo" and numbers: total += int(numbers.split()[0])
    return total


def _follow(argv: list[str], say, log: pathlib.Path | None = None, limit: float = 3600) -> tuple[int, str]:
    """Run something that downloads. say(None, bytes) hears how much came in. Gives back the exit code and what it printed."""
    start, stop = received(), threading.Event()
    def meter():
        while not stop.wait(0.5):
            if (size := received() - start) > 200_000: say(None, size)
    if say: threading.Thread(target=meter, daemon=True).start()
    try:
        run = subprocess.run(argv, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace", env=CLEAN, timeout=limit)
        code, text = run.returncode, run.stdout
    except subprocess.TimeoutExpired as e: code, text = 124, (e.stdout or b"").decode(errors="replace") if isinstance(e.stdout, bytes) else e.stdout or ""
    except OSError as e: raise Trouble("The tool for this is missing on this system.") from e
    finally: stop.set()
    if log:
        log.parent.mkdir(parents=True, exist_ok=True)
        with open(log, "a") as f: f.write(f"$ {shlex.join(argv)}\n{text}\n(ended with {code})\n\n")
    return code, text


def exists(system: System) -> bool:
    return subprocess.run(["podman", "container", "exists", system.box], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, env=CLEAN).returncode == 0


def ensure(system: System, say=None, log: pathlib.Path | None = None) -> None:
    """Make the box if it is not there yet."""
    say = say or (lambda text, size=None: None)
    if exists(system): return
    say(f"Getting {system.name}, only this once")
    code, text = _follow(["podman", "pull", "-q", system.image], say, log)
    if code: raise Trouble("No internet, or the download server is down. Try again in a moment.")
    say(f"Setting up {system.name}")
    nvidia = ["--nvidia"] if os.path.exists("/proc/driver/nvidia/version") else []
    code, text = _follow(["distrobox", "create", "--yes", "--no-entry", "--name", system.box, "--image", system.image, *nvidia], say, log)
    if code or not exists(system): raise Trouble(f"{system.name} could not be set up here.")
    code, text = _follow(argv(system, ["true"]), say, log, 900)                   # the first start finishes the setup
    if code:
        forget(system)
        raise Trouble(f"{system.name} could not be set up. Check your internet and try again.")


def forget(system: System) -> None:
    subprocess.run(["distrobox", "rm", "--force", system.box], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, env=CLEAN)


def argv(system: System, command: list[str], tty: bool = False) -> list[str]:
    """command, run in the box."""
    return ["distrobox", "enter", *([] if tty else ["--no-tty"]), "--name", system.box, "--", *command]


def ask(system: System, command: list[str]) -> str:
    run = subprocess.run(argv(system, command), stdin=subprocess.DEVNULL, capture_output=True, text=True, errors="replace", env=CLEAN, timeout=120)
    return run.stdout if run.returncode == 0 else ""


def visible(path: pathlib.Path) -> str:
    """The same file, as the box sees it."""
    real = os.path.realpath(path)
    home = os.path.realpath(pathlib.Path.home())
    return real if real.startswith(home + "/") else "/run/host" + real


def _why(system: System, text: str, names: list[str]) -> str:
    """The reason in plain words, from what apt, dnf or pacman printed."""
    missing = re.findall(r"(?:Unable to locate package|No match for argument:|target not found:|No package) ['\"]?([A-Za-z0-9.+_-]+)", text)
    if missing: return f"{system.name} has nothing called “{missing[0]}”."
    if re.search(r"(?i)unmet dependencies|nothing provides|conflicting requests|could not satisfy", text): return f"It needs parts that {system.name} does not have. It may be made for another version."
    if re.search(r"(?i)temporary failure|could not resolve|failed to fetch|curl error|failed to synchronize|failed retrieving", text): return "The download did not work. Check your internet and try again."
    if re.search(r"(?i)no space left", text): return "The disk is full."
    return "It could not be installed. Details shows what went wrong."


def install(system: System, names: list[str] | None = None, file: pathlib.Path | None = None, say=None, log: pathlib.Path | None = None) -> None:
    """Packages by name, or one from a file."""
    say = say or (lambda text, size=None: None)
    ensure(system, say, log)
    what = [visible(file)] if file else list(names or [])
    if any(w.startswith("-") for w in what): raise Trouble("That is not the name of a package.")
    say("Installing" if file else "Downloading and installing")
    if system.key == "ubuntu": steps = [["sudo", "apt-get", "update"], ["sudo", "env", "DEBIAN_FRONTEND=noninteractive", "apt-get", "install", "-y", "--", *what]]
    elif system.key == "fedora": steps = [["sudo", "dnf", "install", "-y", *(["--nogpgcheck"] if file else []), *what]]
    else: steps = [["sudo", "pacman", "-Syu", "--noconfirm", "--needed", "--", *what]]
    for step in steps:
        code, text = _follow(argv(system, step), say, log)
        if code and step is steps[-1]: raise Trouble(_why(system, text, what))


def contents(system: System, package: str) -> list[str]:
    listing = {"ubuntu": ["dpkg", "-L", package], "fedora": ["rpm", "-ql", package], "arch": ["pacman", "-Qlq", package]}[system.key]
    return ask(system, listing).splitlines()


def show(system: System, package: str) -> tuple[list[str], list[str]]:
    """Put what a package brings into the Start menu. Gives back the new entries, and the commands if it has no entry."""
    files = contents(system, package)
    found, shown = [f for f in files if re.fullmatch(r"/usr/(?:local/)?share/applications/[^/]+\.desktop", f)], []
    for path in found:
        target = entries.folder() / f"{system.box}-{os.path.basename(path)}"
        subprocess.run(argv(system, ["distrobox-export", "--app", path, "--export-label", "none"]), stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, env=CLEAN, timeout=300)
        if target.is_file(): shown.append(target.stem)
    commands = []
    if not shown:
        for path in [f for f in files if re.fullmatch(r"/usr/(?:local/)?s?bin/[^/]+", f)][:20]:
            place = pathlib.Path.home() / ".local/bin"; place.mkdir(parents=True, exist_ok=True)
            name = os.path.basename(path)
            if shutil.which(name) and not (place / name).exists(): continue                 # the system has this command already
            subprocess.run(argv(system, ["distrobox-export", "--bin", path, "--export-path", str(place)]), stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, env=CLEAN, timeout=300)
            if (place / name).is_file(): commands.append(name)
    return shown, commands


def remove(system: System, package: str, shown: list[str], commands: list[str]) -> None:
    for ident in shown: entries.remove(ident)
    for name in commands:
        path = pathlib.Path.home() / ".local/bin" / name
        if path.is_file() and "distrobox" in path.read_text(errors="replace")[:200]: path.unlink()
    if not exists(system): return
    step = {"ubuntu": ["sudo", "env", "DEBIAN_FRONTEND=noninteractive", "apt-get", "autoremove", "-y", "--purge", "--", package],
            "fedora": ["sudo", "dnf", "remove", "-y", package], "arch": ["sudo", "pacman", "-Rns", "--noconfirm", "--", package]}[system.key]
    code, text = _follow(argv(system, step), None)
    if code and contents(system, package): raise Trouble(one_line(text.strip().splitlines()[-1] if text.strip() else "It could not be removed.", 160))


def boxes() -> list[System]:
    return [s for s in SYSTEMS.values() if exists(s)]


def update(system: System, say=None, log: pathlib.Path | None = None) -> None:
    step = {"ubuntu": "sudo apt-get update && sudo env DEBIAN_FRONTEND=noninteractive apt-get upgrade -y", "fedora": "sudo dnf upgrade -y", "arch": "sudo pacman -Syu --noconfirm"}[system.key]
    code, text = _follow(argv(system, ["sh", "-c", step]), say, log)
    if code: raise Trouble(_why(system, text, []))
