"""Windows apps: each lives in its own folder with its own copy of "Windows", so one can never break another.

    ~/.local/share/stipple/windows/<slug>/app.json   what we know about it
                                          prefix/    its C: drive
                                          home/      the home folder it sees when it runs protected
                                          umu/       its own copy of the runtime, for the same case
                                          log.txt    what it said last time
"""
from __future__ import annotations

import dataclasses
import json
import os
import pathlib
import re
import shutil
import signal
import subprocess
import threading
import time

from . import box, data, entries, one_line, slug, winfile

GOOD_ENOUGH = ("GE-Proton", "UMU-Proton", "Proton")
SKIP = re.compile(r"(?i)unins|remove|readme|read me|help|manual|licen[cs]e|website|web site|home ?page|support|release notes|changelog|documentation|report|repair|modify|feedback")
FIXES = [("vcrun2022", "Visual C++", "Many programs need this"), ("dotnet48", ".NET 4.8", "For older business and hobby tools"), ("corefonts", "Windows fonts", "Fixes missing or odd letters"),
         ("d3dx9", "DirectX 9 extras", "For games from before 2010"), ("xact", "Older game sound", "Fixes silence in older games")]


class Trouble(Exception):
    """Something the person should read. The text is written for them."""


@dataclasses.dataclass
class Program:
    ident: str
    name: str
    exe: str                          # a path inside the app's C: drive ("drive_c/...") or an absolute path
    arguments: str = ""
    folder: str = ""


@dataclasses.dataclass
class App:
    slug: str
    name: str
    publisher: str = ""
    version: str = ""
    protected: bool = True            # run in the sandbox
    files: bool = False               # protected, but may use Documents, Downloads, ...
    online: bool = True
    meter: bool = False               # show frames per second and temperatures
    game: bool = False
    installed: bool = False
    programs: list[Program] = dataclasses.field(default_factory=list)
    outside: list[str] = dataclasses.field(default_factory=list)      # folders outside the C: drive that belong to it
    fixes: list[str] = dataclasses.field(default_factory=list)
    shown_as: str = ""                # the class its windows really have, if it is not the expected one
    added: float = 0
    used: float = 0

    @property
    def room(self) -> pathlib.Path: return library() / self.slug

    @property
    def prefix(self) -> pathlib.Path: return self.room / "prefix"

    @property
    def picture(self) -> pathlib.Path: return self.room / "icon.png"

    @property
    def log(self) -> pathlib.Path: return self.room / "log.txt"

    @property
    def wmclass(self) -> str: return self.shown_as or "steam_app_" + self.slug.replace("-", "_")

    def save(self) -> None:
        self.room.mkdir(parents=True, exist_ok=True)
        temporary = self.room / "app.tmp"
        temporary.write_text(json.dumps(dataclasses.asdict(self), indent=1))
        temporary.replace(self.room / "app.json")

    def find(self, place: str) -> pathlib.Path:
        """A place inside the C: drive, or anywhere if it starts with a slash."""
        return pathlib.Path(place) if place.startswith("/") else self.prefix / place

    def path(self, program: Program) -> pathlib.Path:
        return self.find(program.exe)


def library() -> pathlib.Path:
    return data("windows")


def load(name: str) -> App | None:
    try:
        raw = json.loads((library() / slug(name) / "app.json").read_text())
        raw["programs"] = [Program(**p) for p in raw.get("programs", [])]
        known = {f.name for f in dataclasses.fields(App)}
        return App(**{k: v for k, v in raw.items() if k in known})
    except (OSError, ValueError, TypeError):
        return None


def apps() -> list[App]:
    found = [load(p.parent.name) for p in library().glob("*/app.json")]
    return sorted((a for a in found if a), key=lambda a: a.name.lower())


def owner(path: str | pathlib.Path) -> App | None:
    """The app whose C: drive this file is on."""
    path = pathlib.Path(os.path.realpath(path))
    base = pathlib.Path(os.path.realpath(library()))
    return load(path.relative_to(base).parts[0]) if path.is_relative_to(base) and path != base else None


