"""Runs in the installer, before anything else. Turns the answers that "Stipple Setup" left into lines for the installer.

The rule: only empty room is ever used, on the one disk that this program worked on. When anything does not look the way it should, the disk question
stays open and the installer asks a person. Without answers (a USB stick) everything stays open.
"""
import json
import os
import re
import subprocess

MEDIUM, OUT = os.environ.get("STIPPLE_MEDIUM", "/run/install/repo"), os.environ.get("STIPPLE_OUT", "/tmp/stipple.ks")
GB = 10 ** 9


def disks() -> list:
    return json.loads(subprocess.run(["lsblk", "--json", "--bytes", "--output", "NAME,TYPE,PTTYPE,PTUUID,PARTUUID,START,SIZE,LABEL,FSTYPE,RO"], capture_output=True, text=True, check=True).stdout)["blockdevices"]


def largest_gap(disk: dict) -> int:
    """The largest empty stretch, in bytes. START counts in 512 bytes, also on disks with larger sectors."""
    used = sorted((int(p["start"]) * 512, int(p["start"]) * 512 + int(p["size"])) for p in disk.get("children") or [])
    end, best = 1 << 20, 0
    for start, stop in used: best = max(best, start - end); end = max(end, stop)
    return max(best, int(disk["size"]) - (1 << 20) - end)


def storage(a: dict, found: list) -> tuple[list[str], str]:
    """Lines for the disk, or none and the reason."""
    part, table = str(a.get("partition", "")).lower(), str(a.get("disk", "")).lower()
    hits = [d for d in found if d.get("type") == "disk" and any((p.get("partuuid") or "").lower() == part for p in d.get("children") or [])] if part else []
    if len(hits) != 1: return [], f"the installer's partition is on {len(hits)} disks"
    disk = hits[0]
    if (disk.get("ptuuid") or "").lower() != table: return [], "this is another disk than the one in the answers"
    if disk.get("pttype") != "gpt" or disk.get("ro") in (True, "1"): return [], "this disk can't be used"
    if not re.fullmatch(r"[a-z]+[a-z0-9]*", disk["name"]): return [], "a strange name for a disk"
    room, freed = largest_gap(disk), int(a.get("freed", 0))
    if freed < 40 * GB or room < freed * 0.98: return [], f"{room // GB} GB are empty, not {freed // GB}"
    return [f"ignoredisk --only-use={disk['name']}", "clearpart --none", "autopart --type=btrfs --noswap"], ""


def person(a: dict) -> list[str]:
    out = []; text = lambda name: str(a.get(name, ""))
    if re.fullmatch(r"[a-z]{2,3}_[A-Z]{2}\.UTF-8", text("language")): out.append(f"lang {text('language')}")
    keys = text("keyboard").split(",")                                                       # two of them where the letters are not Latin ones: "us,ru"
    if len(keys) < 3 and all(re.fullmatch(r"[a-z]{2,8}( \([A-Za-z0-9_-]+\))?", k) for k in keys): out.append("keyboard --xlayouts=" + ",".join(f"'{k}'" for k in keys) + (" --switch='grp:alt_shift_toggle'" if len(keys) > 1 else ""))
    if re.fullmatch(r"[A-Za-z]+(/[A-Za-z0-9_+-]+){1,2}", text("timezone")): out.append(f"timezone {text('timezone')} --utc")
    if re.fullmatch(r"[a-z_][a-z0-9_-]{0,30}", text("name")) and text("name") != "root" and re.fullmatch(r"\$6\$[./A-Za-z0-9]{8,16}\$[./A-Za-z0-9]{86}", text("password")):
        full = re.sub(r"[^\w .'-]", "", text("full")).replace("'", "")[:60].strip()
        out += [f"user --name={text('name')} --groups=wheel --password={text('password')} --iscrypted" + (f" --gecos='{full}'" if full else ""), "rootpw --lock"]
    return out


def main() -> None:
    lines, why = [], ""
    try:
        with open(f"{MEDIUM}/stipple/answers.json", encoding="utf-8-sig") as f: a = json.load(f)
        lines, (disk, why) = person(a), storage(a, disks())
        lines += disk
        if disk and len(lines) == 8: lines += ["firstboot --disable", "reboot"]              # everything is answered: no questions, and a restart at the end
    except FileNotFoundError: why = "no answers: this is a normal installation"
    except Exception as e: why = f"the answers can't be used: {e!r}"                          # whatever it is: a person decides then
    print(why or "installing next to Windows"); print(*(re.sub(r"--password=\S+", "--password=…", l) for l in lines), sep="\n")
    with open(OUT, "w") as f: f.write("\n".join(lines) + "\n")


main()
