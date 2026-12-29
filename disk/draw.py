#!/usr/bin/env python3
"""Draws the pictures and letters in disk/look, for the few minutes in which Fedora's installer is on the screen. They travel inside its instructions, so they are small.

    python3 disk/draw.py                   needs Pillow and fontTools. The style sheet in that folder is written by hand
"""
import pathlib
import sys

from fontTools import subset, ttLib
from fontTools.varLib import instancer
from PIL import Image

ROOT = pathlib.Path(__file__).resolve().parent.parent; sys.path.insert(0, str(ROOT / "tools"))
import glyphs as dots  # noqa: E402
from theme import FONTS, SHARE, picture, spell  # noqa: E402

LOOK = ROOT / "disk/look"
LETTERS = [*range(0x20, 0x7f), *range(0xa0, 0x180), 0x2013, 0x2014, 0x2018, 0x2019, 0x201c, 0x201d, 0x2026]          # for other languages, the installer takes its own


def pictures() -> None:
    planet = Image.open(SHARE / "stipple/grub/1/planet.png").convert("L").point(lambda v: round(v * 0.27)); planet.quantize(12).save(LOOK / "planet.png", optimize=True)      # dark: words lie on it
    logo, word = picture(dots.glyphs()["logo"], 6, pad=1), picture(spell("STIPPLE"), 3.2); sheet = Image.new("RGBA", (max(logo.width, word.width), logo.height + 22 + word.height), (0, 0, 0, 255))
    sheet.alpha_composite(logo, (0, 0)); sheet.alpha_composite(word, (0, logo.height + 22)); sheet.convert("RGB").quantize(64).save(LOOK / "word.png", optimize=True)


def letters() -> None:
    for name, called, axes in ("Doto", "Stipple Dots", {"wght": 900, "ROND": 0}), ("SpaceMono-Regular", "Stipple Mono", None):
        font = ttLib.TTFont(FONTS / f"{name}.ttf")
        if axes: font = instancer.instantiateVariableFont(font, {a.axisTag: axes.get(a.axisTag, a.defaultValue) for a in font["fvar"].axes})
        cut = subset.Subsetter(subset.Options(layout_features=[], hinting=False, notdef_outline=True)); cut.populate(unicodes=LETTERS); cut.subset(font)
        for n in list(font["name"].names):                                       # found under one plain name, whatever its weight was called
            if n.nameID in (1, 4): n.string = called
            elif n.nameID == 6: n.string = called.replace(" ", "")
            elif n.nameID == 2: n.string = "Regular"
            elif n.nameID in (16, 17, 21, 22, 25): font["name"].names.remove(n)
        font["OS/2"].usWeightClass, font["OS/2"].fsSelection, font["head"].macStyle = 400, 0x40, 0; font.save(LOOK / f"{name}.ttf")


if __name__ == "__main__": pictures(); letters(); print(*(f"{f.name} {f.stat().st_size}" for f in sorted(LOOK.iterdir())), sep="\n")
