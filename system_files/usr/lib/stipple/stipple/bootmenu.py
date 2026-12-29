"""Writes the menu that shows up when the computer starts. Runs as root (see /usr/libexec/stipple/boot-setup).

Bazzite's own boot configuration stays as it is. It reads one extra file, custom.cfg, and that is where ours comes in:

    custom.cfg            a marked line that loads the next one
    stipple/start.cfg     opens our menu; Escape leads back to the original list
    stipple/menu.cfg      Stipple, Windows, More
    stipple/more.cfg      older versions, BIOS, turn off

Our menu names the versions of the system by itself, because GRUB lists them only once per start. An update after our menu was written would make it
wrong, so it checks that the original list is still the one it was made from. If not, the original list is shown, which is always right. That is only the
way out: normally "updated" has written the new version into our menu before the computer turned off (stipple-boot-update.service).

"Windows" does not start Windows from here. It starts our kernel for a second, which tells the computer "next time, Windows" and restarts it. Windows then
starts exactly as it would without us, so BitLocker and strict anti-cheats have nothing to complain about.
"""
from __future__ import annotations

import contextlib
import json
import os
import pathlib
import re
import shutil
import subprocess

from . import boots, leftover

ROOT = pathlib.Path("/")
THEMES = "usr/share/stipple/grub"
FLAG = "run/stipple/windows"
BEGIN, END = "# >>> stipple", "# <<< stipple"
HOOK = f"""{BEGIN}
if [ -f $prefix/stipple/start.cfg ]; then source $prefix/stipple/start.cfg; fi
{END}
"""


def at(path: str) -> pathlib.Path: return ROOT / path.lstrip("/")


def kernels() -> list[dict]:
    """The versions of Stipple that can start, newest first, as the boot loader sees them."""
    found = []
    for file in at("/boot/loader/entries").glob("*.conf") if at("/boot/loader/entries").is_dir() else ():
        e: dict = {}
        for line in file.read_text(errors="replace").splitlines():
            key, _, value = line.strip().partition(" ")
            if key and not key.startswith("#"): e[key] = (e[key] + " " + value.strip()) if key in e and key in ("initrd", "options") else value.strip()
        if e.get("linux"): found.append({**e, "file": file.name})
    number = lambda e: [int(n) for n in re.findall(r"\d+", e.get("version", "0"))] or [0]
    return sorted(found, key=number, reverse=True)


def _word(text: str) -> bool:
    """Safe to write into the boot loader's script as it is."""
    return re.fullmatch(r"[A-Za-z0-9_./:=,+@%~^-]+", text) is not None


def quoted(text: str) -> str:
    """Words for the boot loader's script. $names stay names, like in the original entries."""
    return " ".join(w if _word(w) or re.fullmatch(r"\$[A-Za-z_]+", w) else "'" + w.replace("'", "'\\''") + "'" for w in text.split())


def begin(kernel: dict, more: str = "", indent: str = "  ") -> str:
    """Start this version of Stipple."""
    lines = [f"linux {quoted(kernel['linux'])} {quoted(kernel.get('options', ''))}{' ' + more if more else ''}"]
    if kernel.get("initrd"): lines.append(f"initrd {quoted(kernel['initrd'])}")
    return "\n".join(indent + line for line in lines)


def hands_over(version: dict) -> bool:
    """Does this version have the small program that passes on to Windows? One from before Stipple (plain Bazzite) does not."""
    tree = re.search(r"(?:^|\s)ostree=(/\S+)", version.get("options", ""))
    return at((tree[1] if tree else "") + "/usr/lib/dracut/modules.d/90stipple/stipple-start.sh").is_file()


def to_windows(windows: boots.Entry, uuid: str, kernel: dict | None, direct: bool) -> str:
    """What the line "Windows" does."""
    path = windows.path.replace("\\", "/")
    straight = f"  search --no-floppy --fs-uuid --set=root {uuid}\n  chainloader {path}" if _word(uuid) and _word(path) else ""
    if kernel and not (direct and straight): return begin(kernel, f"rdinit=/stipple-start stipple.start=windows:{windows.number}")
    return straight or "  fwsetup"


def same_list(kernel: dict) -> str:
    """A file that is only there while the original list has not changed. An update writes a new list next to the old one and then switches over."""
    link = at("/boot/loader")
    if not link.is_symlink(): return kernel["linux"]
    return f"{'/boot' if kernel['linux'].startswith('/boot/') else ''}/{os.readlink(link).strip('/')}/entries/{kernel['file']}"


def looks(modes: list[tuple[str, str]]) -> str:
    """Try the screen's own size first. Pictures that are too big for the screen would hang over its edge."""
    return "\n".join(f'  if [ -z "$look" ]; then set gfxmode={mode}; if terminal_output gfxterm; then set look={size}; fi; fi' for mode, size in modes)


