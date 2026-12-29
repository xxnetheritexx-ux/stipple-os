"""Reads terminal commands and says in plain words what they do, what is risky, and what this system does differently.

Nothing here runs anything. It is a reader with a good vocabulary, not a proof: a command without warnings is not a promise that it is harmless.
"""
from __future__ import annotations

import os
import re
import shlex
from dataclasses import dataclass, field
from urllib.parse import urlparse


@dataclass
class Step:
    text: str                       # "Downloads the project neovim from github.com"
    glyph: str = "terminal"
    source: str = ""                # the part of the command it is about


@dataclass
class Risk:
    level: str                      # "stop": destroys things or hides something. "care": worth a second look
    title: str
    text: str


@dataclass
class Wanted:
    """Packages somebody wants to install, and with what."""
    tool: str
    names: list[str]
    system: str = ""                # the box they fit in: ubuntu, fedora, arch, or "" when it works right here
    remove: bool = False


@dataclass
class Reading:
    text: str = ""                  # tidied up
    steps: list[Step] = field(default_factory=list)
    risks: list[Risk] = field(default_factory=list)
    wanted: list[Wanted] = field(default_factory=list)
    admin: bool = False             # asks for the administrator password
    asks: bool = False              # talks to the person in the terminal
    only_installs: bool = False     # nothing but package commands
    name: str = ""                  # a good name for the app
    error: str = ""

    @property
    def worst(self) -> str:
        return "stop" if any(r.level == "stop" for r in self.risks) else "care" if self.risks else ""


# --- tidying up and taking apart ----------------------------------------------------------------------------------------------------------

def tidy(text: str) -> str:
    """Commands copied from a website bring prompts, code fences and odd quotes along."""
    text = text.replace("\r\n", "\n").replace("\u00a0", " ").translate({0x201c: '"', 0x201d: '"', 0x2018: "'", 0x2019: "'", 0x2013: "-", 0x200b: None, 0xfeff: None})
    lines = [l.rstrip() for l in text.strip().split("\n") if not re.fullmatch(r"\s*```\w*\s*", l)]
    prompt = re.compile(r"^\s*(?:\$|❯|➜|»|>|\[?[\w.-]+@[\w.-]+[^$#]*[$#])\s+")
    if any(prompt.match(l) for l in lines):                                          # only the lines with a prompt are commands, the others are what it printed
        kept, more = [], False
        for l in lines:
            if prompt.match(l): l = prompt.sub("", l); kept.append(l); more = l.endswith("\\")
            elif more: kept.append(l); more = l.endswith("\\")
        lines = kept
    return "\n".join(l for l in lines if l.strip())


def _simple(text: str) -> list[tuple[list[str], str]]:
    """The single commands, each with the sign that follows it: | && || ; & or a line end."""
    text = re.sub(r"\\\n\s*", " ", text)
    out: list[tuple[list[str], str]] = []
    for line in _lines(text):
        lexer = shlex.shlex(line, posix=True, punctuation_chars="|&;<>()")
        lexer.whitespace_split = True; lexer.commenters = ""
        words: list[str] = []
        for token in lexer:
            if token and set(token) <= set("|&;()"):
                if words: out.append((words, token)); words = []
                elif out and set(token) <= set("()"): pass
            else: words.append(token)
        if words: out.append((words, "\n"))
    return out


def _lines(text: str) -> list[str]:
    """Split at line ends that are not inside quotes, and leave comments out."""
    lines, start, quote, i = [], 0, "", 0
    while i < len(text):
        c = text[i]
        if quote:
            if c == "\\" and quote == '"': i += 1
            elif c == quote: quote = ""
        elif c == "\\": i += 1
        elif c in "'\"": quote = c
        elif c == "#" and (i == start or text[i - 1] in " \t\n"):
            end = text.find("\n", i); end = len(text) if end < 0 else end
            text = text[:i] + text[end:]
            continue
        elif c == "\n": lines.append(text[start:i]); start = i + 1
        i += 1
    lines.append(text[start:])
    if quote: raise ValueError("quote")
    return [l for l in lines if l.strip()]


WRAPPERS = {"sudo": "ugpCThrRt", "doas": "uC", "pkexec": "", "env": "uSC", "nohup": "", "time": "fo", "nice": "n", "ionice": "cn", "command": "", "exec": "a", "setsid": "", "stdbuf": "ioe", "run0": ""}


