#!/usr/bin/python3
"""winart.py: makes windows/data (dot letters, small fonts, icon, picture) from the same sources as Stipple's own look. Needs fonttools and Pillow or PyQt6."""
import io
import json
import pathlib
import re

from fontTools import subset
from fontTools.ttLib import TTFont
from fontTools.varLib import instancer

ROOT = pathlib.Path(__file__).resolve().parents[1]; OUT = ROOT / "windows/data"; FONTS = next((ROOT / "system_files/usr/share/fonts").iterdir())
LETTERS = [*range(0x20, 0x7F), *range(0xA0, 0x180), 0x2013, 0x2014, 0x2018, 0x2019, 0x201C, 0x201D, 0x2022, 0x2026, 0x20AC, 0x2192]


def dots() -> dict:
    source = (ROOT / "system_files/usr/lib64/qt6/qml/os/stipple/kit/Glyphs.js").read_text(); out, glyphs = [], {}
    for name, mark in (("font", "F"), ("glyphs", "G")):
        found = json.loads(re.search(r"var " + name + r" = (\{.*?\n?\});?\s*(?=\nvar|\Z)", source, re.S)[1]); glyphs = found
        out += [f"{mark}\t{key}\t{'/'.join(rows)}" for key, rows in found.items()]
    (OUT / "dots.txt").write_text("\n".join(out) + "\n"); return glyphs


def font(source: str, target: str, family: str, axes: dict) -> None:
    f = TTFont(FONTS / source)
    if axes: f = instancer.instantiateVariableFont(f, axes, inplace=False)
    options = subset.Options(); options.name_IDs = [0, 1, 2, 3, 4, 5, 6, 13, 14]; options.layout_features = ["kern", "mark", "ccmp"]; options.hinting = False; options.notdef_outline = True
    s = subset.Subsetter(options); s.populate(unicodes=LETTERS); s.subset(f)
    for record in list(f["name"].names):                                                # one family with one style each, or Windows mixes them up
        if record.nameID in (16, 17, 21, 22, 25): f["name"].removeNames(nameID=record.nameID)
    for number, text in ((1, family), (2, "Regular"), (3, family + " Stipple"), (4, family), (6, family.replace(" ", ""))): f["name"].setName(text, number, 3, 1, 0x409); f["name"].setName(text, number, 1, 0, 0)
    f["OS/2"].usWeightClass = 400; f["OS/2"].fsSelection = f["OS/2"].fsSelection & ~0x21 | 0x40; f["head"].macStyle = 0
    f.save(OUT / target); print(target, (OUT / target).stat().st_size)


def pictures(glyphs: dict) -> None:
    import os; os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PyQt6.QtCore import QBuffer, QRectF, Qt
    from PyQt6.QtGui import QColor, QGuiApplication, QImage, QPainter
    app = QGuiApplication([]); entries = []
    for size in (16, 24, 32, 48, 64, 256):
        image = QImage(size, size, QImage.Format.Format_ARGB32); image.fill(0); p = QPainter(image); p.setRenderHint(QPainter.RenderHint.Antialiasing); p.setPen(Qt.PenStyle.NoPen); p.setBrush(QColor("#0c0c0e")); p.drawRoundedRect(QRectF(0, 0, size, size), size * .24, size * .24)
        rows = glyphs["logo"]; wide = max(len(rows), len(rows[0])); step = size * .7 / wide; left, top = (size - step * len(rows[0])) / 2, (size - step * len(rows)) / 2
        for y, row in enumerate(rows):
            for x, c in enumerate(row):
                if c != ".": p.setBrush(QColor("#e01b24" if c == "r" else "#f2f1ee")); p.drawEllipse(QRectF(left + x * step + step * .08, top + y * step + step * .08, step * .84, step * .84))
        p.end(); b = QBuffer(); b.open(QBuffer.OpenModeFlag.WriteOnly); image.save(b, "PNG"); entries.append((size, bytes(b.data())))
    head = io.BytesIO(); at = 6 + 16 * len(entries); head.write((0).to_bytes(2, "little") + (1).to_bytes(2, "little") + len(entries).to_bytes(2, "little"))
    for size, data in entries: head.write(bytes([size % 256, size % 256, 0, 0]) + (1).to_bytes(2, "little") + (32).to_bytes(2, "little") + len(data).to_bytes(4, "little") + at.to_bytes(4, "little")); at += len(data)
    (OUT / "stipple.ico").write_bytes(head.getvalue() + b"".join(d for _, d in entries))
    planet = QImage(str(ROOT / "system_files/usr/share/stipple/grub/1.5/planet.png")); print("planet", planet.width(), planet.height()); planet.scaled(900, 900, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation).save(str(OUT / "planet.png")); del app


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True); names = dots()
    font("Inter.ttf", "sans.ttf", "Stipple Sans", {"wght": 400, "opsz": 14}); font("Inter.ttf", "sans-bold.ttf", "Stipple Sans Bold", {"wght": 600, "opsz": 14}); font("SpaceMono-Regular.ttf", "mono.ttf", "Stipple Mono", {}); pictures(names)