def similar(info: winfile.WinFile) -> App | None:
    """An app we already have that this file looks like a newer copy or an update of."""
    want = slug(info.name)
    return next((a for a in apps() if a.installed and (a.slug == want or slug(a.name) == want)), None)


def create(info: winfile.WinFile, *, protected: bool, files: bool = False, online: bool = True) -> App:
    base = ident = slug(info.name)
    n = 2
    while (library() / ident).exists():
        ident = f"{base}-{n}"; n += 1
    app = App(ident, info.name, info.publisher, info.version, protected, files, online, game=info.game, added=time.time())
    app.save()
    return app


def forget(app: App) -> None:
    """Remove an app with everything in it."""
    stop(app)
    for program in app.programs: entries.remove(entry_id(app, program))
    room = app.room
    if room.parent != library() or not (room / "app.json").is_file():
        raise Trouble("That folder does not look like a Windows app, so nothing was deleted.")
    shutil.rmtree(room, ignore_errors=True)
    entries.refresh()


# --- Proton ----------------------------------------------------------------------------------------------------------------

def share() -> pathlib.Path:
    return data().parent


def _age(path: pathlib.Path) -> list[int]:
    return [int(n) for n in re.findall(r"\d+", path.name)]


def proton() -> pathlib.Path | None:
    """The newest Proton on this computer."""
    places = [share() / "Steam/compatibilitytools.d", share() / "umu/compatibilitytools", pathlib.Path("/usr/share/steam/compatibilitytools.d")]
    for family in GOOD_ENOUGH:
        found = [p for place in places if place.is_dir() for p in place.iterdir() if p.name.startswith(family) and (p / "proton").is_file()]
        if found: return pathlib.Path(os.path.realpath(max(found, key=_age)))
    return None


def runtime_ready() -> bool:
    umu = share() / "umu"
    return umu.is_dir() and any((p / "pressure-vessel").is_dir() for p in umu.iterdir() if p.is_dir())


def prepare(say=lambda text, share=None: None, *, update: bool = False) -> None:
    """Make sure Proton, its runtime and a fresh C: drive to copy from are there. Downloads about 1 GB the first time."""
    fresh = data("windows-new")
    have = proton() if runtime_ready() else None
    if have and (fresh / "version").is_file() and not update: return
    if update: shutil.rmtree(fresh, ignore_errors=True)
    env = {**os.environ, "PROTONPATH": str(have) if have and not update else "GE-Proton", "GAMEID": "umu-default", "STORE": "none", "WINEPREFIX": str(fresh), "WINEDEBUG": "-all"}
    env.pop("UMU_RUNTIME_UPDATE", None)
    if have and not update: env["UMU_RUNTIME_UPDATE"] = "0"
    fresh.parent.mkdir(parents=True, exist_ok=True)
    if shutil.disk_usage(fresh.parent).free < 4 * 2**30:
        raise Trouble("There is less than 4 GB free. Make some room, then try again.")
    say("Setting up Windows" if have else "Getting Proton")
    before, last = set(_protons()), ""
    try:
        with subprocess.Popen(["umu-run", ""], env=env, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True, errors="replace", start_new_session=True) as run:
            threading.Thread(target=_measure, args=(run, say), daemon=True).start()
            for line in run.stderr:
                text = explain(line)
                if text: say(text)
                if "ERROR" in line or "Error:" in line and "Proton:" not in line: last = one_line(line, 160)
    except OSError as e:
        raise Trouble("Proton could not start: umu-run is missing.") from e
    if not proton() or not runtime_ready():
        raise Trouble("Proton could not be downloaded. Check the internet connection, then try again." + (f"\n{last}" if last else ""))
    _tidy(set(_protons()) - before)


def _protons() -> list[pathlib.Path]:
    place = share() / "Steam/compatibilitytools.d"
    return [p for p in place.glob("GE-Proton*") if p.is_dir() and not p.is_symlink()] if place.is_dir() else []


