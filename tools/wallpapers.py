#!/usr/bin/env python3
"""Draw the wallpapers. All shapes are computed here; nothing is taken from anyone else's artwork.

    python3 tools/wallpapers.py            writes system_files/usr/share/wallpapers/Stipple*/
"""
from __future__ import annotations

import json
import pathlib
import sys

import numpy as np
from PIL import Image

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "system_files/usr/share/wallpapers"
RED = np.array([224, 22, 32], float)
SIZES = [(3840, 2160), (5120, 2160), (3840, 2400)]


def smooth(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


class Canvas:
    """Working in units of the picture height, so every shape has the same size on any screen shape."""

    def __init__(self, w, h, base=0.0):
        self.w, self.h = w, h
        self.y, self.x = np.mgrid[0:h, 0:w].astype(np.float32) / h
        self.ratio = w / h
        self.px = 1 / h
        self.rgb = np.full((h, w, 3), base, np.float32)

    def add(self, amount, colour=(1, 1, 1)):
        self.rgb += amount[..., None] * np.asarray(colour, np.float32)

    def over(self, alpha, colour):
        self.rgb += alpha[..., None] * (np.asarray(colour, np.float32) - self.rgb)

    def dots(self, pitch, radius, ox=0.0, oy=0.0):
        """Coverage of a dot grid; radius may be an array the size of the picture."""
        dx = (self.x - ox) % pitch - pitch / 2
        dy = (self.y - oy) % pitch - pitch / 2
        return np.clip((radius - np.hypot(dx, dy)) / self.px + 0.5, 0, 1)

    def cell(self, pitch, ox=0.0, oy=0.0):
        """Centre of the grid cell each pixel belongs to."""
        return (np.floor((self.x - ox) / pitch) + 0.5) * pitch + ox, (np.floor((self.y - oy) / pitch) + 0.5) * pitch + oy

    def box(self, x0, y0, x1, y1, alpha=1.0, colour=(255, 255, 255)):
        a, b, c, d = (int(round(v * self.h)) for v in (x0, y0, x1, y1))
        self.rgb[b:max(d, b + 1), a:max(c, a + 1)] += alpha * (np.asarray(colour, np.float32) - self.rgb[b:max(d, b + 1), a:max(c, a + 1)])

    def dot(self, x, y, r, alpha=1.0, colour=(255, 255, 255)):
        self.over(np.clip((r - np.hypot(self.x - x, self.y - y)) / self.px + 0.5, 0, 1) * alpha, colour)

    def save(self, path):
        rng = np.random.default_rng(7)
        noise = rng.normal(0, 0.8, (self.h, self.w, 1)).astype(np.float32)          # keeps dark fades from banding
        out = np.clip(self.rgb + noise * (self.rgb.mean(2, keepdims=True) > 0.4), 0, 255).round().astype(np.uint8)
        path.parent.mkdir(parents=True, exist_ok=True)
        Image.fromarray(out).save(path, quality=93, subsampling=0, optimize=path.suffix == ".jpg")


def furniture(c, ink=255.0, line=0.30):
    """The thin construction lines and marker dots."""
    w, t, tone = c.ratio, max(1, round(c.h / 1080)) / c.h, (ink,) * 3
    c.box(0.070, 0.861, w, 0.861 + t, line, tone)
    c.box(0.0375, 0.030, 0.0375 + t, 0.812, line * 0.8, tone)
    for i in range(4):
        for j in range(2):
            c.dot(0.0375 + j * 0.0125, 0.842 + i * 0.0125, 0.0013, 0.55, tone)
    for i in range(5):
        c.dot(w - 0.0333, 0.064 + i * 0.0157, 0.0034, 1 if i == 2 else 0.5, RED if i == 2 else tone)


def stripe(c, x0, x1):
    m = (np.clip((c.x - x0) / c.px + 0.5, 0, 1) * np.clip((x1 - c.x) / c.px + 0.5, 0, 1))
    y = c.y
    level = 1.0 - 0.72 * smooth(0.18, 0.74, y) + 0.60 * smooth(0.80, 1.0, y)
    c.over(m, (0, 0, 0))
    c.add(m * level, RED)


def orbit(w, h):
    c = Canvas(w, h)
    r = c.ratio
    cx, cy, R = r - 0.155, 0.455, 0.640
    light = np.array([-0.72, 0.52, 0.30]); light /= np.linalg.norm(light)

    def shade(x, y):
        nx, ny = (x - cx) / R, (y - cy) / R
        nz = np.sqrt(np.clip(1 - nx * nx - ny * ny, 0, 1))
        lit = np.clip(nx * light[0] + ny * light[1] + nz * light[2], 0, 1)
        return lit, nz

    d = np.hypot(c.x - cx, c.y - cy)
    inside = np.clip((R - d) / c.px + 0.5, 0, 1)
    lit, nz = shade(c.x, c.y)
    c.over(inside, (0, 0, 0))
    c.add(inside * (6 + 24 * lit ** 2.6))
    # the stippling: dots that grow where the light falls
    pitch = 0.0088
    gx, gy = c.cell(pitch)
    glit, gnz = shade(gx, gy)
    whole = np.hypot(gx - cx, gy - cy) < R - pitch * 0.55
    grow = pitch * (0.10 + 0.34 * glit ** 1.35) * whole
    c.add(c.dots(pitch, grow) * whole * (8 + 84 * glit ** 2.1))
    # bright rim on the lit side, with a soft glow outside it
    ang = ((c.x - cx) * light[0] + (c.y - cy) * light[1]) / np.maximum(d, 1e-6) / np.hypot(light[0], light[1])
    edge = np.clip(ang, 0, 1) ** 3.2
    c.add(np.exp(-((d - R + 0.0012) / 0.0016) ** 2) * edge * 215)
    c.add(np.exp(-np.clip(d - R, 0, None) / 0.030) * (d > R) * edge * 34)
    c.add(np.exp(-np.clip(R - d, 0, None) / 0.060) * (d <= R) * edge * 40)
    stripe(c, r - 0.1845, r - 0.1225)
    furniture(c)
    return c


def field(w, h):
    """A dot field with a swell running through it and one red dot."""
    c = Canvas(w, h)
    pitch = 0.0185
    ox, oy = (c.ratio % pitch) / 2, (1 % pitch) / 2
    gx, gy = c.cell(pitch, ox, oy)
    u, v = gx / c.ratio, gy
    wave = 0.5 + 0.5 * np.sin(6.0 * u + 2.4 * np.sin(2.6 * v + 1.2) + 3.4 * v)
    wave *= 0.5 + 0.5 * np.sin(3.1 * u - 4.2 * v + 0.7)
    level = np.clip(wave, 0, 1) ** 1.6
    dots = c.dots(pitch, pitch * (0.07 + 0.30 * level), ox, oy)
    c.add(dots * (26 + 205 * level ** 1.3))
    rx, ry = (np.floor((c.ratio * 0.715 - ox) / pitch) + 0.5) * pitch + ox, (np.floor((0.40 - oy) / pitch) + 0.5) * pitch + oy
    c.over(np.clip((pitch * 0.62 - np.hypot(c.x - rx, c.y - ry)) / c.px + 0.5, 0, 1), (0, 0, 0))
    c.dot(rx, ry, pitch * 0.44, 1, RED)
    return c


def void(w, h):
    """Nearly nothing: black, the lines and the stripe's thin cousin. Kind to OLED screens."""
    c = Canvas(w, h)
    furniture(c, line=0.22)
    c.box(c.ratio - 0.1535, 0, c.ratio - 0.1515, 1, 1, RED)
    return c


def paper(w, h):
    c = Canvas(w, h, 233.0)
    c.rgb[...] = (236, 234, 229)
    pitch = 0.0110
    gx, gy = c.cell(pitch)
    cx, cy, R = c.ratio * 0.70, 0.47, 0.335
    d = np.hypot(gx - cx, gy - cy) / R
    nz = np.sqrt(np.clip(1 - d * d, 0, 1))
    lit = np.clip((gx - cx) / R * -0.55 + (gy - cy) / R * -0.55 + nz * 0.63, 0, 1)
    size = pitch * np.clip(0.60 - 0.50 * lit, 0.07, 0.60) * (d < 0.985)
    c.over(c.dots(pitch, size) * (d < 0.985), (14, 14, 15))
    c.over(c.dots(pitch, np.full_like(d, pitch * 0.075)) * (d >= 1.03) * 0.35, (60, 60, 62))
    stripe_x = c.ratio - 0.1845
    c.box(stripe_x, 0, stripe_x + 0.062, 1, 1, RED)
    furniture(c, ink=20.0, line=0.35)
    return c


SETS = {
    "StippleOrbit": ("Orbit", orbit), "StippleField": ("Field", field),
    "StippleVoid": ("Void", void), "StipplePaper": ("Paper", paper),
}

if __name__ == "__main__":
    only = sys.argv[1:]
    if only and only[0] == "--preview":                      # wallpapers.py --preview Name out.png
        SETS[only[1]][1](1920, 1080).save(pathlib.Path(only[2]))
        raise SystemExit
    for ident, (name, draw) in SETS.items():
        if only and ident not in only: continue
        for w, h in SIZES:
            draw(w, h).save(OUT / ident / f"contents/images/{w}x{h}.jpg")
        shot = Image.open(OUT / ident / "contents/images/3840x2160.jpg").resize((640, 360), Image.LANCZOS)
        shot.save(OUT / ident / "contents/screenshot.jpg", quality=90)
        meta = {"KPlugin": {"Id": ident, "Name": f"Stipple {name}", "License": "CC-BY-SA-4.0", "Authors": [{"Name": "Stipple OS"}]}}
        (OUT / ident / "metadata.json").write_text(json.dumps(meta, indent=4) + "\n")
        print(ident)