def _bare(words: list[str]) -> tuple[list[str], bool]:
    """The command without sudo, env and variables in front of it. Second: does it become administrator?"""
    admin, i = False, 0
    while i < len(words):
        name = os.path.basename(words[i])
        if re.fullmatch(r"[A-Za-z_]\w*\+?=.*", words[i], re.S): i += 1; continue
        if name in WRAPPERS and i + 1 < len(words):
            admin = admin or name in ("sudo", "doas", "pkexec", "run0")
            takes = WRAPPERS[name]; i += 1
            while i < len(words) and words[i].startswith("-") and words[i] != "-":
                flag = words[i]; i += 1
                if flag == "--": break
                if not flag.startswith("--") and len(flag) == 2 and flag[1] in takes: i += 1
            continue
        break
    return words[i:], admin


def _nested(words: list[str]) -> list[str]:
    """Commands inside a command: sh -c '…', eval '…', su -c '…', and what stands in $( ) or ` `."""
    found = []
    if words:
        name = os.path.basename(words[0])
        if name in SHELLS or name in ("su", "script", "watch", "flatpak-spawn"):
            for i, w in enumerate(words[:-1]):
                if re.fullmatch(r"-[a-z]*c", w): found.append(words[i + 1]); break
        elif name == "eval": found.append(" ".join(words[1:]))
        elif name in ("xargs", "parallel", "timeout", "watch"):
            rest = [w for w in words[1:] if not w.startswith("-") and not re.fullmatch(r"[\d.]+[smhd]?", w)]
            if rest: found.append(shlex.join(words[words.index(rest[0]):]))
    for w in words:
        found += [m[1] or m[2] for m in re.finditer(r"\$\(([^()]+)\)|`([^`]+)`", w)]
    return [f for f in found if f.strip()]


def host(address: str) -> str:
    return (urlparse(address).hostname or "").removeprefix("www.")


def address(words: list[str]) -> str:
    return next((w for w in words if re.match(r"(https?|ftp)://", w)), "")


def plain(words: list[str]) -> list[str]:
    return [w for w in words if not w.startswith("-") and w not in (">", ">>", "<")]


# --- package managers ------------------------------------------------------------------------------------------------------------------------

TOOLS = {
    "apt": ("ubuntu", {"install"}, {"remove", "purge", "autoremove"}), "apt-get": ("ubuntu", {"install"}, {"remove", "purge", "autoremove"}), "aptitude": ("ubuntu", {"install"}, {"remove", "purge"}), "nala": ("ubuntu", {"install"}, {"remove", "purge"}),
    "dnf": ("fedora", {"install", "in"}, {"remove", "rm", "erase"}), "dnf5": ("fedora", {"install", "in"}, {"remove", "rm"}), "yum": ("fedora", {"install"}, {"remove", "erase"}), "rpm-ostree": ("fedora", {"install"}, {"uninstall", "remove"}), "microdnf": ("fedora", {"install"}, {"remove"}),
    "zypper": ("fedora", {"install", "in"}, {"remove", "rm"}), "flatpak": ("", {"install"}, {"uninstall", "remove"}), "snap": ("ubuntu", {"install"}, {"remove"}), "brew": ("", {"install"}, {"uninstall", "remove", "rm"}),
    "pip": ("", {"install"}, {"uninstall"}), "pip3": ("", {"install"}, {"uninstall"}), "pipx": ("", {"install"}, {"uninstall"}), "npm": ("", {"install", "i", "add"}, {"uninstall", "rm"}), "cargo": ("", {"install"}, {"uninstall"}), "gem": ("", {"install"}, {"uninstall"}), "go": ("", {"install"}, set()),
}
PACMAN = {"pacman", "yay", "paru", "pamac", "trizen"}
REFRESH = {"update", "upgrade", "full-upgrade", "dist-upgrade", "refresh", "makecache", "check-update", "dup", "distro-sync"}
TAKES_VALUE = {"-t", "--target-release", "-c", "-o", "--repo", "--enablerepo", "--disablerepo", "--channel", "-r", "--root", "--arch", "--installation", "--index-url", "-i"}