def files(settings: dict, windows: boots.Entry | None, uuid: str = "", versions: list[dict] = (), direct: bool = False, modes=(("auto", "1"),)) -> dict[str, str]:
    """The files, or only the first when there is no menu to show."""
    if not windows or not settings["menu"] or not versions:
        # nothing to choose from: a dark screen until the system starts; Escape or Shift shows the original list
        return {"start.cfg": "# Written by Stipple. Changes here are overwritten.\nif [ \"$timeout\" = 1 -o \"$timeout\" = 5 ]; then set timeout_style=hidden; set timeout=1; fi\n"}
    wait = max(1, min(int(settings["wait"]), 120))
    start = f"""# Written by Stipple (Dual boot). Changes here are overwritten.
if [ ! -f {quoted(same_list(versions[0]))} -o ! -f {quoted(versions[0]['linux'])} ]; then
  # updated since this was written: the original list knows better
  set timeout_style=menu
  set timeout={wait}
elif [ "$grub_platform" = "efi" -a -z "$stipple_seen" ]; then
  set stipple_seen=1
  set stipple_default="$default"
  export stipple_seen stipple_default
  configfile $prefix/stipple/menu.cfg
  # back here with Escape: the original list, without hurry
  unset theme
  set timeout_style=menu
  set timeout=-1
fi
"""
    newest = begin(versions[0])
    if len(versions) > 1:
        # after an update that did not start three times, the original configuration asks for the one before
        newest = f"""  if [ "$stipple_default" = 1 ]; then
{begin(versions[1], indent="    ")}
  else
{begin(versions[0], indent="    ")}
  fi"""
    menu = f"""# Written by Stipple (Dual boot). Changes here are overwritten.
set timeout_style=menu
set timeout={wait}
set default={settings['default']}
set stipple="Stipple"
set windows="Windows"
set more="More: older versions and BIOS"
insmod all_video
insmod gfxterm
insmod gfxmenu
insmod png
set look=""
if loadfont unicode; then
  set gfxpayload=keep
{looks(modes)}
fi
if [ -n "$look" -a -f $prefix/stipple/look-$look/theme.txt ]; then
  # the names are pictures in this look
  set theme=$prefix/stipple/look-$look/theme.txt
  set stipple=" "
  set windows=" "
  set more=" "
fi
menuentry "$stipple" --class stipple --id stipple {{
{newest}
}}
menuentry "$windows" --class windows --id windows {{
{to_windows(windows, uuid, next(filter(hands_over, versions), None), direct)}
}}
menuentry "$more" --class more --id more {{
  configfile $prefix/stipple/more.cfg
}}
"""
    older = "\n".join(f"menuentry '{re.sub(chr(39) + '|[^ -~]', '', e.get('title', 'Stipple'))}' {{\n{begin(e)}\n}}" for e in versions)
    more = f"""# Written by Stipple. Plain text, because these names come from the system.
unset theme
set timeout=-1
set color_normal=light-gray/black
set color_highlight=black/light-gray
{older}
menuentry "BIOS settings" {{
  fwsetup
}}
menuentry "Turn off" {{
  halt
}}
"""
    return {"start.cfg": start, "menu.cfg": menu, "more.cfg": more}


def screens() -> list[tuple[str, str]]:
    """The sizes to try, each with the pictures that fit it: the biggest connected screen, full HD, and whatever the computer comes up with."""
    best = (0, 0)
    for card in at("/sys/class/drm").glob("card*-*") if at("/sys/class/drm").is_dir() else ():
        try:
            if (card / "status").read_text().strip() != "connected": continue
            mode = re.match(r"(\d+)x(\d+)$", ((card / "modes").read_text().split() or [""])[0])
        except OSError: continue
        if mode and int(mode[2]) > best[1]: best = (int(mode[1]), int(mode[2]))
    fit = "2" if best[1] >= 1900 else "1.5" if best[1] >= 1300 else "1"
    own = [(f"{best[0]}x{best[1]}", fit)] if best[1] >= 720 and best != (1920, 1080) else []
    return [*own, ("1920x1080", "1"), ("auto", "1")]


@contextlib.contextmanager
def writable():
    """/boot is read-only on some installs."""
    again = False
    if ROOT == pathlib.Path("/"):
        for line in pathlib.Path("/proc/mounts").read_text().splitlines():
            parts = line.split()
            if len(parts) > 3 and parts[1] == "/boot" and "ro" in parts[3].split(","): again = True
        if again: subprocess.run(["mount", "-o", "remount,rw", "/boot"], check=True)
    try: yield
    finally:
        if again: subprocess.run(["mount", "-o", "remount,ro", "/boot"])


def _put(path: pathlib.Path, text: str) -> None:
    if path.is_file() and path.read_text(errors="replace") == text: return
    temporary = path.with_name(path.name + ".new")
    with open(temporary, "w") as f: f.write(text); f.flush(); os.fsync(f.fileno())
    temporary.replace(path)