def _tidy(new: set[pathlib.Path]) -> None:
    """Remember which Protons we fetched, and remove the ones we fetched earlier unless Steam uses them."""
    memory = data("proton.json")
    try: ours = json.loads(memory.read_text())
    except (OSError, ValueError): ours = []
    ours = [*ours, *(p.name for p in new)]
    try: steam = (share() / "Steam/config/config.vdf").read_text(errors="replace")
    except OSError: steam = ""
    newest = proton()
    for old in _protons():
        if old.name in ours and newest and old != newest and old.name not in steam and not any(running(a) for a in apps()):
            shutil.rmtree(old, ignore_errors=True)
            ours.remove(old.name)
    memory.parent.mkdir(parents=True, exist_ok=True)
    memory.write_text(json.dumps(sorted(set(ours))))


def explain(line: str) -> str:
    """What a line of umu's output means, in plain words."""
    if "Downloading GE-Proton" in line or "Downloading UMU-Proton" in line: return "Getting Proton"
    if "Downloading steamrt" in line or "Setting up Unified" in line: return "Getting the game runtime"
    if "SHA512 is OK" in line or "SHA256 is OK" in line or "Extracting" in line: return "Unpacking"
    if "Verifying integrity" in line: return "Checking the files"
    if "Upgrading prefix" in line: return "Setting up Windows"
    return ""


def _measure(run: subprocess.Popen, say) -> None:
    """How many bytes so far, read from the size of the part-files umu writes."""
    cached = pathlib.Path(os.environ.get("XDG_CACHE_HOME") or pathlib.Path.home() / ".cache") / "umu"
    while run.poll() is None:
        time.sleep(0.5)
        size = 0
        for part in (*pathlib.Path("/tmp").glob("*/*.parts"), *cached.glob("*.parts"), *cached.glob(".*/*.parts"), *cached.glob("*/*.parts")):
            try:
                at = part.stat()
                if at.st_uid == os.getuid() and time.time() - at.st_mtime < 20: size = max(size, at.st_size)
            except OSError: pass
        if size: say(None, size)


def copy_tree(source: pathlib.Path, target: pathlib.Path) -> None:
    """Copy a folder. On Btrfs, which Bazzite uses, this takes about a second and no space."""
    target.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(["cp", "-a", "--reflink=auto", "-T", "--", str(source), str(target)], check=True)


def own_runtime(app: App, say=lambda text, share=None: None) -> pathlib.Path:
    """The runtime wants to write into its own folder, so a protected app gets a copy. Proton itself is shared, read-only."""
    main, mine = share() / "umu", app.room / "umu"
    stamp = " ".join(f"{p.parent.name}:{p.stat().st_mtime_ns}" for p in sorted(main.glob("*/VERSIONS.txt")))
    mark = mine / "copied"
    if mark.is_file() and mark.read_text() == stamp or running(app): return mine
    say("Setting up the sandbox")
    shutil.rmtree(mine, ignore_errors=True)
    for part in main.iterdir():
        if part.is_dir() and part.name != "compatibilitytools": copy_tree(part, mine / "umu" / part.name)
    mark.write_text(stamp)
    return mine


# --- running ----------------------------------------------------------------------------------------------------------------

def windows_path(path: pathlib.Path) -> str:
    """How a program in Wine sees a file: Z: is the whole computer."""
    return "Z:" + str(path).replace("/", "\\")


