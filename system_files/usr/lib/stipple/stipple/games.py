"""Finds every game on this computer: Steam, Heroic (Epic, GOG, Amazon), Lutris, our Windows apps, and games from the App Store."""
from __future__ import annotations

import json
import os
import pathlib
import re
import sqlite3
import struct
import time
from dataclasses import asdict, dataclass

from . import cache, linuxfile, one_line, windows


@dataclass
class Game:
    ident: str
    name: str
    source: str                     # Steam, Epic, GOG, Amazon, Lutris, Windows, Linux
    run: list[str]
    cover: str = ""                 # upright picture, a path or an address
    hero: str = ""                  # wide picture
    icon: str = ""
    size: int = 0
    played: float = 0.0             # when, in seconds since 1970
    minutes: int = 0


def home(*parts: str) -> pathlib.Path: return pathlib.Path.home().joinpath(*parts)


# --- Steam -------------------------------------------------------------------------------------------------------------------------------------

def vdf(text: str) -> dict:
    """Valve's text format: "key" "value" and "key" { … }."""
    tokens = re.finditer(r'"((?:[^"\\]|\\.)*)"|([{}])', text)
    root: dict = {}
    stack, key = [root], None
    for t in tokens:
        if t[2] == "{":
            if key is None: continue
            new: dict = {}; stack[-1][key] = new; stack.append(new); key = None
        elif t[2] == "}":
            if len(stack) > 1: stack.pop()
            key = None
        elif key is None: key = t[1].replace('\\"', '"').replace("\\\\", "\\").lower()
        else: stack[-1][key] = t[1].replace('\\"', '"').replace("\\\\", "\\"); key = None
    return root


def binary_vdf(raw: bytes) -> dict:
    """The same, as Steam keeps games that were added by hand."""
    at = 0
    def text() -> str:
        nonlocal at
        end = raw.index(b"\0", at); out = raw[at:end].decode(errors="replace"); at = end + 1
        return out
    def level(depth: int = 0) -> dict:
        nonlocal at
        out: dict = {}
        while at < len(raw) and depth < 12:
            kind = raw[at]; at += 1
            if kind == 8: return out
            key = text().lower()
            if kind == 0: out[key] = level(depth + 1)
            elif kind == 1: out[key] = text()
            elif kind == 2: out[key] = struct.unpack_from("<I", raw, at)[0]; at += 4
            elif kind == 7: out[key] = struct.unpack_from("<Q", raw, at)[0]; at += 8
            else: raise ValueError(kind)
        return out
    return level()


def steam_root() -> pathlib.Path | None:
    for place in (home(".local/share/Steam"), home(".steam/steam"), home(".var/app/com.valvesoftware.Steam/.local/share/Steam")):
        if (place / "steamapps").is_dir(): return place
    return None


TOOLS = re.compile(r"^(Proton\b|Steam Linux Runtime|Steamworks Common|SteamVR$|Steam Controller|Proton EasyAntiCheat|Proton BattlEye)", re.I)


def _read(path: pathlib.Path) -> str:
    try: return path.read_text(errors="replace")
    except OSError: return ""


def steam_pictures(root: pathlib.Path, appid: str, folder: str = "appcache") -> tuple[str, str]:
    """Cover and wide picture. Steam has moved these files around over the years."""
    old = root / folder / "librarycache"
    found = {}
    for want, names in (("cover", ("library_600x900.jpg", "library_600x900_2x.jpg", "library_capsule.jpg")), ("hero", ("library_hero.jpg", "library_hero_2x.jpg", "header.jpg", "library_header.jpg"))):
        for name in names:
            options = [old / appid / name, old / f"{appid}_{name}", *sorted((old / appid).glob(f"*/{name}"))]
            hit = next((p for p in options if p.is_file()), None)
            if hit: found[want] = str(hit); break
    return found.get("cover", ""), found.get("hero", "")