def _packages(words: list[str]) -> tuple[Wanted | None, bool]:
    """(what is wanted, is this a package command at all)"""
    tool, rest = os.path.basename(words[0]), words[1:]
    if tool in PACMAN:
        flags = "".join(w.lstrip("-") for w in rest if re.fullmatch(r"-[A-Za-z]+", w)); names = plain(rest)
        if tool == "pamac": names = names[1:]
        if "S" in flags or tool == "pamac" and "install" in rest or not flags and names: return (Wanted(tool, names, "arch") if names else None), True
        if "R" in flags: return Wanted(tool, names, "arch", True), True
        return None, "S" in flags or "u" in flags
    if tool not in TOOLS: return None, False
    system, adds, takes = TOOLS[tool]
    names, verb, skip = [], "", False
    for w in rest:
        if skip: skip = False; continue
        if w in TAKES_VALUE: skip = tool not in ("pip", "pip3", "npm") or w in ("-i", "--index-url", "-r", "-c") and tool != "npm"; continue
        if w.startswith("-"): continue
        if not verb: verb = w; continue
        names.append(w)
    if tool == "npm" and not any(w in ("-g", "--global", "--location=global") for w in rest): return None, False
    if tool == "flatpak" and verb == "install" and len(names) > 1 and "." not in names[0]: names = names[1:]                   # the first is the name of the store
    if verb in adds and names: return Wanted(tool, names, system), True
    if verb in takes: return Wanted(tool, names, system, True), True
    return None, verb in REFRESH or tool in ("apt", "apt-get", "dnf", "yum", "zypper", "rpm-ostree", "snap") and verb in {"clean", "autoremove", "autoclean", "update"}


# --- what a command does, in words ------------------------------------------------------------------------------------------------------------

def _names(names: list[str], limit: int = 4) -> str:
    names = [re.sub(r"^\./|\.git$", "", n) for n in names]
    return ", ".join(names[:limit]) + (f" and {len(names) - limit} more" if len(names) > limit else "")


def _short(path: str) -> str:
    path = path.rstrip("/") or "/"
    return "your home folder" if path in ("~", "$HOME", "${HOME}") else "this folder" if path in (".", "./", "") else path


def _git(a: list[str]) -> str:
    p = plain(a)
    if not p: return "Uses Git"
    if p[0] == "clone" and len(p) > 1: return f"Downloads the project {_names([p[1].rstrip('/').split('/')[-1]])} from {host(p[1]) or p[1].split(':')[0].split('@')[-1]}"
    return {"pull": "Gets the newest version of a project", "checkout": f"Switches a project to {_names(p[1:2])}", "submodule": "Downloads the parts a project depends on", "push": "Uploads your changes", "commit": "Saves your changes in a project"}.get(p[0], f"Uses Git to {p[0]}")


def _systemctl(a: list[str]) -> str:
    p = plain(a); verb = p[0] if p else ""; what = _names([re.sub(r"\.service$", "", n) for n in p[1:]])
    return {"enable": f"Starts the service {what} with the computer" + (", and right away" if "--now" in a else ""), "disable": f"No longer starts the service {what} with the computer", "start": f"Starts the service {what}", "stop": f"Stops the service {what}",
            "restart": f"Restarts the service {what}", "status": f"Shows how the service {what} is doing", "daemon-reload": "Makes the system re-read its services", "reboot": "Restarts the computer", "poweroff": "Turns the computer off", "suspend": "Puts the computer to sleep"}.get(verb, "Manages services")


def _download(a: list[str]) -> str:
    where = address(a); name = where.rstrip("/").split("/")[-1].split("?")[0] if where else ""
    if any(re.match(r"-T$|--upload-file|-d$|--data|-F$|--form|--post-(?:data|file)", w) for w in a): return f"Sends data to {host(where) or 'a website'}"
    if not where: return "Talks to a website"
    return f"Downloads {name if name and '.' in name and name != host(where) and name != urlparse(where).hostname else 'something'} from {host(where)}"


