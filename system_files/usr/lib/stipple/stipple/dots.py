"""Dot-matrix icons, for apps that people make themselves."""
from __future__ import annotations

import functools
import json
import pathlib

from . import SHARE

INKS = {"white": "#ffffff", "red": "#e01b24", "amber": "#f2b84b", "green": "#8fd19e", "blue": "#7fb2f0"}


@functools.cache
def glyphs() -> dict[str, list[str]]:
    try: return json.loads((SHARE / "glyphs.json").read_text())
    except (OSError, ValueError): return {}


def svg(rows: list[str], ink: str = "#ffffff", size: int = 64, area: int = 52) -> str:
    """The same drawing as our own app icons. The accent dots turn white when the rest is red."""
    pitch = min(area / max(len(rows[0]), len(rows)), 7.2)
    left, top = (size - (len(rows[0]) - 1) * pitch) / 2, (size - (len(rows) - 1) * pitch) / 2
    accent = "#ffffff" if ink == INKS["red"] else INKS["red"]
    out = [f'<circle cx="{left + x * pitch:.2f}" cy="{top + y * pitch:.2f}" r="{pitch * 0.41:.2f}" fill="{accent if c == "r" else ink}"{" fill-opacity=\'.45\'" if c == "o" else ""}/>'
           for y, row in enumerate(rows) for x, c in enumerate(row) if c != "."]
    return f'<svg xmlns="http://www.w3.org/2000/svg" width="{size}" height="{size}" viewBox="0 0 {size} {size}">{"".join(out)}</svg>'


def write(glyph: str, ink: str, target: pathlib.Path) -> pathlib.Path:
    rows = glyphs().get(glyph) or glyphs().get("terminal") or ["#"]
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(svg(rows, INKS.get(ink, "#ffffff")))
    return target
