"""Linux apps that came from a file. Each one gets a folder of its own, a Start menu entry, and can be removed again."""
from __future__ import annotations

import json
import os
import pathlib
import re
import shutil
import subprocess
import tarfile
import time
import zipfile
from dataclasses import asdict, dataclass, field

from . import box, data, distro, entries, linuxfile, one_line, slug
from .distro import Trouble
from .linuxfile import LinuxFile


@dataclass
class App:
    slug: str
    name: str
    kind: str                       # appimage elf script archive entry package
    version: str = ""
    publisher: str = ""
    main: str = ""                  # what to start, inside its folder
    graphical: bool = True          # no window of its own? then it runs in a terminal
    protected: bool = False
    files: bool = False
    online: bool = True
    system: str = ""                # packages: the box they live in
    package: str = ""
    commands: list[str] = field(default_factory=list)          # packages without a window: what to type
    shown: list[str] = field(default_factory=list)             # Start menu entries
    icon: str = ""
    entry: dict[str, str] = field(default_factory=dict)
    added: float = 0.0

    @property
    def room(self) -> pathlib.Path: return data("apps", self.slug)
    @property
    def program(self) -> pathlib.Path: return self.room / "app" / self.main
    @property
    def home(self) -> pathlib.Path: return self.room / "home"
    @property
    def log(self) -> pathlib.Path: return self.room / "log.txt"

    def save(self) -> None:
        self.room.mkdir(parents=True, exist_ok=True)
        temporary = self.room / "app.tmp"
        temporary.write_text(json.dumps(asdict(self), indent=1))
        temporary.replace(self.room / "app.json")


def load(name: str) -> App | None:
    try: raw = json.loads((data("apps", slug(name)) / "app.json").read_text())
    except (OSError, ValueError): return None
    known = App.__dataclass_fields__
    try: return App(**{k: v for k, v in raw.items() if k in known})
    except TypeError: return None


def apps() -> list[App]:
    found = [load(p.parent.name) for p in data("apps").glob("*/app.json")] if data("apps").is_dir() else []
    return sorted((a for a in found if a), key=lambda a: a.name.lower())


def similar(info: LinuxFile) -> App | None:
    """An older version of the same app, which a new file should replace."""
    for app in apps():
        if info.package and app.package == info.package and app.system == distro.FOR.get(info.kind): return app
        if info.kind in ("appimage", "archive", "elf") and app.kind == info.kind and app.name.lower() == info.name.lower(): return app
    return None


def _free(name: str) -> str:
    base, n = slug(name), 2
    if not data("apps", base).exists(): return base
    while data("apps", f"{base}-{n}").exists(): n += 1
    return f"{base}-{n}"


def _copy(source: pathlib.Path, target: pathlib.Path) -> None:
    """A copy that shares its space with the original where the disk can do that."""
    target.parent.mkdir(parents=True, exist_ok=True)
    temporary = target.with_name(target.name + ".new")
    run = subprocess.run(["cp", "--reflink=auto", "--", str(source), str(temporary)], stderr=subprocess.PIPE, text=True)
    if run.returncode: raise Trouble("The disk is full." if "No space" in run.stderr else "The file could not be copied.")
    temporary.chmod(0o755)
    temporary.replace(target)


def _unpack(path: pathlib.Path, where: pathlib.Path) -> None:
    """Python's own safe unpacking: nothing can land outside, and no devices or odd rights."""
    where.mkdir(parents=True)
    try:
        if zipfile.is_zipfile(path):
            with zipfile.ZipFile(path) as z:
                for m in z.infolist():
                    out = pathlib.Path(z.extract(m, where))
                    if m.external_attr >> 16 & 0o111 and out.is_file(): out.chmod(0o755)
        else:
            with tarfile.open(path) as t: t.extractall(where, filter="data")
    except (tarfile.TarError, zipfile.BadZipFile, OSError) as e:
        raise Trouble("The disk is full." if getattr(e, "errno", 0) == 28 else "The archive is damaged. Download it again.") from e