SAYS = {
    "git": _git, "systemctl": _systemctl, "curl": _download, "wget": _download, "aria2c": _download,
    "cd": lambda a: f"Goes to {_short(plain(a)[0]) if plain(a) else 'your home folder'}",
    "mkdir": lambda a: f"Makes the folder {_names(plain(a))}", "touch": lambda a: f"Makes the file {_names(plain(a))}",
    "rm": lambda a: f"Deletes {_names([_short(p) for p in plain(a)])}", "rmdir": lambda a: f"Deletes the empty folder {_names(plain(a))}", "shred": lambda a: f"Destroys {_names(plain(a))} for good",
    "cp": lambda a: f"Copies {_names(plain(a)[:-1])} to {_short(plain(a)[-1])}" if len(plain(a)) > 1 else "Copies files", "mv": lambda a: f"Moves {_names(plain(a)[:-1])} to {_short(plain(a)[-1])}" if len(plain(a)) > 1 else "Moves files",
    "ln": lambda a: "Makes a link to a file", "chmod": lambda a: f"Allows {_names(plain(a)[1:]) or 'a file'} to run" if any("x" in w and w[:1] in "+aug" or re.fullmatch(r"0?7[57][57]", w) for w in a) else f"Changes who may use {_names(plain(a)[1:])}",
    "chown": lambda a: f"Changes the owner of {_names(plain(a)[1:])}", "tar": lambda a: f"{'Packs' if re.match(r'-?c', a[0] if a else '') or '--create' in a else 'Unpacks'} {_names([w for w in plain(a) if '.t' in w][:1]) or 'an archive'}",
    "unzip": lambda a: f"Unpacks {_names(plain(a)[:1])}", "7z": lambda a: "Packs or unpacks an archive", "echo": lambda a: "Prints a text", "printf": lambda a: "Prints a text", "cat": lambda a: f"Shows {_names(plain(a)) or 'a text'}",
    "tee": lambda a: f"Writes to {_names(plain(a))}", "sed": lambda a: f"Changes text in {_names(plain(a)[1:])}" if any(w.startswith("-i") for w in a) else "Changes text on the way", "grep": lambda a: "Searches in text", "awk": lambda a: "Picks parts out of text",
    "make": lambda a: "Builds a program from its source" if "install" not in a else "Installs the program that was built", "cmake": lambda a: "Gets a program ready to be built", "meson": lambda a: "Gets a program ready to be built", "ninja": lambda a: "Builds a program from its source", "cargo": lambda a: "Builds a program from its source",
    "docker": lambda a: f"Runs the container {_image(a)}" if "run" in a else "Manages containers", "podman": lambda a: f"Runs the container {_image(a)}" if "run" in a else "Manages containers", "distrobox": lambda a: "Works with a Linux box",
    "ffmpeg": lambda a: f"Converts {_names([a[a.index('-i') + 1]]) if '-i' in a[:-1] else 'a video or sound'}" + (f" to {_names(a[-1:])}" if a and not a[-1].startswith("-") else ""), "yt-dlp": lambda a: f"Downloads a video from {host(address(a)) or 'a website'}", "convert": lambda a: "Changes a picture", "magick": lambda a: "Changes a picture",
    "ssh": lambda a: f"Connects to {_names([w.split('@')[-1] for w in plain(a)[:1]])}", "scp": lambda a: "Copies files to or from another computer", "rsync": lambda a: f"Copies {_names(plain(a)[:-1])} to {_names(plain(a)[-1:])}", "ping": lambda a: f"Checks if {_names(plain(a)[-1:])} answers",
    "reboot": lambda a: "Restarts the computer", "poweroff": lambda a: "Turns the computer off", "shutdown": lambda a: "Restarts the computer" if "-r" in a else "Turns the computer off", "kill": lambda a: "Ends a program", "killall": lambda a: f"Ends {_names(plain(a))}", "pkill": lambda a: f"Ends {_names(plain(a)[-1:])}",
    "python": lambda a: _script("Python", a), "python3": lambda a: _script("Python", a), "node": lambda a: _script("Node", a), "java": lambda a: "Runs a Java program", "bash": lambda a: _script("", a), "sh": lambda a: _script("", a), "source": lambda a: f"Reads the settings in {_names(plain(a))}", ".": lambda a: f"Reads the settings in {_names(plain(a))}",
    "export": lambda a: "Sets a variable", "sleep": lambda a: f"Waits {_names(plain(a)[:1])} seconds", "ls": lambda a: "Lists files", "find": lambda a: "Searches for files" + (" and deletes them" if "-delete" in a else ""), "df": lambda a: "Shows how full the disks are", "du": lambda a: "Shows how big folders are", "top": lambda a: "Shows what is running", "htop": lambda a: "Shows what is running",
    "npm": lambda a: "Installs the parts a project needs" if {"install", "i", "ci"} & set(a) else "Runs a Node project", "yarn": lambda a: "Installs the parts a project needs", "pnpm": lambda a: "Installs the parts a project needs", "base64": lambda a: "Unscrambles text" if {"-d", "--decode", "-D"} & set(a) else "Scrambles text",
    "gsettings": lambda a: "Changes a desktop setting" if "set" in a else "Reads a desktop setting", "kwriteconfig6": lambda a: "Changes a KDE setting", "ujust": lambda a: f"Runs Bazzite's helper “{_names(plain(a)[:1])}”" if plain(a) else "Shows Bazzite's helpers", "xdg-open": lambda a: f"Opens {_names(plain(a))}", "notify-send": lambda a: "Shows a notification",
    "firewall-cmd": lambda a: "Changes the firewall", "usermod": lambda a: "Changes a user account", "useradd": lambda a: "Adds a user account", "passwd": lambda a: "Changes a password", "mount": lambda a: "Connects a disk", "umount": lambda a: "Disconnects a disk", "modprobe": lambda a: "Loads a driver", "dd": lambda a: "Copies raw data" + next((f" to {w[3:]}" for w in a if w.startswith("of=")), ""),
    "steam": lambda a: "Starts Steam", "umu-run": lambda a: "Runs a Windows program", "wine": lambda a: "Runs a Windows program", "clear": lambda a: "Clears the window", "exit": lambda a: "Ends", "true": lambda a: "Does nothing", "read": lambda a: "Waits for you to type something",
    "add-apt-repository": lambda a: f"Adds the package source {_names(plain(a)[:1])}", "gpg": lambda a: "Works with a signature key", "install": lambda a: f"Copies {_names(plain(a)[:-1])} into the system", "dconf": lambda a: "Changes desktop settings", "nmcli": lambda a: "Manages the network", "crontab": lambda a: "Changes what runs on a schedule",
}
GLYPHS = {"git": "download", "curl": "download", "wget": "download", "aria2c": "download", "yt-dlp": "film", "ffmpeg": "film", "rm": "trash", "rmdir": "trash", "shred": "trash", "mkdir": "folder", "cd": "folder", "cp": "folder", "mv": "folder", "tar": "package", "unzip": "package", "7z": "package", "systemctl": "gear", "make": "gear",
          "cmake": "gear", "docker": "package", "podman": "package", "ssh": "globe", "ping": "globe", "reboot": "restart", "shutdown": "power", "poweroff": "power", "firewall-cmd": "shield", "mount": "usb", "dd": "usb", "steam": "gamepad", "magick": "camera", "convert": "camera", "notify-send": "bell", "usermod": "user", "passwd": "key", "xdg-open": "arrow-out"}