def steam() -> list[Game]:
    root = steam_root()
    if not root: return []
    folders = vdf(_read(root / "steamapps/libraryfolders.vdf")).get("libraryfolders", {})
    places = {os.path.realpath(root / "steamapps"): root / "steamapps"}
    for f in folders.values() if isinstance(folders, dict) else ():
        path = f.get("path", "") if isinstance(f, dict) else f
        if path and os.path.isdir(os.path.join(path, "steamapps")): places.setdefault(os.path.realpath(os.path.join(path, "steamapps")), pathlib.Path(path, "steamapps"))
    times: dict[str, tuple[float, int]] = {}
    own: list[Game] = []
    for user in root.glob("userdata/*/config"):
        apps = vdf(_read(user / "localconfig.vdf")).get("userlocalconfigstore", {})
        for step in ("software", "valve", "steam", "apps"): apps = apps.get(step, {}) if isinstance(apps, dict) else {}
        for appid, a in apps.items() if isinstance(apps, dict) else ():
            if isinstance(a, dict): times[appid] = max(times.get(appid, (0.0, 0)), (float(a.get("lastplayed") or 0), int(a.get("playtime") or 0)))
        own += _by_hand(user)
    out = []
    for place in places.values():
        for file in place.glob("appmanifest_*.acf"):
            a = vdf(_read(file)).get("appstate", {})
            appid, name = a.get("appid", ""), one_line(a.get("name"), 80)
            if not appid.isdigit() or not name or TOOLS.match(name) or not int(a.get("stateflags") or 0) & 4: continue           # 4: fully installed
            cover, hero = steam_pictures(root, appid)
            if not cover and (known := cache("steam-covers", f"{appid}.jpg")).is_file(): cover = str(known)          # from Steam in Windows
            played, minutes = times.get(appid, (float(a.get("lastplayed") or 0), 0))
            out.append(Game(f"steam-{appid}", name, "Steam", ["steam", f"steam://rungameid/{appid}"], cover, hero, "", int(a.get("sizeondisk") or 0), played, minutes))
    return out + own


def _by_hand(user: pathlib.Path) -> list[Game]:
    file = user / "shortcuts.vdf"
    if not file.is_file(): return []
    try: entries = binary_vdf(file.read_bytes()).get("shortcuts", {})
    except (ValueError, struct.error, OSError): return []
    out = []
    for e in entries.values():
        if not isinstance(e, dict): continue
        appid, name = e.get("appid", 0), one_line(e.get("appname"), 80)
        if not name or not appid: continue
        grid = {k: next((str(p) for end in ("png", "jpg", "jpeg", "webp") if (p := user / f"grid/{appid}{mark}.{end}").is_file()), "") for k, mark in (("cover", "p"), ("hero", "_hero"))}
        out.append(Game(f"steam-{appid}", name, "Steam", ["steam", f"steam://rungameid/{appid << 32 | 0x02000000}"], grid["cover"], grid["hero"], "", 0, float(e.get("lastplaytime") or 0)))
    return out


# --- others --------------------------------------------------------------------------------------------------------------------------------------------

def heroic() -> list[Game]:
    out = []
    for base in (home(".config/heroic"), home(".var/app/com.heroicgameslauncher.hgl/config/heroic")):
        if not base.is_dir(): continue
        times = {}
        try: times = json.loads(_read(base / "store/timestamp.json") or "{}")
        except ValueError: pass
        for file, source, runner in (("legendary_library.json", "Epic", "legendary"), ("gog_library.json", "GOG", "gog"), ("nile_library.json", "Amazon", "nile"), ("../sideload_apps/library.json", "Heroic", "sideload")):
            try: raw = json.loads(_read(base / "store_cache" / file) or "{}")
            except ValueError: continue
            for g in raw.get("library") or raw.get("games") or []:
                if not isinstance(g, dict) or not g.get("is_installed") or not g.get("app_name") or g.get("install", {}).get("is_dlc"): continue
                t = times.get(g["app_name"], {})
                played = 0.0
                try: played = time.mktime(time.strptime(str(t.get("lastPlayed", ""))[:19], "%Y-%m-%dT%H:%M:%S"))
                except (ValueError, OverflowError): pass
                pictures = [g.get("art_square") or "", g.get("art_background") or g.get("art_cover") or ""]
                out.append(Game(f"heroic-{runner}-{g['app_name']}", one_line(g.get("title"), 80) or g["app_name"], source, ["xdg-open", f"heroic://launch/{runner}/{g['app_name']}"],
                                *[p if p.startswith(("https://", "/")) else "" for p in pictures], "", 0, played, int(t.get("totalPlayed") or 0)))
    return out