def command(app: App, target: pathlib.Path, kind: str, arguments: list[str], base: pathlib.Path | None) -> tuple[list[str], dict[str, str]]:
    """The full command line and environment for one program. base: where a protected app keeps its runtime."""
    tool = proton()
    if not tool: raise Trouble("Proton is not installed yet.")
    env = {
        "GAMEID": "umu-" + app.slug.replace("-", "_"), "STORE": "none", "PROTONPATH": str(tool), "WINEPREFIX": str(app.prefix), "UMU_RUNTIME_UPDATE": "0",
        "UMU_HTTP_RETRIES": "0", "UMU_HTTP_TIMEOUT": "2", "UMU_LOG": "1", "WINEDEBUG": "-all", "PROTON_VERB": "run" if running(app) else "waitforexitandrun",
        # keep compiled shaders, so a game only stutters the first time
        "__GL_SHADER_DISK_CACHE": "1", "__GL_SHADER_DISK_CACHE_PATH": str(app.prefix / "shadercache"), "__GL_SHADER_DISK_CACHE_SKIP_CLEANUP": "1",
        "MESA_SHADER_CACHE_DIR": str(app.prefix / "shadercache"),
    }
    shown = [str(p) for p in (target.parent, *map(pathlib.Path, app.outside)) if p.is_absolute() and p != pathlib.Path("/")]
    env["PRESSURE_VESSEL_FILESYSTEMS_RW"] = ":".join(dict.fromkeys(p for p in shown if ":" not in p))        # the runtime hides most folders outside the home folder
    if base: env["UMU_FOLDERS_PATH"] = str(base)
    if app.meter: env |= {"MANGOHUD": "1", "MANGOHUD_CONFIG": meter_look()}
    if kind == "fix": run = ["umu-run", "winetricks", *arguments]
    elif kind == "msi": run = ["umu-run", "msiexec", "/i", windows_path(target), *arguments]
    elif kind == "bat": run = ["umu-run", "cmd", "/c", windows_path(target), *arguments]
    elif kind == "tool": run = ["umu-run", *arguments]
    else: run = ["umu-run", str(target), *arguments]
    return run, env


def meter_look() -> str:
    font = "/run/host/usr/share/fonts/stipple/SpaceMono-Regular.ttf"
    return ",".join(["legacy_layout=0", "horizontal", "hud_no_margin", "background_alpha=0.85", "background_color=000000", "round_corners=12", "text_color=F2F1EE", "gpu_color=E01B24",
                     "cpu_color=F2F1EE", "engine_color=E01B24", "vram_color=96959A", "ram_color=96959A", "frametime_color=E01B24", "font_size=20", f"font_file={font}", "gpu_stats",
                     "gpu_temp", "cpu_stats", "cpu_temp", "vram", "ram", "fps", "frametime=0", "position=top-center", "toggle_hud=Shift_R+F12"])


PLAIN = ("Downloads", "Desktop", "Documents", "Music", "Pictures", "Videos", "")


def own_folder(target: pathlib.Path) -> pathlib.Path | None:
    """The folder that comes with a program, or None when it just lies in Downloads or on the desktop between other things."""
    home = pathlib.Path(os.path.realpath(pathlib.Path.home()))
    folder = pathlib.Path(os.path.realpath(target.parent))
    if folder in {home / p for p in PLAIN} or folder == home.parent or len(folder.parts) < 3 or folder.is_mount(): return None
    return folder


def neighbours(target: pathlib.Path) -> list[pathlib.Path]:
    """The files an installer needs: setup_game.exe comes with setup_game-1.bin, setup_game-2.bin, ..."""
    folder = own_folder(target)
    if folder: return [folder]
    if target.parent.is_mount(): return [target.parent]              # a USB stick or a disc
    stem = target.stem.lower()
    return [target, *sorted(p for p in target.parent.iterdir() if p != target and p.name.lower().startswith(stem) and p.is_file())[:80]]


def state_file(app: App) -> pathlib.Path:
    return pathlib.Path(os.environ.get("XDG_RUNTIME_DIR") or "/tmp") / "stipple" / f"{app.slug}.json"


def _born(pid: int) -> str:
    return pathlib.Path(f"/proc/{pid}/stat").read_text().rsplit(")", 1)[1].split()[19]


def running(app: App) -> bool:
    """Is one of our launchers looking after this app right now?"""
    try:
        state = json.loads(state_file(app).read_text())
        return _born(state["pid"]) == state["born"]
    except (OSError, ValueError, KeyError, IndexError):
        return False