def _script(kind: str, a: list[str]) -> str:
    p = plain(a)
    if ("-c" in a or not kind and p) and (inner := _inner(a)): return f"Runs a script from {host(inner)}"
    if "-c" in a or "-e" in a: return f"Runs a short {kind + ' ' if kind else ''}program"
    if "-m" in a[:-1]: return f"Runs the {kind} tool {a[a.index('-m') + 1]}"
    return f"Runs the {kind + ' ' if kind else ''}script {_names(p[:1])}" if p else f"Starts {kind or 'a shell'}"


def _inner(a: list[str]) -> str:
    """The address in bash -c "$(curl https://…)"."""
    found = re.search(r"(?:curl|wget)\b[^|;]*?(https?://[^\s)\"\'`]+)", " ".join(a))
    return found[1] if found else ""


def _image(a: list[str]) -> str:
    rest = a[a.index("run") + 1:]; skip = False
    for w in rest:
        if skip: skip = False; continue
        if w.startswith("-"): skip = w in ("-v", "-p", "-e", "--name", "--volume", "--publish", "--env", "--network", "--restart", "-w", "-u", "--device", "--gpus", "--mount", "--entrypoint"); continue
        return w.split("/")[-1]
    return ""


SHELLS = {"sh", "bash", "zsh", "dash", "fish", "ash", "ksh"}
RUNS = SHELLS | {"python", "python3", "perl", "ruby", "node", "php"}
SYSTEM = ("/", "/*", "/bin", "/boot", "/etc", "/home", "/lib", "/lib64", "/opt", "/root", "/sbin", "/sys", "/sysroot", "/usr", "/var", "/var/home", "/dev")
HOME = re.compile(r"^(~|\$HOME|\$\{HOME\}|/(var/)?home/[^/]+)/?\*?$")
DISK = re.compile(r"^/dev/(sd|nvme|vd|hd|mmcblk|mapper|disk|md)")
SECRETS = re.compile(r"\.ssh\b(?!/known_hosts)|\.gnupg|\.mozilla|\.aws/|/Local State|Login Data|cookies\.sqlite|\.config/(google-chrome|chromium|discord|BraveSoftware|Bitwarden)|ssfn|loginusers\.vdf|/etc/shadow|wallet\.dat|\.electrum|\.kdbx|kwalletd", re.I)