def hooked(old: str) -> str:
    """custom.cfg with our lines in it, whatever else is there."""
    kept = re.sub(rf"{re.escape(BEGIN)}.*?{re.escape(END)}\n?", "", old, flags=re.S)
    if kept and not kept.endswith("\n"): kept += "\n"
    return kept + HOOK


def write(settings: dict, windows: boots.Entry | None, uuid: str, direct: bool = False) -> None:
    grub = at("/boot/grub2")
    if not grub.is_dir(): raise boots.Trouble("This system does not start with GRUB, so the menu cannot be changed.")
    modes = screens()
    new = files(settings, windows, uuid, kernels(), direct, modes)
    mine = grub / "stipple"
    with writable():
        mine.mkdir(exist_ok=True)
        wanted = {size for _, size in modes} if "menu.cfg" in new else set()
        for size in sorted(wanted):
            source, look = at(THEMES) / size, mine / f"look-{size}"
            if not source.is_dir(): continue
            mark = _print(source)
            if (look / "from").is_file() and (look / "from").read_text() == mark: continue
            fresh = mine / "look.new"
            shutil.rmtree(fresh, ignore_errors=True); shutil.copytree(source, fresh); (fresh / "from").write_text(mark)
            shutil.rmtree(look, ignore_errors=True); fresh.replace(look)
        for name, text in new.items(): _put(mine / name, text)
        for old in mine.glob("*.cfg"):
            if old.name not in new: old.unlink()
        for old in mine.glob("look*"):
            if old.name.removeprefix("look-") not in wanted: shutil.rmtree(old)
        custom = grub / "custom.cfg"
        _put(custom, hooked(custom.read_text(errors="replace") if custom.is_file() else ""))


def _print(folder: pathlib.Path) -> str:
    import hashlib
    h = hashlib.sha256()
    for f in sorted(folder.rglob("*")) if folder.is_dir() else ():
        if f.is_file(): h.update(f.name.encode() + f.read_bytes())
    return h.hexdigest()[:16]


def refresh() -> None:
    """After every start: is Windows still there, and does the menu still know the right version?"""
    if not at("/sys/firmware/efi").is_dir(): return
    try: leftover.tidy()
    except OSError as e: print(f"The installer's start files are still there: {e}")          # only untidy, the menu matters more
    listed = boots.firmware()
    if not listed.entries: raise boots.Trouble("This computer does not say which systems it knows. The menu stays as it is.")
    windows = listed.windows
    uuid = next((p.uuid for d in boots.disks() for p in d["parts"] if windows and p.part and p.part == windows.partition), "")
    flag = at(FLAG)
    if windows: flag.parent.mkdir(parents=True, exist_ok=True); flag.write_text(windows.number + "\n"); flag.chmod(0o755)    # os.stipple.towindows.desktop shows up only when this can be "run"
    else: flag.unlink(missing_ok=True)
    try: direct = json.loads(at(boots.SETTINGS).read_text()).get("direct") is True
    except (OSError, ValueError, AttributeError): direct = False
    write(boots.settings(), windows, uuid, direct)


def updated() -> None:
    """While the computer shuts down: has it just switched to an update? Then the menu learns about the new version now, not after the next start."""
    start = at("/boot/grub2/stipple/start.cfg"); known = kernels()
    if known and (start.parent / "menu.cfg").is_file() and quoted(same_list(known[0])) not in start.read_text(errors="replace"): refresh()


def save(menu: bool, wait: int, default: str) -> None:
    file = at(boots.SETTINGS)
    try: old = json.loads(file.read_text())
    except (OSError, ValueError): old = {}
    file.parent.mkdir(parents=True, exist_ok=True)
    _put(file, json.dumps({**(old if isinstance(old, dict) else {}), "menu": menu, "wait": max(1, min(wait, 120)), "default": default if default in ("stipple", "windows") else "stipple"}) + "\n")
    file.chmod(0o644)
    refresh()


def first() -> None:
    """Stipple back to the front of the firmware's list."""
    f = boots.firmware()
    if not f.stipple: raise boots.Trouble("Stipple is not in the list of this computer.")
    order = [f.stipple.number, *[n for n in f.order if n != f.stipple.number]]
    if subprocess.run(["efibootmgr", "-q", "-o", ",".join(order)]).returncode: raise boots.Trouble("The computer did not take the new order.")


def main(argv: list[str]) -> int:
    try:
        match argv:
            case ["refresh"]: refresh()
            case ["updated"]: updated()
            case ["first"]: first()
            case ["room"]: leftover.give_back()
            case ["menu", ("on" | "off") as on, wait, ("stipple" | "windows") as default] if wait.isdigit(): save(on == "on", int(wait), default)
            case _: print("usage: boot-setup refresh | updated | first | room | menu on|off SECONDS stipple|windows"); return 2
    except boots.Trouble as e: print(e); return 1
    except (OSError, subprocess.CalledProcessError) as e: print(f"That did not work: {e}"); return 1
    return 0