def keep(info: LinuxFile, look: pathlib.Path, *, protected: bool = False, files: bool = False, online: bool = True, old: App | None = None) -> App:
    """Give an AppImage, program, script or unpacked archive a place, an icon and a Start menu entry."""
    app = old or App(slug=_free(info.name), name=info.name, kind=info.kind, added=time.time())
    app.version, app.publisher, app.entry, app.graphical = info.version, info.publisher, {k: info.entry[k] for k in ("Categories", "StartupWMClass", "MimeType", "Comment") if k in info.entry}, info.graphical
    if not old: app.protected, app.files, app.online = protected, files, online
    place = app.room / "app"
    if info.kind == "archive":
        fresh = app.room / "fresh"; shutil.rmtree(fresh, ignore_errors=True)
        _unpack(info.path, fresh)
        shutil.rmtree(place, ignore_errors=True); fresh.rename(place)
        app.main = info.main
        look = app.room / "nothing"
        found = linuxfile.find_icon(info, place)
        if found: look = place
    else:
        name = f"{app.slug}.AppImage" if info.kind == "appimage" else info.path.name if info.kind != "entry" else app.slug
        if app.main and app.main != name: (place / app.main).unlink(missing_ok=True)
        app.main = name
        _copy(info.path, place / name)
    linuxfile.make_runnable(app.program)
    picture = linuxfile.take_icon(info, look if info.kind != "archive" else app.room, app.room / "icon")
    app.icon = str(picture) if picture else ""
    app.save(); publish(app)
    return app


def install(info: LinuxFile, look: pathlib.Path, say=None, old: App | None = None) -> App:
    """A .deb or .rpm, into the box it is made for."""
    system = distro.SYSTEMS[distro.FOR[info.kind]]
    app = old or App(slug=_free(info.name), name=info.name, kind="package", system=system.key, package=info.package, added=time.time())
    app.version, app.publisher, app.graphical = info.version, info.publisher, info.graphical
    log = app.room / "log.txt"; log.parent.mkdir(parents=True, exist_ok=True); log.write_text("")
    try: distro.install(system, file=info.path, say=say, log=log)
    except Trouble:
        if not old: keep_log = data("apps-log.txt"); shutil.copyfile(log, keep_log); shutil.rmtree(app.room, ignore_errors=True)
        raise
    _show(app, system)
    picture = linuxfile.take_icon(info, look, app.room / "icon")
    app.icon = str(picture) if picture else ""
    app.save()
    return app


def adopt(system: distro.System, package: str) -> App:
    """Something that a command installed in a box: give it a Start menu entry and a place in the list."""
    if not distro.contents(system, package): raise Trouble(f"{system.name} has nothing called “{package}”.")
    old = next((a for a in apps() if a.package == package and a.system == system.key), None)
    app = old or App(slug=_free(linuxfile.title(package) or package), name=linuxfile.title(package) or package, kind="package", system=system.key, package=package, added=time.time())
    _show(app, system)
    app.save()
    return app


def _show(app: App, system: distro.System) -> None:
    app.shown, app.commands = distro.show(system, app.package)
    app.graphical = bool(app.shown)
    for ident in app.shown:                                                             # our own actions, in the entries distrobox made
        path = entries.folder() / f"{ident}.desktop"
        text = path.read_text()
        head = linuxfile.desktop_entry(text)
        if len(app.shown) == 1 and head.get("Name"): app.name = head["Name"]
        if not app.icon and head.get("Icon", "").startswith("/"): app.icon = head["Icon"]
        if "X-Stipple-App=" not in text: path.write_text(text.replace("[Desktop Entry]\n", f"[Desktop Entry]\nX-Stipple-App={app.slug}\n", 1))
    entries.refresh()


def publish(app: App) -> None:
    """Its Start menu entry."""
    ident = f"stipple-app-{app.slug}"
    direct = app.graphical and not app.protected and app.kind in ("appimage", "elf")
    entries.write(ident, name=app.name, argv=[str(app.program)] if direct else ["stipple", "install", "run", app.slug], icon=app.icon or ("utilities-terminal" if not app.graphical else "stipple-install"),
                  comment=app.entry.get("Comment", ""), categories=_categories(app.entry.get("Categories", "")), wmclass=app.entry.get("StartupWMClass", ""),
                  mimes=app.entry.get("MimeType", "") if direct and app.kind == "appimage" else "", extra={"X-Stipple-App": app.slug},
                  actions={"settings": ("Settings and removal", ["stipple", "install", "show", app.slug])}, takes="%U" if direct and app.kind == "appimage" else "")
    app.shown = [ident]; app.save()
    entries.refresh()


