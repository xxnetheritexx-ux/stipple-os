#!/usr/bin/python3
"""places.py: writes windows/data/places.txt, which turns Windows' names for language, keyboard and time zone into Linux' names.

Run it where PyQt6 and the system's own lists are (in the finished image). L = a language the system has, K = a keyboard, Z = a time zone, N = a name that is taken.
"""
import pathlib
import re
import subprocess
import sys

KEYBOARDS = """
00000401 us,ara|00000402 us,bg|00020402 us,bg (phonetic)|00030402 us,bg|00000404 us|00000804 cn|00000405 cz|00010405 cz (qwerty)|00020405 cz (qwerty)|00000406 dk|00000407 de|00010407 de|00000807 ch|0000100c ch (fr)|0000046e ch (fr)
00000408 us,gr|00000409 us|00010409 us (dvorak)|00020409 us (intl)|00030409 us (dvorak-l)|00040409 us (dvorak-r)|00000809 gb|00000452 gb (extd)|00000491 gb (extd)|00004009 in (eng)|00001809 ie|0000040a es|0001040a es|0000080a latam
0000040b fi|0001083b fi (smi)|0000040c fr|0000080c be|00000813 be|0001080c be|00000c0c ca (fr-legacy)|00001009 ca|00011009 ca (multix)|0000040d us,il|0002040d us,il|0000040e hu|0001040e hu (qwerty)|0000040f is|00000410 it|00010410 it
00000411 jp|00000412 kr|00000413 nl|00000414 no|0000043b no (smi)|00000415 pl|00010415 pl (qwertz)|00000416 br|00010416 br|00000816 pt|00000418 ro|00010418 ro (std)|00020418 ro|00000419 us,ru|00010419 us,ru (typewriter)|00020419 us,ru (phonetic)
0000041a hr|0000041b sk|0001041b sk (qwerty)|0000041c al|0000041d se|0000083b se (smi)|0000041e us,th|0000041f tr|0001041f tr (f)|00000420 us,pk|00000422 us,ua|00020422 us,ua|00000423 us,by|00000424 si|00000425 ee|00000426 lv|00010426 lv|00020426 lv
00000427 lt|00010427 lt|00020427 lt (std)|00000429 us,ir|00050429 us,ir|0000042a vn|0000042b us,am (eastern)|0002042b us,am (phonetic)|0000042c az|0000042f us,mk|0001042f us,mk|00000437 us,ge|00000439 us,in|0000043a mt|0000043f us,kz|00000440 us,kg
00000442 tm|00000443 uz (latin)|00000843 us,uz|00000444 us,ru (tt)|00000445 us,in (ben)|00000438 fo|00000450 us,mn|0000081a rs (latin)|00000c1a us,rs|0000141a ba|0000201a us,rs|00001409 us|00000481 us|00000461 us,np|00000454 us,la|00000453 us,kh
"""


def layouts() -> set[str]:
    """Everything that this system's keyboard list knows, as "de" or "de (nodeadkeys)"."""
    known, part = set(), ""
    for line in pathlib.Path("/usr/share/X11/xkb/rules/evdev.lst").read_text().splitlines():
        if line.startswith("!"): part = line[1:].strip()
        elif part == "layout" and line.strip(): known.add(line.split()[0])
        elif part == "variant" and (m := re.match(r"\s*(\S+)\s+(\S+?):", line)): known.add(f"{m[2]} ({m[1]})")
    return known


def main() -> None:
    from PyQt6.QtCore import QLocale, QTimeZone
    out, known = [], layouts()
    for name in sorted({m[1] for l in subprocess.run(["locale", "-a"], capture_output=True, text=True).stdout.split() if (m := re.fullmatch(r"([a-z]{2,3}_[A-Z]{2})\.utf8", l))}): out.append(f"L|{name}")
    for item in KEYBOARDS.replace("\n", "|").split("|"):
        if not item.strip(): continue
        code, layout = item.strip().split(" ", 1); wrong = [l for l in layout.split(",") if l not in known]
        if wrong: raise SystemExit(f"{code}: this system has no keyboard {wrong}")
        out.append(f"K|{code}|{layout}")
    zones = {bytes(QTimeZone.ianaIdToWindowsId(z)).decode() for z in QTimeZone.availableTimeZoneIds()} - {""}
    places = {QLocale.territoryToCode(t): t for t in QLocale.Country}; names = {bytes(z).decode() for z in QTimeZone.availableTimeZoneIds()}
    for zone in sorted(zones):
        usual = bytes(QTimeZone.windowsIdToDefaultIanaId(zone.encode())).decode()
        if usual not in names: raise SystemExit(f"no time zone for {zone}: {usual}")
        out.append(f"Z|{zone}||{usual}")
        for code, place in sorted(places.items()):
            if len(code) == 2 and (there := bytes(QTimeZone.windowsIdToDefaultIanaId(zone.encode(), place)).decode()) and there != usual and there in names: out.append(f"Z|{zone}|{code}|{there}")
    taken = set()                                                                # names that the system uses itself: nobody can be called that
    for f in ("/etc/passwd", "/usr/lib/passwd", "/etc/group", "/usr/lib/group"):
        if pathlib.Path(f).exists(): taken |= {l.split(":")[0] for l in pathlib.Path(f).read_text().splitlines()}
    out += [f"N|{n}" for n in sorted(taken) if n]
    pathlib.Path(sys.argv[1]).write_text("\n".join(out) + "\n"); print(len(out), "lines,", len(zones), "zones")


main()
