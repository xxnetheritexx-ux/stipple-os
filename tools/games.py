#!/usr/bin/env python3
"""Make usr/share/stipple/anticheat.json: games whose anti-cheat keeps them from running on Linux.

    tools/games.py games.json      (from https://github.com/AreWeAntiCheatYet/AreWeAntiCheatYet)
"""
import json
import pathlib
import re
import sys

OUT = pathlib.Path(__file__).resolve().parent.parent / "system_files/usr/share/stipple/anticheat.json"
games = json.loads(pathlib.Path(sys.argv[1]).read_text())
table = {}
for g in games:
    if g["status"] not in ("Denied", "Broken") or g.get("native") or "(" in g["name"]: continue
    key = re.sub(r"[^a-z0-9]", "", g["name"].lower())
    if len(key) >= 4: table[key] = " + ".join(g.get("anticheats") or []) or "its anti-cheat"
works = {re.sub(r"[^a-z0-9]", "", g["name"].lower()) for g in games if g["status"] in ("Running", "Supported")}
table = {k: v for k, v in table.items() if k not in works}
table |= {"riotclient": "Vanguard", "riotvanguard": "Vanguard", "robloxplayer": "Hyperion"}       # what their installers call themselves
OUT.parent.mkdir(parents=True, exist_ok=True)
OUT.write_text(json.dumps(dict(sorted(table.items())), indent=0, ensure_ascii=False) + "\n")
print(len(table), "games")
