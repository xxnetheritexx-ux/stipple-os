"""A sandbox for programs nobody vouches for. It is built with bubblewrap, the same tool Flatpak uses.

Inside, the system is read-only and the person's files are not there at all, unless they were shared on purpose. The program keeps a
home folder of its own, so its settings and caches last.
"""
from __future__ import annotations

import json
import os
import pathlib
import shutil

SHARED = ("Desktop", "Documents", "Downloads", "Music", "Pictures", "Videos")


def available() -> bool:
    return shutil.which("bwrap") is not None


def real(path: str | pathlib.Path) -> str:
    return os.path.realpath(path)


def wrap(argv: list[str], *, room: pathlib.Path, home: pathlib.Path, files: list = (), readonly: list = (),
         personal: bool = False, online: bool = True, cwd: pathlib.Path | None = None, info_fd: int | None = None) -> list[str]:
    """argv, inside the sandbox.

    room      folder the program may write to (its own place)
    home      folder shown to it as the home folder
    files     more folders or files it may change; readonly: only read
    personal  also show Documents, Downloads, Pictures and so on
    """
    me = pathlib.Path(real(pathlib.Path.home()))
    run = pathlib.Path(os.environ.get("XDG_RUNTIME_DIR") or f"/run/user/{os.getuid()}")
    home.mkdir(parents=True, exist_ok=True)
    out = ["bwrap", "--ro-bind", "/", "/", "--dev-bind", "/dev", "/dev", "--tmpfs", "/dev/shm", "--proc", "/proc", "--tmpfs", "/tmp"]

    # the person's things, other drives, and everything that could act for them outside the box
    for place in dict.fromkeys([str(me.parent), "/var/home", "/home", "/root", "/var/roothome", "/run", "/mnt", "/var/mnt", "/media", "/var/tmp", "/srv", "/var/srv"]):
        if os.path.isdir(place) and not os.path.islink(place): out += ["--tmpfs", place]
    for path in ("/run/systemd/resolve", "/run/NetworkManager", "/run/udev", "/run/nvidia-persistenced"):
        out += ["--ro-bind-try", path, path]
    out += ["--dir", str(run), "--perms", "0700", "--tmpfs", str(run)]
    sockets = [run / os.environ.get("WAYLAND_DISPLAY", "wayland-0"), run / "pipewire-0", run / "pulse", pathlib.Path("/tmp/.X11-unix")]
    if os.environ.get("XAUTHORITY"): sockets.append(pathlib.Path(os.environ["XAUTHORITY"]))
    for path in sockets: out += ["--ro-bind-try", str(path), str(path)]

    out += ["--bind", real(home), str(me)]
    for extra in (".local/share/fonts", ".config/fontconfig", ".config/MangoHud"):
        out += ["--ro-bind-try", str(me / extra), str(me / extra)]
    if personal:
        for name in SHARED: out += ["--bind-try", str(me / name), str(me / name)]
    out += ["--bind", real(room), real(room)]
    for path in readonly: out += ["--ro-bind-try", real(path), real(path)]
    for path in files: out += ["--bind-try", real(path), real(path)]

    out += ["--unshare-user", "--unshare-pid", "--unshare-uts", "--unshare-cgroup-try", "--new-session", "--die-with-parent"]
    if not online: out.append("--unshare-net")
    for name in ("DBUS_SYSTEM_BUS_ADDRESS", "SSH_AUTH_SOCK", "GPG_AGENT_INFO", "KDE_FULL_SESSION", "SESSION_MANAGER"):
        out += ["--unsetenv", name]
    out += ["--setenv", "DBUS_SESSION_BUS_ADDRESS", "disabled:"]          # not just unset: libdbus would start a bus of its own, which never quits
    if info_fd is not None: out += ["--info-fd", str(info_fd)]
    if cwd: out += ["--chdir", str(cwd)]
    return [*out, "--", *argv]


def inside(info: str, argv: list[str], cwd: pathlib.Path | None = None) -> list[str] | None:
    """argv, started in a sandbox that is already running, so two programs of one app can work together."""
    try:
        pid = int(json.loads(info)["child-pid"])
        ours = {n: os.readlink(f"/proc/self/ns/{n}") for n in ("user", "mnt", "pid", "uts", "net")}
        theirs = {n: os.readlink(f"/proc/{pid}/ns/{n}") for n in ours}
    except (ValueError, KeyError, OSError):
        return None
    if not shutil.which("nsenter"): return None
    where = [f"--wdns={cwd}"] if cwd else []
    spaces = [f"--{'mount' if n == 'mnt' else n}=/proc/{pid}/ns/{n}" for n in ours if ours[n] != theirs[n]]       # the network may be the normal one
    return ["nsenter", "--preserve-credentials", *spaces, *where, "--", *argv]