def _risks(text: str, simple: list[tuple[list[str], str]], depth: int = 0) -> list[Risk]:
    found: dict[str, Risk] = {}
    def add(level, title, why): found.setdefault(title, Risk(level, title, why))
    for words, _ in simple if depth < 3 else ():
        for inner in _nested(_bare(words)[0]):
            try: inside = _risks(inner, _simple(inner), depth + 1)
            except ValueError: continue
            for risk in inside: found.setdefault(risk.title, risk)
    before: list[str] = []
    last = ""
    for words, sign in simple:
        bare, admin = _bare(words)
        if not bare: before, last = [], sign; continue
        name, rest = os.path.basename(bare[0]), bare[1:]
        flags = "".join(w[1:] for w in rest if re.fullmatch(r"-[A-Za-z]+", w)); targets = plain(rest)
        if name in ("rm", "shred", "wipe") or name == "find" and "-delete" in rest:
            sweeping = "r" in flags.lower() or "--recursive" in rest or name == "find"
            for t in targets[:1] if name == "find" else targets:
                clean = re.sub(r"/+", "/", t); clean = clean if clean == "/" else clean.rstrip("/")
                if clean in SYSTEM or "--no-preserve-root" in rest: add("stop", "Deletes the whole system", f"“{' '.join(bare)[:60]}” removes everything on this computer. There is no undo.")
                elif HOME.match(t) and sweeping: add("stop", "Deletes all your files", "This removes everything in your home folder. There is no undo.")
                elif re.match(r"^\$\{?\w+\}?/?\*?$", t) and sweeping: add("care", "Deletes a folder whose name is not in the command", "If that name happens to be empty, much more than intended may be deleted.")
                elif sweeping and re.match(r"^(~|\$HOME)/(Documents|Pictures|Music|Videos|Desktop|Downloads)\b", t): add("care", f"Deletes files in {t.split('/')[1]}", "They do not go to the trash. They are gone.")
        if name in ("mkfs", "wipefs", "sgdisk", "fdisk", "parted", "sfdisk", "blkdiscard", "cryptsetup") or name.startswith("mkfs."): add("stop", "Erases a disk", "Commands like this set up a disk from scratch. Whatever is on it is lost, and one wrong letter hits the wrong disk.")
        if name == "dd" and any(w.startswith("of=/dev/") and DISK.match(w[3:]) for w in rest): add("stop", "Overwrites a whole disk", "Everything on that disk is lost, and one wrong letter hits the wrong disk.")
        for i, w in enumerate(words[:-1]):
            if w in (">", ">>") and DISK.match(words[i + 1]): add("stop", "Overwrites a whole disk", "Everything on that disk is lost.")
        if name in ("chmod", "chown", "chgrp") and ("R" in flags or "--recursive" in rest) and any(re.sub(r"/+$", "", t) in SYSTEM or t == "/" for t in targets[1:]): add("stop", "Breaks who owns the system", "Changing this for all system files at once leaves a computer that no longer starts properly.")
        if last == "|" and name in RUNS and not [t for t in targets if t != "-"]:
            source = address(before)
            if source.startswith("http://"): add("stop", "Runs a script from an unprotected address", "Without https, anyone on the way can swap the script for their own.")
            elif source: add("care", f"Runs a script from {host(source)}", "It is downloaded and run in one go, and may do anything you can do. Only go on if you trust that website.")
            elif before and os.path.basename(before[0]) in ("base64", "xxd", "openssl", "rev", "tr"): add("stop", "Hides what it runs", "The real command is scrambled, so that you do not see it. Honest instructions do not do that.")
        if name in RUNS and "-c" in rest and _inner(rest): add("care", f"Runs a script from {host(_inner(rest))}", "It is downloaded and run in one go, and may do anything you can do. Only go on if you trust that website.")
        if name in SHELLS | {"source", "."} and re.search(r"<\(\s*(curl|wget)", text): add("care", "Runs a script from the internet", "It is downloaded and run in one go, and may do anything you can do. Only go on if you trust where it comes from.")
        if name == "setenforce" and rest[:1] in (["0"], ["permissive"]): add("care", "Switches off a protection of the system", "SELinux keeps programs from doing what they should not. It is off until the next restart.")
        if name == "systemctl" and {"disable", "stop", "mask"} & set(rest) and any("firewalld" in w for w in rest) or name in ("iptables", "nft") and ("F" in flags or "flush" in rest): add("care", "Switches off the firewall", "Other devices in your network could then reach programs on this computer.")
        if name == "rpm-ostree" and "override" in rest or name == "bootc" and "switch" in rest: add("care", "Swaps parts of the system", "Fortnite's anti-cheat only accepts the original kernel. You can go back in Shield.")
        if name == "rpm-ostree" and any(w.startswith("kargs") for w in rest) or name in ("grub2-mkconfig", "grubby"): add("care", "Changes how the computer starts", "A wrong setting here can keep it from starting. Shield can go back one version.")
        if name in ("nc", "ncat", "socat") and any(w in rest for w in ("-e", "-c")) or "exec:" in " ".join(rest).lower() and name == "socat": add("stop", "Opens this computer to someone else", "This hands control over to another computer. It is what attackers do.")
        if name in ("curl", "wget", "nc", "scp", "rsync", "tar", "zip", "cat") and SECRETS.search(" ".join(rest)) and (name in ("curl", "wget", "nc", "scp", "rsync") or sign == "|"): add("stop", "Reads your passwords or keys", "It takes files that hold passwords, keys or logins, and passes them on.")
        if name == "tee" and "authorized_keys" in " ".join(rest) or re.search(r">>?\s*\S*authorized_keys", text): add("stop", "Lets someone log in from outside", "It adds a key that lets another person into this computer.")
        if name == "usermod" and "docker" in rest or name == "visudo" or re.search(r"NOPASSWD", text): add("care", "Gives more power without a password", "Programs could then change the system without asking you.")
        before, last = bare, sign
    if re.search(r":\s*\(\)\s*\{\s*:\s*\|\s*:", text) or re.search(r"(\w+)\(\)\s*\{\s*\1\s*\|\s*\1\s*&", text): add("stop", "Freezes the computer", "This starts copies of itself until nothing works any more.")
    if re.search(r"/dev/(tcp|udp)/", text): add("stop", "Opens this computer to someone else", "This hands control over to another computer. It is what attackers do.")
    if re.search(r"\beval\b.*(base64|\\x[0-9a-f]{2})", text) or re.search(r"(\\x[0-9a-f]{2}){12}", text): add("stop", "Hides what it runs", "The real command is scrambled, so that you do not see it. Honest instructions do not do that.")
    if re.search(r"[A-Za-z0-9+/]{160,}={0,2}", text) and "base64" in text: add("stop", "Hides what it runs", "The real command is scrambled, so that you do not see it. Honest instructions do not do that.")
    if re.search(r"[\u202a-\u202e\u2066-\u2069]", text): add("stop", "Contains invisible characters", "They make a command look different from what it does.")
    if re.search(r"xn--|https?://[^\s/]*[^\x00-\x7f]", text): add("care", "Has a website address with look-alike letters", "Such addresses pretend to be another website. Compare it letter by letter.")
    return sorted(found.values(), key=lambda r: r.level != "stop")


