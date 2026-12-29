"""The apps that come with Stipple OS."""
from __future__ import annotations

import os
import pathlib
import re
import unicodedata

SHARE = pathlib.Path("/usr/share/stipple")
QML = pathlib.Path(__file__).resolve().parent.parent / "qml"


def data(*parts: str) -> pathlib.Path:
    """Where our apps keep things. Links are followed, because a sandbox only sees the real place."""
    base = pathlib.Path(os.environ.get("XDG_DATA_HOME") or pathlib.Path.home() / ".local/share")
    return pathlib.Path(os.path.realpath(base)).joinpath("stipple", *parts)


def cache(*parts: str) -> pathlib.Path:
    base = pathlib.Path(os.environ.get("XDG_CACHE_HOME") or pathlib.Path.home() / ".cache")
    return base.joinpath("stipple", *parts)


def slug(text: str, fallback: str = "app") -> str:
    """A short name that is safe as a folder and file name."""
    text = text.replace("++", " plus plus").replace("#", " sharp")
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", text).strip("-")[:48].strip("-") or fallback


def one_line(text: object, limit: int = 120) -> str:
    """Text that came out of a file, made safe to show: no control characters, no line breaks, not endless."""
    clean = "".join(c if c.isprintable() else " " for c in str(text or ""))
    clean = re.sub(r"\s+", " ", clean).strip()
    return clean if len(clean) <= limit else clean[:limit - 1].rstrip() + "…"


def size_text(size: float) -> str:
    """12 MB, 1.4 GB, 2 TB"""
    for unit in ("bytes", "KB", "MB", "GB", "TB"):
        if size < 1000 or unit == "TB": return f"{size:.0f} {unit}" if size >= 10 or unit == "bytes" else f"{size:.1f}".removesuffix(".0") + f" {unit}"
        size /= 1000