# what Wine and Proton keep around by themselves
HOUSEKEEPING = {"services.exe", "winedevice.exe", "plugplay.exe", "svchost.exe", "rpcss.exe", "explorer.exe", "conhost.exe", "steam.exe", "tabtip.exe", "xalia.exe", "wineboot.exe", "lsass.exe", "umu.exe",
                "start.exe", "crashhandler.exe", "crashhandler64.exe", "unitycrashhandler64.exe", "unitycrashhandler32.exe"}


def processes(app: App) -> list[tuple[int, str]]:
    """Every process that belongs to this app's C: drive, with the program's name."""
    want, out = f"WINEPREFIX={app.prefix}".encode(), []
    for proc in pathlib.Path("/proc").iterdir():
        if not proc.name.isdigit() or int(proc.name) == os.getpid(): continue
        try:
            if want not in (proc / "environ").read_bytes().split(b"\0"): continue
            first = (proc / "cmdline").read_bytes().split(b"\0")[0].decode("utf-8", "replace")
        except OSError: continue
        out.append((int(proc.name), re.split(r"[\\/]", first)[-1].lower()))
    return out


def busy(app: App) -> bool:
    """Is one of its own programs still open?"""
    return any(name.endswith((".exe", ".scr", ".com")) and name not in HOUSEKEEPING for _, name in processes(app))


def stop(app: App) -> None:
    """End everything that runs from this app's C: drive."""
    for force in (signal.SIGTERM, signal.SIGKILL):
        found = [pid for pid, _ in processes(app)]
        for pid in found:
            try: os.kill(pid, force)
            except OSError: pass
        if not found: break
        for _ in range(15):
            time.sleep(0.1)
            if not processes(app): break


@dataclasses.dataclass
class Result:
    code: int
    seconds: float                    # until the program itself ended; others it started may have gone on for longer


def launch(app: App, target: pathlib.Path, kind: str = "exe", arguments: list[str] = (), *, folder: pathlib.Path | None = None, writes: bool = False,
           say=lambda text, share=None: None, started=lambda: None, finished=lambda result: None) -> Result:
    """Run a program and wait until it and everything it started have ended.

    say() gets short progress texts. started() is called when the program is on its way, finished() when it ended by itself: an installer
    often starts the new app and goes away.
    writes: the program lies outside its C: drive and may change the folder it is in.
    """
    target = pathlib.Path(os.path.realpath(target))
    prepare(say)
    if app.protected and not box.available():
        raise Trouble("The sandbox is missing, so this app was not started. Turn its protection off to run it anyway.")
    base = own_runtime(app, say) if app.protected else None
    if not (app.prefix / "version").is_file() and (data("windows-new") / "version").is_file():
        say("Setting up Windows")
        copy_tree(data("windows-new"), app.prefix)
    app.prefix.mkdir(parents=True, exist_ok=True)
    say("Starting")
    argv, extra = command(app, target, kind, list(arguments), base)
    env = {**os.environ, **extra}
    env.pop("LD_PRELOAD", None)
    outside = target.is_absolute() and target.is_file() and not target.is_relative_to(app.prefix)
    cwd = folder if folder and folder.is_dir() else target.parent if target.is_absolute() and target.parent.is_dir() else app.prefix
    second, info_read, info_write = running(app), None, None
    state = state_file(app)
    if app.protected and second:
        try: argv = box.inside(json.loads(state.read_text())["box"], argv, cwd)
        except (OSError, ValueError, KeyError): argv = None
        if not argv: raise Trouble(f"{app.name} is still running. Close it first.")
    elif app.protected:
        info_read, info_write = os.pipe()
        near = neighbours(target) if outside else []
        if outside and near == [target]: cwd = app.prefix
        argv = box.wrap(argv, room=app.room, home=app.room / "home", files=[*(near if writes else []), *app.outside], readonly=[proton(), *near], personal=app.files,
                        online=app.online, cwd=cwd, info_fd=info_write)
    began = time.monotonic()
    log = app.log.open("a" if second else "w", errors="replace")
    log.write(f"{app.name}: {target.name} {' '.join(arguments)}\nprotected={app.protected} files={app.files} online={app.online}\n\n"); log.flush()
    try:
        run = subprocess.Popen(argv, env=env, cwd=None if app.protected else cwd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, text=True,
                               errors="replace", start_new_session=True, pass_fds=[info_write] if info_write is not None else [])
    except OSError as e:
        raise Trouble(f"{app.name} could not start: {e.strerror}.") from e
    finally:
        if info_write is not None: os.close(info_write)
    info = ""
    if info_read is not None:
        with os.fdopen(info_read) as f: info = f.read()
    if not second:
        state.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        state.write_text(json.dumps({"pid": os.getpid(), "born": _born(os.getpid()), "box": info, "app": app.slug}))
    try:
        reader = threading.Thread(target=_read, args=(run.stdout, log, say), daemon=True); reader.start()
        started()
        result = Result(run.wait(), time.monotonic() - began)
        finished(result)
        if not second:
            while busy(app): time.sleep(0.7)
    finally:
        if not second:
            state.unlink(missing_ok=True)
            _close(info)
    reader.join(3)
    if not log.closed:
        log.write(f"\nended with code {result.code} after {result.seconds:.0f} s\n"); log.flush()
    app.used = time.time()
    return result