def lutris() -> list[Game]:
    out = []
    for base, run in ((home(".local/share/lutris"), ["lutris"]), (home(".var/app/net.lutris.Lutris/data/lutris"), ["flatpak", "run", "net.lutris.Lutris"])):
        if not (base / "pga.db").is_file(): continue
        try:
            with sqlite3.connect(f"file:{base / 'pga.db'}?mode=ro", uri=True, timeout=2) as db:
                db.row_factory = sqlite3.Row
                for g in db.execute("select * from games where installed = 1"):
                    keys = g.keys()
                    if (g["runner"] if "runner" in keys else "") == "steam": continue                  # already in the Steam list
                    cover = next((str(p) for p in (base / f"coverart/{g['slug']}.jpg", home(".cache/lutris/coverart", f"{g['slug']}.jpg")) if p.is_file()), "")
                    hero = next((str(p) for p in (base / f"banners/{g['slug']}.jpg", home(".cache/lutris/banners", f"{g['slug']}.jpg")) if p.is_file()), "")
                    out.append(Game(f"lutris-{g['id']}", one_line(g["name"], 80), "Lutris", [*run, f"lutris:rungameid/{g['id']}"], cover, hero, "", 0, float(g["lastplayed"] or 0) if "lastplayed" in keys else 0.0, int(float(g["playtime"] or 0) * 60) if "playtime" in keys else 0))
        except sqlite3.Error: continue
    return out


def ours() -> list[Game]:
    return [Game(f"windows-{a.slug}", a.name, "Windows", ["stipple", "windows", "run", a.slug], "", "", str(a.picture) if a.picture.is_file() else "", 0, a.used or 0.0) for a in windows.apps() if a.game]


NOT_GAMES = re.compile(r"(?i)^(steam|net\.lutris\.lutris|lutris|com\.heroicgameslauncher\.hgl|com\.valvesoftware\.steam|os\.stipple\..*|bazzite-.*|stipple-windows-.*|protonplus.*|com\.vysp3r\.protonplus|net\.davidotek\.pupgui2|io\.github\.radiolamp\.mangojuice|com\.usebottles\.bottles|page\.kramo\.cartridges|.*mangohud.*|.*goverlay.*|.*decky.*|epic.*launcher.*|.*protontricks.*)$")


def linux() -> list[Game]:
    """Games with a Start menu entry of their own."""
    out: dict[str, Game] = {}
    base = [os.environ.get("XDG_DATA_HOME") or str(home(".local/share")), *(os.environ.get("XDG_DATA_DIRS") or "/usr/local/share:/usr/share").split(":"), str(home(".local/share/flatpak/exports/share")), "/var/lib/flatpak/exports/share"]
    for place in dict.fromkeys(base):
        folder = pathlib.Path(place, "applications")
        for file in folder.glob("*.desktop") if folder.is_dir() else ():
            if file.stem in out or NOT_GAMES.match(file.stem): continue
            text = _read(file)
            if "Game" not in text: continue
            e = linuxfile.desktop_entry(text)
            kinds = e.get("Categories", "").split(";")
            if "Game" not in kinds or "true" in (e.get("NoDisplay", "").lower(), e.get("Hidden", "").lower()) or "steam://" in e.get("Exec", "") or not e.get("Name"): continue
            if {"Utility", "Settings", "PackageManager"} & set(kinds) and "Emulator" not in kinds: continue
            out[file.stem] = Game(f"linux-{file.stem}", one_line(e["Name"], 80), "Linux", ["gtk-launch", file.stem], "", "", e.get("Icon", ""))
    return list(out.values())


# --- together -----------------------------------------------------------------------------------------------------------------------------------------------

def _played() -> dict[str, float]:
    try: return json.loads(cache("played.json").read_text())
    except (OSError, ValueError): return {}


def started(game: Game) -> None:
    """Remember when a game was started from here, for those that do not keep track themselves."""
    times = _played(); times[game.ident] = time.time()
    cache().mkdir(parents=True, exist_ok=True); cache("played.json").write_text(json.dumps(times))


def everything() -> list[Game]:
    found: list[Game] = []
    for source in (steam, heroic, lutris, ours, linux):
        try: found += source()
        except Exception as e: print(f"{source.__name__}: {e}")                                        # one broken store must not hide the others
    times = _played()
    seen, out = set(), []
    for g in found:
        if g.ident in seen: continue
        seen.add(g.ident); g.played = max(g.played, times.get(g.ident, 0.0)); out.append(g)
    return sorted(out, key=lambda g: (-g.played, g.name.lower()))


def as_dict(game: Game) -> dict: return asdict(game)