def look_over(text: str) -> list[Risk]:
    """Only the risks. For whole script files, which are full of things that this reader cannot follow."""
    found: dict[str, Risk] = {}
    joined = re.sub(r"\\\n\s*", " ", text)
    for line in joined.split("\n")[:20000]:
        line = line.strip()
        if not line or line.startswith("#") or len(line) > 4000: continue
        try: simple = _simple(line)
        except ValueError: simple = []
        for risk in _risks(line, simple): found.setdefault(risk.title, risk)
    return sorted(found.values(), key=lambda r: r.level != "stop")


# --- the one to call -----------------------------------------------------------------------------------------------------------------------------

ASKS = {"read", "nano", "vim", "vi", "nvim", "less", "more", "top", "htop", "btop", "ssh", "fzf", "mc", "passwd", "visudo", "python", "python3", "node", "mysql", "psql", "ujust", "gdb", "nmtui", "ranger", "tmux", "screen", "lynx", "w3m", "neofetch", "fastfetch", "cmatrix"}


def read(text: str) -> Reading:
    out = Reading(text=tidy(text))
    if not out.text: return out
    try: simple = _simple(out.text)
    except ValueError:
        out.error = "A quotation mark is missing at one end."
        out.risks = _risks(out.text, [])
        return out
    packages = other = 0
    flat: list[tuple[list[str], str]] = []
    for words, sign in simple:                                                      # sh -c '…' does what is inside
        bare, admin = _bare(words); inner = _nested(bare) if bare and os.path.basename(bare[0]) in SHELLS and any(re.fullmatch(r"-[a-z]*c", w) for w in bare) and not _inner(bare) else []
        out.admin = out.admin or admin
        try: flat += _simple(inner[0]) if inner else [(words, sign)]
        except ValueError: flat.append((words, sign))
    whole, simple = simple, flat
    for i, (words, sign) in enumerate(simple):
        bare, admin = _bare(words)
        out.admin = out.admin or admin
        if not bare: continue
        name, rest = os.path.basename(bare[0]), bare[1:]
        clean = [w for j, w in enumerate(rest) if w not in (">", ">>", "<", "<<", "<<<", "2", "1") and (j == 0 or rest[j - 1] not in (">", ">>", "<", "<<", "<<<"))]
        wanted, about = _packages(bare)
        if about:
            packages += 1
            if wanted and wanted.names:
                out.wanted.append(wanted)
                out.steps.append(Step(f"{'Removes' if wanted.remove else 'Installs'} {_names(wanted.names)}", "trash" if wanted.remove else "package", name))
            elif not wanted: out.steps.append(Step("Looks for updates" if set(rest) & {"update", "refresh", "makecache", "check-update"} and name not in ("flatpak", "brew") else "Installs updates" if set(rest) & REFRESH or name in PACMAN else "Tidies up", "update", name))
            continue
        if not re.fullmatch(r"[\w.+@$~/-]+", bare[0]) or not re.search(r"\w", name): continue
        other += name not in ("cd", "true", "clear", "echo", "exit")
        piped = i > 0 and simple[i - 1][1] == "|"
        if piped and name in RUNS and not plain(rest): out.steps.append(Step("Runs it", "warning", name)); continue
        if bare[0].startswith(("./", "/", "~/", "../")) and name not in SAYS: words_ = f"Runs {_names([name])}"
        else:
            try: words_ = SAYS[name](clean) if name in SAYS else f"Runs {name}"
            except (IndexError, ValueError): words_ = f"Runs {name}"
        out.steps.append(Step(words_, GLYPHS.get(name, "terminal"), name))
        out.asks = out.asks or name in ASKS and not (name in RUNS and plain(rest)) or name == "distrobox" and "enter" in rest
        for j, w in enumerate(words[:-1]):
            if w in (">", ">>") and not words[j + 1].startswith(("/dev/null", "&")): out.steps.append(Step(f"Writes to {_short(words[j + 1])}", "folder", ">"))
    out.risks = _risks(out.text, whole)
    out.only_installs = packages > 0 and other == 0 and any(not w.remove for w in out.wanted)
    out.name = _name(out, simple)
    return out