def _read(lines, log, say) -> None:
    written = 0
    for line in lines:
        text = explain(line)
        if text: say(text)
        if written < 4_000_000 and "GLX" not in line:
            written += log.write(line); log.flush()


def _close(info: str) -> None:
    """End what is left in a sandbox. Its first process takes all others with it."""
    try: os.kill(int(json.loads(info)["child-pid"]), signal.SIGKILL)
    except (ValueError, KeyError, OSError): pass


# --- what an installer left behind ---------------------------------------------------------------------------------------------

def find_file(app: App, text: str) -> pathlib.Path | None:
    """A Windows path as a real file. Windows does not care about upper and lower case; Linux does."""
    text = text.strip('" ')
    drive, rest = text[:2].upper(), text[2:]
    at = {"C:": app.prefix / "drive_c", "Z:": pathlib.Path("/")}.get(drive)
    if at is None: return None
    for part in filter(None, re.split(r"[\\/]+", rest)):
        if part == "..": return None
        if (at / part).exists(): at = at / part; continue
        try: names = {p.name.lower(): p for p in at.iterdir()}
        except OSError: return None
        if part.lower() not in names: return None
        at = names[part.lower()]
    return at


def shortcuts(app: App) -> list[pathlib.Path]:
    c = app.prefix / "drive_c"
    places = [c / "ProgramData/Microsoft/Windows/Start Menu", *c.glob("users/*/AppData/Roaming/Microsoft/Windows/Start Menu"), *c.glob("users/*/Desktop"), *c.glob("users/*/Start Menu")]
    seen, out = set(), []
    for place in places:
        if not place.is_dir(): continue
        for link in sorted(place.rglob("*.[lL][nN][kK]")):
            real = os.path.realpath(link)
            if real not in seen: seen.add(real); out.append(link)
    return out


def programs(app: App) -> list[Program]:
    """Everything worth a place in the Start menu, the most important one first."""
    found: dict[str, Program] = {}
    for link in shortcuts(app):
        if SKIP.search(link.stem): continue
        cut = winfile.shortcut(link)
        if not cut or not cut.target.lower().endswith((".exe", ".bat", ".cmd")): continue
        real = find_file(app, cut.target)
        if not real or not real.is_file() or SKIP.search(real.stem) or real.is_relative_to(app.prefix / "drive_c/windows"): continue
        folder = find_file(app, cut.folder) if cut.folder else None
        key = f"{real}|{cut.arguments}"
        if key not in found:
            found[key] = Program(slug(link.stem), one_line(link.stem, 60), _inside(app, real), cut.arguments, _inside(app, folder) if folder and folder.is_dir() else "")
    if not found:
        for real in _likely(app):
            info = winfile.inspect(real)
            found[str(real)] = Program(slug(info.name), info.name, _inside(app, real))
    want = slug(app.name)
    ordered = sorted(found.values(), key=lambda p: (p.ident != want, want not in p.ident and p.ident not in want, bool(p.arguments), len(p.name)))
    taken: set[str] = set()
    for program in ordered:
        base, n = program.ident, 2
        while program.ident in taken: program.ident = f"{base}-{n}"; n += 1
        taken.add(program.ident)
    return ordered[:8]


