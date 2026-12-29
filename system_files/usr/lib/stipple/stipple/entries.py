"""Start menu entries."""
from __future__ import annotations

import os
import pathlib
import subprocess

from . import one_line


def folder() -> pathlib.Path:
    return pathlib.Path(os.environ.get("XDG_DATA_HOME") or pathlib.Path.home() / ".local/share") / "applications"


def quote(arg: str) -> str:
    """One argument for an Exec= line. % has a meaning there, and so do these characters inside quotes."""
    arg = arg.replace("%", "%%")
    if arg and all(c.isalnum() or c in "-_./:=+,@%" for c in arg): return arg
    return '"' + "".join("\\" + c if c in '"`$\\' else c for c in arg) + '"'


def escape(value: str) -> str:
    """A value for a desktop file: one line, and backslashes doubled."""
    return value.replace("\\", "\\\\").replace("\n", " ").replace("\r", " ")


def write(ident: str, *, name: str, argv: list[str], icon: str = "", comment: str = "", categories: str = "", wmclass: str = "", terminal: bool = False,
          mimes: str = "", actions: dict[str, tuple[str, list[str]]] | None = None, extra: dict[str, str] | None = None, takes: str = "") -> pathlib.Path:
    """takes: %U or %f when it can open files."""
    lines = ["[Desktop Entry]", "Type=Application", f"Name={escape(one_line(name, 80))}", "Exec=" + escape(" ".join([*(quote(a) for a in argv), *([takes] if takes else [])])),
             f"Icon={escape(icon or 'application-x-executable')}", f"Terminal={'true' if terminal else 'false'}", "StartupNotify=true"]
    if comment: lines.append(f"Comment={escape(one_line(comment, 160))}")
    if categories: lines.append(f"Categories={categories}")
    if wmclass: lines.append(f"StartupWMClass={escape(wmclass)}")
    if mimes: lines.append(f"MimeType={mimes}")
    for k, v in (extra or {}).items(): lines.append(f"{k}={escape(v)}")
    if actions:
        lines.append("Actions=" + "".join(f"{k};" for k in actions))
        for k, (label, run) in actions.items():
            lines += ["", f"[Desktop Action {k}]", f"Name={escape(label)}", "Exec=" + escape(" ".join(quote(a) for a in run))]
    target = folder() / f"{ident}.desktop"
    target.parent.mkdir(parents=True, exist_ok=True)
    temporary = target.with_suffix(".tmp")
    temporary.write_text("\n".join(lines) + "\n")
    temporary.replace(target)
    return target


def remove(ident: str) -> None:
    (folder() / f"{ident}.desktop").unlink(missing_ok=True)


def refresh() -> None:
    """Tell the desktop right away; it would notice by itself after a while."""
    for argv in (["update-desktop-database", "-q", str(folder())], ["kbuildsycoca6", "--noincremental"]):
        try:
            subprocess.run(argv, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=30)
        except (OSError, subprocess.TimeoutExpired):
            pass
