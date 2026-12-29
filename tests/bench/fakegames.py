"""Test bench only: a made-up game library, with covers drawn on the spot."""
import json
import math
import pathlib
import random
import sqlite3
import time

NAMES = ["Hollow Orbit", "Paper Boat", "Night Signal", "Tiny Robots 2", "Salt and Cinder", "Moss", "The Long Corridor", "Kite Season", "Rust Harbor", "Echo District", "Lantern Keeper", "Drift/Zero", "Coral Machine", "Último Tren", "Glasswing", "Northbound", "Pocket Kingdoms", "Static Bloom"]


def art(path: pathlib.Path, w: int, h: int, seed: int) -> None:
    from PIL import Image, ImageDraw, ImageFilter
    r = random.Random(seed)
    base = [(r.randint(10, 70), r.randint(10, 60), r.randint(20, 90)), (r.randint(120, 255), r.randint(60, 220), r.randint(60, 220))]
    im = Image.new("RGB", (w, h)); d = ImageDraw.Draw(im)
    for y in range(h): d.line([(0, y), (w, y)], fill=tuple(int(a + (b - a) * (y / h) ** 1.6) for a, b in zip(*base)))
    for _ in range(7):
        x, y, s = r.randint(0, w), r.randint(h // 4, h), r.randint(min(w, h) // 8, min(w, h) // 2)
        c = tuple(min(255, int(v * r.uniform(0.3, 1.3))) for v in base[r.randint(0, 1)])
        if r.random() < 0.5: d.ellipse([x - s, y - s, x + s, y + s], fill=c)
        else: d.polygon([(x + s * math.cos(a + r.random()), y + s * math.sin(a)) for a in (0, 2.1, 4.2)], fill=c)
    path.parent.mkdir(parents=True, exist_ok=True); im.filter(ImageFilter.GaussianBlur(1.2)).save(path, quality=88)


def library(home: pathlib.Path, pictures: bool = True) -> None:
    steam = home / ".local/share/Steam"; other = home / "Games/SteamLibrary"
    for p in (steam, other): (p / "steamapps").mkdir(parents=True, exist_ok=True)
    (steam / "steamapps/libraryfolders.vdf").write_text(f'"libraryfolders"\n{{\n\t"0"\n\t{{\n\t\t"path"\t\t"{steam}"\n\t}}\n\t"1"\n\t{{\n\t\t"path"\t\t"{other}"\n\t}}\n}}\n')
    now, played = time.time(), []
    for i, name in enumerate(NAMES):
        appid, where = 1000 + i, other if i % 3 == 2 else steam
        (where / f"steamapps/appmanifest_{appid}.acf").write_text(f'"AppState"\n{{\n\t"appid"\t\t"{appid}"\n\t"name"\t\t"{name}"\n\t"StateFlags"\t\t"4"\n\t"SizeOnDisk"\t\t"{(i + 1) * 3_100_000_000}"\n\t"LastPlayed"\t\t"0"\n}}\n')
        played.append(f'"{appid}"\n{{\n"LastPlayed"\t"{int(now - i * i * 40000) if i < 12 else 0}"\n"Playtime"\t"{(18 - i) * 97}"\n}}\n')
        if pictures and i != 6:
            art(steam / f"appcache/librarycache/{appid}/library_600x900.jpg", 300, 450, appid)
            if i < 4: art(steam / f"appcache/librarycache/{appid}/abc123/library_hero.jpg", 1280, 420, appid)
    (steam / "steamapps/appmanifest_228980.acf").write_text('"AppState"\n{\n"appid" "228980"\n"name" "Steamworks Common Redistributables"\n"StateFlags" "4"\n}\n')
    (steam / "steamapps/appmanifest_999.acf").write_text('"AppState"\n{\n"appid" "999"\n"name" "Half Downloaded"\n"StateFlags" "1026"\n}\n')
    config = steam / "userdata/42/config"; config.mkdir(parents=True, exist_ok=True)
    (config / "localconfig.vdf").write_text('"UserLocalConfigStore"\n{\n"Software"\n{\n"Valve"\n{\n"Steam"\n{\n"apps"\n{\n' + "".join(played) + "}\n}\n}\n}\n}\n")
    (config / "shortcuts.vdf").write_bytes(b"\0shortcuts\0" b"\x000\0" b"\x02appid\0" + (3000000001).to_bytes(4, "little") + b"\x01AppName\0My Emulator\0" b"\x02LastPlayTime\0" + int(now - 86400 * 3).to_bytes(4, "little") + b"\x08\x08\x08")
    heroic = home / ".var/app/com.heroicgameslauncher.hgl/config/heroic"; (heroic / "store_cache").mkdir(parents=True, exist_ok=True)
    (heroic / "store_cache/legendary_library.json").write_text(json.dumps({"library": [{"app_name": "Kestrel", "title": "Kestrel", "is_installed": True, "art_square": "", "install": {}}, {"app_name": "x", "title": "Not Installed", "is_installed": False}, {"app_name": "dlc", "title": "Some DLC", "is_installed": True, "install": {"is_dlc": True}}]}))
    lutris = home / ".local/share/lutris"; lutris.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(lutris / "pga.db") as db:
        db.execute("create table if not exists games (id integer primary key, name text, slug text, runner text, installed integer, lastplayed integer, playtime real)")
        db.executemany("insert or replace into games values (?,?,?,?,?,?,?)", [(1, "Old Classic", "old-classic", "wine", 1, int(now - 86400 * 40), 2.5), (2, "In Steam Too", "in-steam-too", "steam", 1, 0, 0), (3, "Gone", "gone", "linux", 0, 0, 0)])
    apps = home / ".local/share/applications"; apps.mkdir(parents=True, exist_ok=True)
    (apps / "org.example.Marbles.desktop").write_text("[Desktop Entry]\nType=Application\nName=Marbles\nExec=marbles\nIcon=applications-games\nCategories=Game;ArcadeGame;\n")
    (apps / "org.example.Tool.desktop").write_text("[Desktop Entry]\nType=Application\nName=Game Tool\nExec=tool\nCategories=Game;Utility;\n")