def _categories(text: str) -> str:
    good = [c for c in text.split(";") if c.replace("-", "").isalnum()]
    return "".join(c + ";" for c in good) or "Utility;"


def command(app: App, arguments: list[str] = ()) -> list[str]:
    """What to execute to start it."""
    argv = [str(app.program), *arguments]
    if not app.protected: return argv
    if not box.available(): raise Trouble("The sandbox is missing on this system, so protected apps cannot start.")
    if app.kind == "appimage": argv = [argv[0], "--appimage-extract-and-run", *argv[1:]]       # it cannot mount itself in there
    return box.wrap(argv, room=app.room / "app", home=app.home, personal=app.files, online=app.online, cwd=app.program.parent)


def in_terminal(argv: list[str], title: str, folder: pathlib.Path | None = None) -> list[str]:
    """argv in a terminal window that stays open, so that the last lines can be read."""
    script = '"$@"; code=$?; echo; if [ $code = 0 ]; then printf "\\033[2mFinished. Press Enter to close.\\033[0m"; else printf "\\033[31mIt ended with error %s.\\033[0m \\033[2mPress Enter to close.\\033[0m" $code; fi; read -r _'
    return ["konsole", "--hide-menubar", *(["--workdir", str(folder)] if folder else []), "-p", f"tabtitle={title}", "-p", f"LocalTabTitleFormat={title}", "-e", "bash", "-c", script, "stipple", *argv]


def start_at(app: App, path: pathlib.Path, look: pathlib.Path) -> subprocess.Popen:
    """Run a file where it is, once. look is a folder that may be deleted afterwards."""
    argv = [str(path.resolve())]
    if app.protected:
        if not box.available(): raise Trouble("The sandbox is missing on this system.")
        if app.kind == "appimage": argv.append("--appimage-extract-and-run")
        argv = box.wrap(argv, room=look, home=look / "home", files=[path.parent] if app.kind != "appimage" else [path], personal=app.files, online=app.online, cwd=path.resolve().parent if app.kind != "appimage" else None)
    if not app.graphical: argv = in_terminal(argv, app.name, path.resolve().parent)
    with open(look / "log.txt", "wb") as out:
        return subprocess.Popen(argv, cwd=path.resolve().parent, stdin=subprocess.DEVNULL, stdout=out, stderr=subprocess.STDOUT, start_new_session=True)


def why(said: list[str]) -> str:
    """The reason in plain words, from the last things a program printed."""
    text = "\n".join(said[-30:])
    if found := re.search(r"error while loading shared libraries: ([\w.+-]+)", text): return f"It needs {found[1]}, which this system does not have. An AppImage or the App Store version brings its own."
    if found := re.search(r"version [`'](GLIBC(?:XX)?_[\d.]+)' not found", text): return "It was made for a newer system. Update Stipple, or get an older version of the app."
    if "Exec format error" in text: return "It is made for a different kind of processor."
    if re.search(r"(?i)sandbox", text) and "chrome" in text.lower(): return "Its own sandbox could not start."
    if re.search(r"(?i)permission denied", text): return "It is not allowed to do something it needs."
    return one_line(said[-1], 200) if said else ""


def start(app: App, arguments: list[str] = ()) -> subprocess.Popen:
    argv = command(app, list(arguments))
    if not app.graphical: argv = in_terminal(argv, app.name, app.program.parent)
    env = {**os.environ}
    if app.kind == "appimage": env["APPIMAGELAUNCHER_DISABLE"] = "1"; env["DESKTOPINTEGRATION"] = "0"
    app.log.parent.mkdir(parents=True, exist_ok=True)
    with open(app.log, "wb") as out:
        return subprocess.Popen(argv, cwd=app.program.parent, env=env, stdin=subprocess.DEVNULL, stdout=out, stderr=subprocess.STDOUT, start_new_session=True)


def forget(app: App) -> None:
    if app.kind == "package": distro.remove(distro.SYSTEMS[app.system], app.package, app.shown, app.commands)
    else:
        for ident in app.shown or [f"stipple-app-{app.slug}"]: entries.remove(ident)
    shutil.rmtree(app.room, ignore_errors=True)
    entries.refresh()
