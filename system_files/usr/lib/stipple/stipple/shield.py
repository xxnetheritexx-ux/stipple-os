"""How safe is this computer? Every check says in one line what is going on and offers the one thing to do about it."""
from __future__ import annotations

import dataclasses
import datetime
import json
import os
import pathlib
import re
import subprocess
import threading
import time

from . import anticheat, guard, one_line, windows

ROOT = pathlib.Path("/")                        # the tests look at a made-up computer
HOME_ZONE = "FedoraWorkstation"                 # lets other devices in this network reach games and shared folders
FIREWALL, REMOTE, UPDATE = "firewalld.service", "sshd.service", "uupd-manual.service"


class Trouble(Exception):
    """Something went wrong. The message is for the person."""


@dataclasses.dataclass
class Row:
    ident: str
    title: str
    mark: str                       # good, warn (worth a look), bad (do something), none (just so you know)
    note: str
    action: str = ""                # the text of the button …
    do: str = ""                    # … and what it does


def _run(argv: list[str], limit: float = 25) -> tuple[int, str]:
    try: run = subprocess.run(argv, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace", timeout=limit, env={**os.environ, "LC_ALL": "C.UTF-8"})
    except (OSError, subprocess.TimeoutExpired) as e: return 127, str(e)
    return run.returncode, run.stdout


def _on(unit: str) -> bool: return _run(["systemctl", "is-active", unit])[1].strip() in ("active", "activating")


def day(moment: float, now: float | None = None) -> str:
    """today, yesterday, 3 days ago, 12 December"""
    then, today = datetime.date.fromtimestamp(moment), datetime.date.fromtimestamp(now or time.time())
    days = (today - then).days
    if days <= 0: return "today"
    if days == 1: return "yesterday"
    if days < 14: return f"{days} days ago"
    return f"{then.day} {then:%B}" + (f" {then.year}" if then.year != today.year else "")


# --- the system and its updates -------------------------------------------------------------------------------------------

@dataclasses.dataclass
class Version:
    name: str
    made: float
    running: bool = False
    staged: bool = False


def versions() -> list[Version]:
    """The versions of the system on this computer: the next one, the one that runs, the one before."""
    code, said = _run(["rpm-ostree", "status", "--json"])
    try: raw = json.loads(said)["deployments"] if code == 0 else []
    except (ValueError, KeyError, TypeError): raw = []
    return [Version(str(d.get("version") or d.get("checksum", "")[:8]), float(d.get("timestamp") or 0), bool(d.get("booted")), bool(d.get("staged"))) for d in raw]


def before(all_: list[Version]) -> Version | None:
    """The one to go back to."""
    at = next((i for i, v in enumerate(all_) if v.running), None)
    if at is None: return None
    return next((v for v in all_[at + 1:] if not v.staged), None)


def rolled_back(all_: list[Version]) -> bool:
    """Has "go back" been chosen, and only the restart is missing? Then the older one stands in front of the running one."""
    at = next((i for i, v in enumerate(all_) if v.running), 0)
    return any(not v.staged for v in all_[:at])


def updates(all_: list[Version]) -> Row:
    if any(v.staged for v in all_): return Row("updates", "Updates", "warn", "An update is ready. It goes in with the next restart.", "Restart now", "restart")
    now = next((v for v in all_ if v.running), None)
    if not now: return Row("updates", "Updates", "none", "This system does not update by itself.")
    if rolled_back(all_): return Row("updates", "Updates", "warn", "You go back to the version before with the next restart.", "Restart now", "restart")
    if time.time() - now.made > 35 * 86400: return Row("updates", "Updates", "warn", f"Your version is from {day(now.made)}. Is this computer online often enough?", "Update now", "update")
    return Row("updates", "Updates", "good", f"Your version is from {day(now.made)}. New ones come by themselves.", "Look for updates", "update")


def update(say) -> None:
    """System and apps, the way Bazzite does it every night. say(text, share)"""
    follow = None
    try: follow = subprocess.Popen(["journalctl", "--unit", UPDATE, "--output=cat", "--follow", "--lines=0"], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, errors="replace")
    except OSError: pass
    if follow: threading.Thread(target=lambda: [say(*told) for line in follow.stdout if (told := progress(line))], daemon=True).start()
    try: code, said = _run(["systemctl", "start", UPDATE], limit=3 * 3600)
    finally:
        if follow: follow.terminate(); follow.wait()
    if code: raise Trouble("Not everything could be updated. Check your internet and try again." if "failed" in said else "The update could not be started.")


STAGES = {"system": "The system", "brew": "Command line tools", "flatpak": "Your apps", "distrobox": "The boxes for Linux packages", "firmware": "Firmware"}


def progress(line: str) -> tuple[str, float] | None:
    try: told = json.loads(line)
    except ValueError: return None
    if not isinstance(told, dict) or told.get("msg") != "Updating": return None
    share = told.get("overall")
    return STAGES.get(str(told.get("title", "")).lower(), "Updating"), max(0.0, min(1.0, float(share) / 100)) if isinstance(share, (int, float)) else 0.0


def go_back() -> None:
    code, said = _run(["rpm-ostree", "rollback"], limit=300)
    if code: raise Trouble("Going back did not work: " + one_line(said.strip().splitlines()[-1] if said.strip() else "no reason given"))


# --- the network ----------------------------------------------------------------------------------------------------------

@dataclasses.dataclass
class Network:
    name: str = ""
    ident: str = ""
    home: bool = False


def network() -> Network:
    """The network this computer is in right now."""
    code, said = _run(["nmcli", "--terse", "--escape", "yes", "--fields", "UUID,TYPE,NAME", "connection", "show", "--active"])
    for line in said.splitlines() if code == 0 else ():
        ident, _, rest = line.partition(":"); kind, _, name = rest.partition(":")
        if kind in ("802-11-wireless", "802-3-ethernet"):
            zone = _run(["nmcli", "--get-values", "connection.zone", "connection", "show", ident])[1].strip()
            return Network(re.sub(r"\\(.)", r"\1", name), ident, zone == HOME_ZONE)
    return Network()


def set_home(net: Network, on: bool) -> None:
    code, said = _run(["nmcli", "connection", "modify", net.ident, "connection.zone", HOME_ZONE if on else ""], limit=300)
    if code: raise Trouble("It needs your password for that." if "nsufficient privileges" in said else "That did not work.")


def firewall(net: Network) -> Row:
    if not _on(FIREWALL): return Row("firewall", "Firewall", "bad", "Off. Anyone in your network can try to reach this computer.", "Turn it on", "firewall")
    if net.home: return Row("firewall", "Firewall", "good", f"On. Devices in “{net.name}” can reach your games and shared folders, because it is your home network.")
    return Row("firewall", "Firewall", "good", "On. Only a few known things get through, like the link to your phone.")


def remote() -> Row | None:
    if not (_on(REMOTE) or _on("sshd.socket")): return None
    return Row("remote", "Login from outside", "warn", "On. Someone in your network can log in here with your password (SSH).", "Turn it off", "remote")


def _switch(argv: list[str]) -> None:
    code, said = _run(argv, limit=300)
    if code: raise Trouble("It needs your password for that." if re.search(r"(?i)auth|denied|dismissed", said) else "That did not work.")


def firewall_on() -> None: _switch(["systemctl", "enable", "--now", FIREWALL])
def remote_off() -> None: _switch(["systemctl", "disable", "--now", REMOTE, "sshd.socket"])


# --- viruses --------------------------------------------------------------------------------------------------------------

def list_date() -> float:
    """When the newest virus list was made. 0: there is none yet."""
    newest = 0.0
    for file in guard.VIRUS_DB.glob("daily.c[lv]d") if guard.VIRUS_DB.is_dir() else ():
        try:
            with file.open("rb") as f: head = f.read(512).decode("ascii", "replace").split(":")
            made = datetime.datetime.strptime(head[1].strip(), "%d %b %Y %H-%M %z").timestamp() if head[0] == "ClamAV-VDB" else 0
        except (OSError, ValueError, IndexError): made = 0
        newest = max(newest, made or file.stat().st_mtime)
    return newest


def viruses() -> Row:
    made, fresh = list_date(), _on("clamav-freshclam.service")
    if not made and fresh: return Row("viruses", "Viruses", "warn", "The virus list is still being downloaded. Give it a few minutes.")
    if not made or not fresh: return Row("viruses", "Viruses", "bad", "The virus list is not being kept up to date.", "Turn it on", "freshclam")
    if time.time() - made > 12 * 86400: return Row("viruses", "Viruses", "warn", f"The virus list is from {day(made)}. Is this computer online?")
    return Row("viruses", "Viruses", "good", f"Every app you open from the internet is checked first. The list is from {day(made)}.")


def freshclam_on() -> None: _switch(["systemctl", "enable", "--now", "clamav-freshclam.service"])


# --- the start and the disk -----------------------------------------------------------------------------------------------

def start(c: anticheat.Computer) -> Row:
    """Secure Boot. Turning it on without the key would keep the system from starting, so the key comes first."""
    title = "Secure start"
    if c.danger: return Row("start", title, "bad", "Secure Boot is off, but the Fortnite protection needs it. Your graphics driver may not load.", "Fix it", "fortnite")
    if c.secure_boot: return Row("start", title, "good", "Secure Boot is on. Nobody can slip another system underneath yours.")
    if not c.uefi: return Row("start", title, "none", "This computer starts in the old BIOS way, which has no Secure Boot.")
    if c.key not in ("enrolled", "pending"): return Row("start", title, "warn", "Secure Boot is off. First your system's key has to be added, then you can turn it on.", "Add the key", "key")
    if c.key == "pending": return Row("start", title, "warn", "The key is waiting. Restart, and on the blue screen choose Enroll MOK, Continue, Yes. The password is: universalblue", "Restart now", "restart")
    where = next((s["where"] for s in anticheat.switches(c) if s["name"] == "Secure Boot"), "")
    return Row("start", title, "warn", f"Secure Boot is off. You turn it on in the BIOS{': ' + where if where else ''}", "Restart into the BIOS", "bios")


def encrypted() -> bool | None:
    code, said = _run(["lsblk", "--json", "--output", "NAME,TYPE,MOUNTPOINTS"])
    try: top = json.loads(said)["blockdevices"] if code == 0 else []
    except (ValueError, KeyError): return None

    def find(items, inside):
        for i in items:
            crypt = inside or i.get("type") == "crypt"
            if any(m in ("/", "/var", "/var/home", "/home", "/sysroot") for m in i.get("mountpoints") or [] if m): return crypt
            below = find(i.get("children") or [], crypt)
            if below is not None: return below
        return None
    return find(top, False)


def disk() -> Row | None:
    on = encrypted()
    if on is None: return None
    if on: return Row("disk", "Disk encryption", "good", "On. Without your password nobody can read this disk.")
    return Row("disk", "Disk encryption", "none", "Off. Whoever takes the disk out can read your files. You can only turn this on while installing.")


def core() -> Row | None:
    code, said = _run(["getenforce"])
    if code: return None
    if said.strip() == "Enforcing": return Row("core", "Core of the system", "good", "Locked. Apps cannot change it, and each part only gets what it needs.")
    return Row("core", "Core of the system", "bad", "The built-in protection (SELinux) is switched off.")


def screen() -> Row:
    read = lambda key, default: _run(["kreadconfig6", "--file", "kscreenlockerrc", "--group", "Daemon", "--key", key, "--default", default])[1].strip()
    if read("Autolock", "true") != "true": return Row("screen", "Screen lock", "warn", "Your screen never locks by itself.", "Settings", "screen")
    minutes = read("Timeout", "5"); minutes = int(minutes) if minutes.isdigit() else 5
    return Row("screen", "Screen lock", "good", f"Locks after {minutes} minute{'' if minutes == 1 else 's'} without you.", "Settings", "screen")


def sandboxes() -> Row | None:
    mine = windows.apps()
    if not mine: return None
    free = [a.name for a in mine if not a.protected]
    if not free: return Row("windows", "Windows apps", "good", "All of them run in a sandbox and cannot see your files, unless you let them." if len(mine) > 1 else "It runs in a sandbox and cannot see your files, unless you let it.")
    names = ", ".join(free[:3]) + (f" and {len(free) - 3} more" if len(free) > 3 else "")
    return Row("windows", "Windows apps", "none", f"Without protection: {names}. These can see your files.", "Show", "windows")


def look() -> tuple[list[Row], list[Version], Network]:
    all_, net = versions(), network()
    rows = [updates(all_), firewall(net), viruses(), start(anticheat.look()), remote(), core(), screen(), disk(), sandboxes()]
    return [r for r in rows if r], all_, net


# --- looking through a folder ---------------------------------------------------------------------------------------------

SKIP = ("steamapps", ".cache", "containers", "node_modules", ".git", "shadercache", "Trash")
BIGGEST = 2_000_000_000


def files(folder: pathlib.Path, stop: threading.Event) -> list[pathlib.Path]:
    """What there is to look at. Big game libraries are left out, they come from the shop and take hours."""
    found = []
    for here, folders, names in os.walk(folder):
        if stop.is_set(): return []
        folders[:] = [f for f in folders if f not in SKIP and not os.path.islink(os.path.join(here, f)) and not os.path.ismount(os.path.join(here, f))]
        for name in names:
            path = pathlib.Path(here, name)
            try: ok = "\n" not in name and not path.is_symlink() and path.is_file() and 0 < path.stat().st_size < BIGGEST
            except OSError: ok = False
            if ok: found.append(path)
    return found


def scan(folder: pathlib.Path, say, stop: threading.Event) -> list[dict]:
    """Look at every file. say(done, all, name) as it goes. Returns what was found: [{path, name, threat}]"""
    import tempfile
    if not guard.definitions(): raise Trouble("The virus list is still being downloaded. Try again in a few minutes.")
    todo, hits = files(folder, stop), []
    if not todo: return []
    say(0, len(todo), "")
    with tempfile.NamedTemporaryFile("w", suffix=".txt", errors="surrogateescape") as listed:
        listed.write("\n".join(map(str, todo)) + "\n"); listed.flush()
        argv = ["nice", "-n", "15", "ionice", "-c", "3", "clamscan", "--stdout", "--no-summary", f"--file-list={listed.name}"]
        try: run = subprocess.Popen(argv, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, errors="surrogateescape")
        except OSError: raise Trouble("The virus scanner is missing.") from None
        with run:
            done, last = 0, 0.0
            threading.Thread(target=lambda: (stop.wait(), run.poll() is None and run.terminate()), daemon=True).start()
            for line in run.stdout:
                m = re.match(r"(/.*): (.*)$", line.rstrip("\n"))
                if not m: continue
                done += 1
                if m[2].endswith(" FOUND"): hits.append({"path": m[1], "name": os.path.basename(m[1]).encode("utf-8", "replace").decode(), "threat": one_line(m[2].removesuffix(" FOUND"), 80)}); last = 0
                if time.time() - last > 0.1: last = time.time(); say(done, len(todo), os.path.basename(m[1]).encode("utf-8", "replace").decode())
        if stop.is_set(): return hits
        if run.returncode not in (0, 1) and not done: raise Trouble("The virus scanner stopped with an error.")
    say(len(todo), len(todo), "")
    return hits