PLUMBING = {"rm", "cp", "mv", "ln", "dd", "tar", "unzip", "7z", "chmod", "chown", "systemctl", "mount", "umount", "kill", "killall", "pkill", "find", "mkdir", "touch", "modprobe", "usermod", "useradd", "install", "sed", "awk", "shred", "reboot", "poweroff", "shutdown", "gsettings", "ssh", "ping", "make"}


def _site(where: str) -> str:
    """https://get.docker.com → Docker, https://raw.githubusercontent.com/Homebrew/… → Homebrew"""
    parts = [p for p in urlparse(where).path.split("/") if p]
    if host(where) in ("raw.githubusercontent.com", "github.com", "gitlab.com") and parts: return _pretty(parts[1] if len(parts) > 1 and parts[1].lower() not in ("install", "installer", "scripts", "dotfiles") else parts[0])
    names = host(where).split(".")
    return _pretty(names[-2] if len(names) > 1 else names[0])


def _name(out: Reading, simple: list[tuple[list[str], str]]) -> str:
    """A name for the app: the program, not the plumbing around it."""
    if out.wanted and out.wanted[0].names:
        first = out.wanted[0].names[0]
        if out.wanted[0].tool == "flatpak": return _pretty(first.rsplit(".", 1)[-1])
        return _pretty(re.sub(r"(?i)[-_]?[\d.]*[-_.](x86_64|amd64|noarch)?\.?(rpm|deb)$", "", first.split("/")[-1]) if "://" in first else first)
    where = next((address(_bare(w)[0]) or _inner(w) for w, _ in simple if address(_bare(w)[0]) or _inner(w)), "")
    if where and any(r.title.startswith("Runs a script from") for r in out.risks): return _site(where)
    for words, _ in reversed(simple):
        bare, _admin = _bare(words)
        if not bare: continue
        name, rest = os.path.basename(bare[0]), plain(bare[1:])
        if name in ("cd", "echo", "true", "sleep", "clear", "tee", "grep", "exit", "read", "source", "export"): continue
        if name in RUNS and rest: return _pretty(re.sub(r"\.\w+$", "", os.path.basename(rest[0])))
        if name == "ujust" and rest: return _pretty(rest[0])
        if name == "git" and "clone" in rest: return _pretty(rest[-1].rstrip("/").split("/")[-1].removesuffix(".git"))
        if name in ("docker", "podman") and "run" in rest: return _pretty(_image(bare[1:]).split(":")[0])
        if name in PLUMBING and out.steps:
            said = out.steps[-1].text
            return said if len(said) <= 30 else said[:29].rsplit(" ", 1)[0]
        return NAMES.get(name) or _pretty(re.sub(r"\.(sh|py|AppImage|bin|run)$", "", name))
    return ""


NAMES = {"yt-dlp": "Video download", "ffmpeg": "Convert video", "magick": "Convert picture", "convert": "Convert picture", "curl": "Download", "wget": "Download", "aria2c": "Download"}


def _pretty(word: str) -> str:
    word = re.sub(r"[-_.]+", " ", word.split("@")[0].split("/")[-1]).strip()
    return word[:1].upper() + word[1:] if word.islower() or word[:1].islower() else word