def _inside(app: App, path: pathlib.Path) -> str:
    return str(path.relative_to(app.prefix)) if path.is_relative_to(app.prefix) else str(path)


def _likely(app: App) -> list[pathlib.Path]:
    """No shortcuts? Then the largest program in Program Files or the user's own programs folder."""
    c = app.prefix / "drive_c"
    came_with = {"common files", "internet explorer", "windows media player", "windows nt", "microsoft.net", "windowsapps"}
    folders = [d for top in (c / "Program Files", c / "Program Files (x86)", c / "Games", c / "GOG Games", *c.glob("users/*/AppData/Local/Programs")) if top.is_dir()
               for d in top.iterdir() if d.is_dir() and d.name.lower() not in came_with]
    found = [p for d in folders for p in d.rglob("*.[eE][xX][eE]") if not SKIP.search(p.stem) and not re.search(r"(?i)crash|setup|update|redist|vc_|dxsetup|helper|unity.*handler", p.stem)]
    return sorted(found, key=lambda p: (len(p.relative_to(c).parts), -p.stat().st_size))[:1]


# --- Start menu -----------------------------------------------------------------------------------------------------------------

def entry_id(app: App, program: Program) -> str:
    return f"stipple-windows-{app.slug}" + ("" if program is app.programs[0] else f"-{program.ident}")


def publish(app: App) -> None:
    """Write Start menu entries with the programs' own icons."""
    for i, program in enumerate(app.programs):
        picture = app.picture if i == 0 else app.room / f"icon-{program.ident}.png"
        if not picture.is_file(): winfile.icon(app.path(program), picture)
        run = ["stipple", "windows", "run", app.slug, *([] if i == 0 else [program.ident])]
        actions = {"settings": ("Settings and removal", ["stipple", "windows", "show", app.slug])}
        entries.write(entry_id(app, program), name=program.name if i else app.name, argv=run, icon=str(picture) if picture.is_file() else "stipple-windows",
                      comment=app.publisher or "Windows app", categories="Game;" if app.game else "Utility;", wmclass=app.wmclass, actions=actions, extra={"X-Stipple-Windows": app.slug})
    entries.refresh()


def settle(app: App) -> list[Program]:
    """After an installer ran: find what is new, and put it in the Start menu."""
    known = {(p.exe, p.arguments): p for p in app.programs}
    app.programs = [known.get((p.exe, p.arguments), p) for p in programs(app)] or app.programs
    app.installed = bool(app.programs)
    if app.programs:
        info = winfile.inspect(app.path(app.programs[0])) if app.path(app.programs[0]).is_file() else None
        app.game = app.game or bool(info and info.game)
        app.save(); publish(app)
    return app.programs


def keep(app: App, target: pathlib.Path, info: winfile.WinFile) -> None:
    """Give a program that needs no installing a lasting place. One file is copied in; a whole folder stays where it is."""
    place = own_folder(target)
    if place:
        exe = str(target)
        if str(place) not in app.outside: app.outside.append(str(place))
    else:
        inside = app.prefix / "drive_c/Apps" / target.name
        inside.parent.mkdir(parents=True, exist_ok=True)
        if not inside.exists(): shutil.copy2(target, inside)
        exe = _inside(app, inside)
    app.programs = [Program(slug(info.name), info.name, exe)]
    app.installed = True
    app.save(); publish(app)
