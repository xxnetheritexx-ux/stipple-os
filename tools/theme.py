#!/usr/bin/env python3
"""Generate the parts of the theme that are drawn by rule: colours, Plasma style, window frames, icons, boot screen.

    python3 tools/theme.py                 writes into system_files/
"""
from __future__ import annotations

import json
import math
import pathlib

from PIL import Image, ImageDraw, ImageFont

import glyphs as dots

ROOT = pathlib.Path(__file__).resolve().parent.parent
SHARE = ROOT / "system_files/usr/share"
FONTS = SHARE / "fonts/stipple"

BLACK, PANEL, CARD, HIGH, PRESS, LINE = "#000000", "#0c0c0e", "#161618", "#212124", "#2b2b2f", "#28282c"
TEXT, DIM, FAINT, RED, RED_HI, PAPER, INK = "#f2f1ee", "#96959a", "#57565c", "#e01b24", "#f23a42", "#eceae5", "#0b0b0c"


def write(path: pathlib.Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text.rstrip("\n") + "\n")


def rgb(colour: str) -> str:
    return ",".join(str(int(colour[i:i + 2], 16)) for i in (1, 3, 5))


# --- colours -----------------------------------------------------------------------------------------------------

def scheme() -> str:
    def group(name, back, alt, fore=TEXT, dim=DIM):
        return f"""[Colors:{name}]
BackgroundAlternate={rgb(alt)}
BackgroundNormal={rgb(back)}
DecorationFocus={rgb(RED)}
DecorationHover={rgb(RED_HI)}
ForegroundActive={rgb(RED_HI)}
ForegroundInactive={rgb(dim)}
ForegroundLink={rgb(RED_HI)}
ForegroundNegative={rgb(RED_HI)}
ForegroundNeutral={rgb("#f2b84b")}
ForegroundNormal={rgb(fore)}
ForegroundPositive={rgb("#8fd19e")}
ForegroundVisited={rgb("#b9b8bd")}
"""
    return f"""[ColorEffects:Disabled]
Color={rgb("#38383c")}
ColorAmount=0
ColorEffect=0
ContrastAmount=0.65
ContrastEffect=1
IntensityAmount=0.1
IntensityEffect=2

[ColorEffects:Inactive]
ChangeSelectionColor=true
Color={rgb("#707074")}
ColorAmount=0.025
ColorEffect=2
ContrastAmount=0.1
ContrastEffect=2
Enable=false
IntensityAmount=0
IntensityEffect=0

{group("Button", HIGH, PRESS)}
{group("Complementary", PANEL, CARD)}
{group("Header", PANEL, CARD)}
{group("Header][Inactive", PANEL, CARD, DIM, FAINT)}
{group("Selection", RED, "#a3131a", "#ffffff", "#ffd9da")}
{group("Tooltip", CARD, HIGH)}
{group("View", BLACK, "#0e0e10")}
{group("Window", PANEL, CARD)}
[General]
ColorScheme=StippleDark
Name=Stipple Dark
accentColor={rgb(RED)}
shadeSortColumn=true

[KDE]
contrast=2

[WM]
activeBackground={rgb(PANEL)}
activeBlend={rgb(TEXT)}
activeForeground={rgb(TEXT)}
inactiveBackground={rgb(PANEL)}
inactiveBlend={rgb(DIM)}
inactiveForeground={rgb(DIM)}
"""


def kdeglobals() -> str:
    """The system-wide defaults. The colours are repeated here for programs that start before anyone signs in."""
    colours = scheme().replace("[General]\nColorScheme=StippleDark\nName=Stipple Dark\naccentColor=%s\nshadeSortColumn=true\n\n[KDE]\ncontrast=2\n\n" % rgb(RED), "")
    return f"""[KDE]
LookAndFeelPackage=os.stipple.desktop
widgetStyle=Breeze
SingleClick=false
contrast=2

[KDE Control Module Restrictions][$i]
kcm_updates=false
kcm_gamecontroller=false

[General]
ColorScheme=StippleDark
Name=Stipple Dark
accentColor={rgb(RED)}
shadeSortColumn=true
font=Inter,10,-1,5,400,0,0,0,0,0,0,0,0,0,0,1
menuFont=Inter,10,-1,5,400,0,0,0,0,0,0,0,0,0,0,1
toolBarFont=Inter,9,-1,5,400,0,0,0,0,0,0,0,0,0,0,1
smallestReadableFont=Inter,8,-1,5,400,0,0,0,0,0,0,0,0,0,0,1
fixed=JetBrains Mono,10,-1,5,400,0,0,0,0,0,0,0,0,0,0,1

[Icons]
Theme=Stipple

{colours}activeFont=Inter,10,-1,5,600,0,0,0,0,0,0,0,0,0,0,1
"""


KONSOLE = {
    "Background": "#000000", "BackgroundIntense": "#161618", "BackgroundFaint": "#000000",
    "Foreground": TEXT, "ForegroundIntense": "#ffffff", "ForegroundFaint": DIM,
    "Color0": "#161618", "Color1": RED, "Color2": "#8fd19e", "Color3": "#f2b84b",
    "Color4": "#9fb4d8", "Color5": "#d7a3c4", "Color6": "#a7d3d6", "Color7": "#d8d7d3",
    "Color0Intense": FAINT, "Color1Intense": RED_HI, "Color2Intense": "#b0e5bc", "Color3Intense": "#ffd07a",
    "Color4Intense": "#c2d2ee", "Color5Intense": "#eec4de", "Color6Intense": "#c6e9eb", "Color7Intense": "#ffffff",
}


# --- stretchable frames (Plasma's FrameSvg format) ------------------------------------------------------------------

class Sheet:
    """Collects named pieces and lays them out on one SVG canvas."""

    def __init__(self):
        self.parts, self.x = [], 0

    def put(self, ident: str, w: float, h: float, body: str) -> None:
        # the invisible rectangle pins the piece to exactly w x h
        self.parts.append(f'<g id="{ident}" transform="translate({self.x} 0)"><rect width="{w:g}" height="{h:g}" '
                          f'fill="#000" fill-opacity="0"/>{body}</g>')
        self.x += math.ceil(w) + 4

    def hint(self, ident: str, w: float, h: float) -> None:
        self.parts.append(f'<rect id="{ident}" x="{self.x}" width="{w:g}" height="{h:g}" fill="#0f0"/>')
        self.x += math.ceil(w) + 4

    def margins(self, prefix: str, top, right, bottom, left) -> None:
        for side, v in (("top", top), ("right", right), ("bottom", bottom), ("left", left)):
            self.hint(f"{prefix}hint-{side}-margin", v if side in ("left", "right") else 4, v if side in ("top", "bottom") else 4)

    def frame(self, prefix: str, r: float, fill: str, line: str | None = None, *, foot: str | None = None, foot_h: float = 3,
              gap: float = 0, opacity: float = 1) -> None:
        """A rounded box in nine pieces. gap leaves a see-through edge; foot draws a strip along the bottom."""
        c, m, g = r + gap, 32, gap
        o = f' fill-opacity="{opacity:g}"' if opacity < 1 else ""

        def corner(rad, inset, colour):
            e = g + inset
            q = max(rad - inset, 0)
            return f'<path d="M{e:g} {e + q:g}A{q:g} {q:g} 0 0 1 {e + q:g} {e:g}H{c:g}V{c:g}H{e:g}Z" fill="{colour}"{o}/>'

        def side(inset, colour):
            e = g + inset
            return f'<rect width="{m}" height="{c - e:g}" y="{e:g}" fill="{colour}"{o}/>'

        layers = [(0, line), (1, fill)] if line else [(0, fill)]
        cor = "".join(corner(r, i, k) for i, k in layers)
        sid = "".join(side(i, k) for i, k in layers)
        bottom = ""
        if foot:
            bottom = f'<rect width="{m}" height="{foot_h:g}" y="{g + 1:g}" fill="{foot}"/>'
        turn = {"topleft": "", "topright": f"translate({c:g} 0) scale(-1 1)", "bottomleft": f"translate(0 {c:g}) scale(1 -1)",
                "bottomright": f"translate({c:g} {c:g}) scale(-1 -1)"}
        for name, t in turn.items():
            self.put(prefix + name, c, c, f'<g transform="{t}">{cor}</g>' if t else cor)
        self.put(prefix + "top", m, c, sid)
        self.put(prefix + "bottom", m, c, f'<g transform="translate(0 {c:g}) scale(1 -1)">{sid}{bottom}</g>')
        self.put(prefix + "left", c, m, f'<g transform="rotate(90) scale(1 -1)">{sid}</g>')
        self.put(prefix + "right", c, m, f'<g transform="translate({c:g} 0) rotate(90)">{sid}</g>')
        self.put(prefix + "center", m, m, f'<rect width="{m}" height="{m}" fill="{fill}"{o}/>')

    def ring(self, prefix: str, r: float, colour: str, w: float = 1.5) -> None:
        """Only the outline of a rounded box, to lay over another one."""
        c, m, e = r, 16, w / 2
        arc = f'<path d="M{e:g} {c:g}A{c - e:g} {c - e:g} 0 0 1 {c:g} {e:g}" fill="none" stroke="{colour}" stroke-width="{w:g}"/>'
        for name, t in {"topleft": "", "topright": f"translate({c:g} 0) scale(-1 1)", "bottomleft": f"translate(0 {c:g}) scale(1 -1)",
                        "bottomright": f"translate({c:g} {c:g}) scale(-1 -1)"}.items():
            self.put(prefix + name, c, c, f'<g transform="{t}">{arc}</g>')
        self.put(prefix + "top", m, c, f'<rect width="{m}" height="{w:g}" fill="{colour}"/>')
        self.put(prefix + "bottom", m, c, f'<rect width="{m}" height="{w:g}" y="{c - w:g}" fill="{colour}"/>')
        self.put(prefix + "left", c, m, f'<rect width="{w:g}" height="{m}" fill="{colour}"/>')
        self.put(prefix + "right", c, m, f'<rect width="{w:g}" height="{m}" x="{c - w:g}" fill="{colour}"/>')
        self.put(prefix + "center", m, m, "")

    def disc(self, ident: str, size: float, colour: str, r: float | None = None, line: str | None = None) -> None:
        edge = f' stroke="{line}" stroke-width="2"' if line else ""
        self.put(ident, size, size, f'<circle cx="{size / 2:g}" cy="{size / 2:g}" r="{(r or size / 2) - (1 if line else 0):g}" fill="{colour}"{edge}/>')

    def plain(self, prefix: str, colour: str, opacity: float = 1) -> None:
        self.put(prefix + "center", 32, 32, f'<rect width="32" height="32" fill="{colour}" fill-opacity="{opacity:g}"/>')

    def svg(self, h: int = 64) -> str:
        return f'<svg xmlns="http://www.w3.org/2000/svg" width="{self.x}" height="{h}" viewBox="0 0 {self.x} {h}">\n' \
               + "\n".join(self.parts) + "\n</svg>"


def plasma_style() -> None:
    base = SHARE / "plasma/desktoptheme/stipple"
    write(base / "metadata.json", json.dumps({
        "KPlugin": {"Id": "stipple", "Name": "Stipple", "Description": "Black panels, dot-matrix details, one red", "License": "GPL-3.0",
                    "Version": "1.0", "Authors": [{"Name": "Stipple OS"}]}, "X-Plasma-API": "5.0"}, indent=4))
    write(base / "colors", scheme())
    write(base / "plasmarc", "[AdaptiveTransparency]\nenabled=false\n\n[ContrastEffect]\nenabled=false\n\n[BlurBehindEffect]\nenabled=false\n\n[Shadow]\nenabled=true")

    s = Sheet(); s.frame("", 22, PANEL, LINE); s.hint("hint-tile-center", 8, 8); s.margins("", 14, 14, 14, 14)
    for d in ("dialogs", "solid/dialogs", "opaque/dialogs", "translucent/dialogs"):
        write(base / d / "background.svg", s.svg())

    s = Sheet()
    s.frame("", 18, PANEL, LINE); s.margins("", 4, 4, 4, 4)                       # the dock
    s.plain("north-", BLACK)                                                          # the top bar: just black
    for side in ("top", "bottom"): s.put(f"north-{side}", 32, 2, f'<rect width="32" height="2" fill="{BLACK}"/>')
    for side in ("left", "right"): s.put(f"north-{side}", 2, 32, f'<rect width="2" height="32" fill="{BLACK}"/>')
    for k in ("topleft", "topright", "bottomleft", "bottomright"): s.put(f"north-{k}", 2, 2, f'<rect width="2" height="2" fill="{BLACK}"/>')
    s.margins("north-", 1, 6, 1, 6)
    s.plain("thick-", PANEL); s.margins("thick-", 4, 6, 4, 6)
    for d in ("widgets", "solid/widgets", "opaque/widgets", "translucent/widgets"):
        write(base / d / "panel-background.svg", s.svg())

    s = Sheet(); s.frame("", 20, CARD); s.hint("hint-stretch-borders", 8, 8); s.margins("", 14, 14, 14, 14)
    for d in ("widgets", "translucent/widgets", "opaque/widgets", "solid/widgets"):
        write(base / d / "background.svg", s.svg())

    s = Sheet(); s.frame("", 10, CARD, LINE); s.margins("", 8, 10, 8, 10)
    for d in ("widgets", "solid/widgets", "opaque/widgets", "translucent/widgets"):
        write(base / d / "tooltip.svg", s.svg())

    s = Sheet()
    s.frame("normal-", 12, "#1b1b1e", foot=FAINT, gap=1)
    s.frame("minimized-", 12, "#111113", foot="#3a3a3e", gap=1)
    s.frame("focus-", 12, "#2d2d31", foot=RED, gap=1)
    s.frame("hover-", 12, "#313136", foot=DIM, gap=1)
    s.frame("attention-", 12, "#3a1114", foot=RED_HI, gap=1)
    s.frame("progress-", 12, "#5a0f14", gap=1)
    s.margins("normal-", 7, 7, 7, 7)
    s.put("group-expander-top", 8, 8, f'<circle cx="4" cy="4" r="2" fill="{DIM}"/>')
    s.put("group-expander-bottom", 8, 8, f'<circle cx="4" cy="4" r="2" fill="{DIM}"/>')
    s.put("group-expander-left", 8, 8, f'<circle cx="4" cy="4" r="2" fill="{DIM}"/>')
    s.put("group-expander-right", 8, 8, f'<circle cx="4" cy="4" r="2" fill="{DIM}"/>')
    write(base / "widgets/tasks.svg", s.svg())

    s = Sheet()
    s.frame("normal-", 10, CARD, opacity=0.01); s.frame("hover-", 10, HIGH); s.frame("selected-", 10, "#2d2d31", RED); s.frame("selected+hover-", 10, "#34343a", RED)
    write(base / "widgets/viewitem.svg", s.svg())

    s = Sheet()
    s.frame("normal-", 10, CARD, opacity=0.01); s.frame("hover-", 10, HIGH); s.frame("pressed-", 10, PRESS); s.frame("section-", 10, CARD)
    s.put("separator", 32, 1, f'<rect width="32" height="1" fill="{LINE}"/>')
    for p in ("normal-", "pressed-", "section-"): s.margins(p, 6, 8, 6, 8)
    write(base / "widgets/listitem.svg", s.svg())

    # tray pop-ups put their title on this strip; keep it flat so it blends into the pop-up
    s = Sheet()
    for p in ("header-", "footer-"): s.frame(p, 12, PANEL, opacity=0.01)
    s.margins("", 4, 4, 4, 4)
    write(base / "widgets/plasmoidheading.svg", s.svg())


def controls() -> None:
    """Text boxes, buttons, sliders and switches in tray pop-ups, on the lock screen and on the login screen."""
    base = SHARE / "plasma/desktoptheme/stipple/widgets"

    s = Sheet()
    s.frame("base-", 12, CARD, LINE); s.ring("hover-", 12, FAINT); s.ring("focus-", 12, RED); s.ring("focusframe-", 12, RED)
    s.margins("base-", 7, 10, 7, 12)
    for p in ("hover-", "focus-", "focusframe-"): s.margins(p, 0.001, 0.001, 0.001, 0.001)
    s.hint("hint-focus-over-base", 2, 2); s.hint("hint-tile-center", 2, 2)
    write(base / "lineedit.svg", s.svg())

    s = Sheet()
    s.frame("normal-", 12, HIGH); s.frame("pressed-", 12, PRESS); s.ring("hover-", 12, FAINT); s.ring("focus-", 12, RED)
    s.frame("toolbutton-hover-", 10, HIGH); s.frame("toolbutton-pressed-", 10, "#333338"); s.ring("toolbutton-focus-", 10, RED)
    for p in ("normal-", "pressed-"): s.margins(p, 7, 12, 7, 12)
    for p in ("hover-", "focus-", "toolbutton-focus-"): s.margins(p, 0.001, 0.001, 0.001, 0.001)
    for p in ("toolbutton-hover-", "toolbutton-pressed-"): s.margins(p, 5, 6, 5, 6)
    write(base / "button.svg", s.svg())

    s = Sheet()
    s.frame("groove-", 2, "#3a3a3f"); s.frame("groove-highlight-", 2, TEXT)
    for d in ("horizontal", "vertical"):
        s.disc(f"{d}-slider-handle", 18, "#ffffff", 7.5); s.disc(f"{d}-slider-hover", 18, "none", 9, DIM); s.disc(f"{d}-slider-focus", 18, "none", 9, RED)
    s.hint("hint-handle-size", 18, 18); s.hint("hint-tile-center", 2, 2)
    write(base / "slider.svg", s.svg())

    s = Sheet()
    s.frame("inactive-", 10, "#3a3a3f"); s.frame("active-", 10, RED)
    s.disc("handle", 20, "#ffffff", 7); s.disc("handle-hover", 20, "#ffffff", 8); s.disc("handle-pressed", 20, PAPER, 7); s.disc("handle-focus", 20, "none", 10, TEXT)
    s.hint("hint-bar-size", 40, 20); s.hint("hint-stretch-borders", 4, 4)
    write(base / "switch.svg", s.svg())

    s = Sheet()
    for d in ("horizontal", "vertical"): s.frame(f"background-{d}-", 3, PANEL, opacity=0.01)
    s.frame("slider-", 3, FAINT); s.frame("mouseover-slider-", 3, DIM)
    s.hint("hint-scrollbar-size", 6, 6); s.hint("hint-tile-center", 2, 2)
    write(base / "scrollbar.svg", s.svg())

    for d in ("horizontal", "vertical"):
        s = Sheet(); s.frame("bar-inactive-", 2, "#3a3a3f"); s.frame("bar-active-", 2, TEXT); s.hint("hint-bar-size", 4, 4); s.hint("hint-tile-center", 4, 4)
        write(base / f"bar_meter_{d}.svg", s.svg())

    s = Sheet()
    for side in ("north", "south", "east", "west"):
        flat = side in ("north", "south")
        for part in ("topleft", "top", "topright", "left", "center", "right", "bottomleft", "bottom", "bottomright"):
            edge = {"north": "bottom", "south": "top", "east": "left", "west": "right"}[side]
            lit = part == edge
            w, h = (16, 2) if flat and part in ("top", "bottom") else (2, 16) if part in ("left", "right") else (16, 16) if part == "center" else (2, 2)
            if not flat and part in ("top", "bottom"): w, h = 16, 2
            s.put(f"{side}-active-tab-{part}", w, h, f'<rect width="{w}" height="{h}" fill="{RED}"/>' if lit else "")
        s.margins(f"{side}-active-tab-", 6, 8, 6, 8)
    write(base / "tabbar.svg", s.svg())

    write(base / "line.svg", f'<svg xmlns="http://www.w3.org/2000/svg" width="40" height="8"><rect id="horizontal-line" width="8" height="1" fill="{LINE}"/>'
                             f'<rect id="vertical-line" x="20" width="1" height="8" fill="{LINE}"/></svg>')


# --- window frames (Aurorae) -----------------------------------------------------------------------------------------

BUTTONS = {
    "close": ["#...#", ".#.#.", "..#..", ".#.#.", "#...#"],
    "minimize": [".....", ".....", ".....", ".....", "#####"],
    "maximize": ["#####", "#...#", "#...#", "#...#", "#####"],
    "restore": [".####", ".#..#", "###.#", "#.###", "###.."],
    "alldesktops": [".....", ".###.", ".###.", ".###.", "....."],
    "keepabove": ["..#..", ".###.", "#.#.#", "..#..", "..#.."],
    "keepbelow": ["..#..", "..#..", "#.#.#", ".###.", "..#.."],
    "shade": ["#####", ".....", "..#..", ".#.#.", "#...#"],
    "help": [".##..", "...#.", "..#..", ".....", "..#.."],
}


def button(rows, ink, disc=None, size=26, pitch=2.6, dot=2.0) -> str:
    n = len(rows)
    o = (size - (n - 1) * pitch) / 2
    body = f'<circle cx="{size / 2}" cy="{size / 2}" r="{size / 2 - 1}" fill="{disc}"/>' if disc else ""
    return body + "".join(f'<circle cx="{o + x * pitch:.2f}" cy="{o + y * pitch:.2f}" r="{dot / 2}" fill="{ink}"/>'
                          for y, row in enumerate(rows) for x, c in enumerate(row) if c == "#")


def window_frames() -> None:
    base = SHARE / "aurorae/themes/Stipple"
    s = Sheet()
    s.frame("decoration-", 13, PANEL, "#333338")
    s.frame("decoration-inactive-", 13, PANEL, "#212124")
    s.plain("decoration-maximized-", BLACK)
    s.plain("decoration-maximized-inactive-", BLACK)
    write(base / "decoration.svg", s.svg())
    for name, rows in BUTTONS.items():
        close = name == "close"
        s = Sheet()
        s.put("active-center", 26, 26, button(rows, RED if close else TEXT))
        s.put("inactive-center", 26, 26, button(rows, FAINT))
        s.put("hover-center", 26, 26, button(rows, "#ffffff", RED if close else "#34343a"))
        s.put("hover-inactive-center", 26, 26, button(rows, "#ffffff", RED if close else "#34343a"))
        s.put("pressed-center", 26, 26, button(rows, "#ffffff", "#a3131a" if close else "#46464c"))
        s.put("pressed-inactive-center", 26, 26, button(rows, "#ffffff", "#a3131a" if close else "#46464c"))
        s.put("deactivated-center", 26, 26, button(rows, "#333338"))
        s.put("deactivated-inactive-center", 26, 26, button(rows, "#28282c"))
        write(base / f"{name}.svg", s.svg(32))
    write(base / "Stipplerc", f"""[General]
ActiveTextColor={rgb(TEXT)},255
InactiveTextColor={rgb(FAINT)},255
TitleAlignment=Left
TitleVerticalAlignment=Center
Animation=90
UseTextShadow=false
Shadow=true

[Layout]
BorderLeft=1
BorderRight=1
BorderBottom=1
TitleEdgeTop=6
TitleEdgeBottom=6
TitleEdgeLeft=12
TitleEdgeRight=8
TitleEdgeTopMaximized=4
TitleEdgeBottomMaximized=4
TitleEdgeLeftMaximized=10
TitleEdgeRightMaximized=6
TitleBorderLeft=8
TitleBorderRight=8
TitleHeight=26
ButtonWidth=26
ButtonHeight=26
ButtonSpacing=4
ButtonMarginTop=0
ExplicitButtonSpacer=8
PaddingTop=0
PaddingBottom=0
PaddingLeft=0
PaddingRight=0
""")
    write(base / "metadata.json", json.dumps({"KPlugin": {"Id": "Stipple", "Name": "Stipple", "License": "GPL-3.0", "Version": "1.0",
                                                           "Authors": [{"Name": "Stipple OS"}]}}, indent=4))
    write(base / "metadata.desktop", "[Desktop Entry]\nName=Stipple\nComment=Black title bars with dot-matrix buttons\nX-KDE-PluginInfo-Name=Stipple\nX-KDE-PluginInfo-License=GPL-3.0")


# --- app icons ----------------------------------------------------------------------------------------------------------

ICONS = {
    "stipple-logo": "logo", "stipple-windows": "windows", "stipple-boot": "swap", "stipple-install": "package", "stipple-command": "terminal",
    "stipple-arcade": "gamepad", "stipple-fortnite": "shield-check", "stipple-shield": "shield", "stipple-welcome": "wand",
    "stipple-store": "store", "stipple-update": "update", "stipple-gamemode": "monitor", "start-here": "apps", "start-here-kde": "apps",
    "start-here-symbolic": "apps", "distributor-logo": "logo", "io.github.kolunmi.Bazaar": "store",
}


ACTIONS = {
    "system-shutdown": "power", "system-reboot": "restart", "system-restart": "restart", "system-suspend": "moon", "system-suspend-hibernate": "moon",
    "system-hibernate": "moon", "system-suspend-inhibited": "moon", "system-log-out": "logout", "system-lock-screen": "lock",
    "system-switch-user": "user", "system-users": "user", "user-identity": "user", "avatar-default": "user",
}


def icon(rows: list[str], size=64, area=52, ink="#ffffff") -> str:
    w, h = len(rows[0]), len(rows)
    pitch = min(area / max(w, h), 7.2)
    ox, oy = (size - (w - 1) * pitch) / 2, (size - (h - 1) * pitch) / 2
    out = []
    for y, row in enumerate(rows):
        for x, c in enumerate(row):
            if c == ".": continue
            style = f'fill="{RED}"' if c == "r" else f'fill="{ink}"' + (' fill-opacity=".45"' if c == "o" else "")
            out.append(f'<circle cx="{ox + x * pitch:.2f}" cy="{oy + y * pitch:.2f}" r="{pitch * 0.41:.2f}" {style}/>')
    return f'<svg xmlns="http://www.w3.org/2000/svg" width="{size}" height="{size}" viewBox="0 0 {size} {size}">' + "".join(out) + "</svg>"


def icons() -> None:
    base, shapes = SHARE / "icons/Stipple", dots.glyphs()
    for name, glyph in ICONS.items():
        write(base / f"apps/scalable/{name}.svg", icon(shapes[glyph]))
    for name, glyph in ACTIONS.items():
        write(base / f"actions/scalable/{name}.svg", icon(shapes[glyph], area=32 if glyph == "user" else 46))
    write(base / "index.theme", """[Icon Theme]
Name=Stipple
Comment=White monochrome icons with dot-matrix system apps
Inherits=YAMIS,breeze-dark,hicolor
Example=stipple-logo
Directories=apps/scalable,actions/scalable

[apps/scalable]
Size=64
MinSize=16
MaxSize=512
Type=Scalable
Context=Applications

[actions/scalable]
Size=64
MinSize=32
MaxSize=512
Type=Scalable
Context=Actions""")
    # also in hicolor, so the apps keep their icon under any other icon theme
    for name in ICONS:
        if name.startswith("stipple-"):
            write(SHARE / f"icons/hicolor/scalable/apps/{name}.svg", icon(shapes[ICONS[name]]))


# --- boot screen (Plymouth) ----------------------------------------------------------------------------------------------

def halftone() -> None:
    """A black sheet with round holes. Pictures in the Arcade are seen through it."""
    size, big = 7, 16
    tile = Image.new("L", (size * big, size * big), 255)
    ImageDraw.Draw(tile).ellipse([big * 0.7, big * 0.7, size * big - big * 0.7 - 1, size * big - big * 0.7 - 1], fill=0)
    alpha = tile.resize((size, size), Image.LANCZOS)
    out = Image.new("RGBA", (size, size), (0, 0, 0, 255)); out.putalpha(alpha)
    target = SHARE.parent / "lib/stipple/qml/parts/halftone.png"
    target.parent.mkdir(parents=True, exist_ok=True); out.save(target)


def picture(rows, pitch, fill=0.8, ink=(242, 241, 238), accent=(224, 27, 36), unlit=None, pad=0) -> Image.Image:
    k = 4
    w, h = len(rows[0]), len(rows)
    im = Image.new("RGBA", (int((w * pitch + 2 * pad) * k), int((h * pitch + 2 * pad) * k)), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    r = pitch * fill / 2
    for y, row in enumerate(rows):
        for x, c in enumerate(row):
            colour = ink + (255,) if c == "#" else accent + (255,) if c == "r" else ink + (115,) if c == "o" else unlit
            if not colour: continue
            cx, cy = pad + (x + 0.5) * pitch, pad + (y + 0.5) * pitch
            d.ellipse([(cx - r) * k, (cy - r) * k, (cx + r) * k, (cy + r) * k], fill=colour)
    return im.resize((im.width // k, im.height // k), Image.LANCZOS)


def spell(text: str) -> list[str]:
    shapes = dots.font()
    rows = [""] * 7
    for i, c in enumerate(text.upper()):
        shape = ["..."] * 7 if c == " " else shapes[c]
        rows = [r + ("." if i else "") + s for r, s in zip(rows, shape)]
    return rows


def boot_screen() -> None:
    base = SHARE / "plymouth/themes/stipple"
    base.mkdir(parents=True, exist_ok=True)
    picture(spell("STIPPLE"), 5, unlit=None).save(base / "watermark.png", optimize=True)
    n, frames, size, k = 12, 24, 96, 4
    for f in range(frames):
        im = Image.new("RGBA", (size * k, size * k), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        for i in range(n):
            age = (f / frames * n - i) % n
            a = i * 2 * math.pi / n
            cx, cy, r = size / 2 + math.sin(a) * 36, size / 2 - math.cos(a) * 36, 4.6
            colour = (224, 27, 36, 255) if age < 1 else (242, 241, 238, max(30, int(255 * (1 - age / 9))))
            d.ellipse([(cx - r) * k, (cy - r) * k, (cx + r) * k, (cy + r) * k], fill=colour)
        im = im.resize((size, size), Image.LANCZOS)
        im.save(base / f"throbber-{f + 1:04d}.png", optimize=True)
        im.save(base / f"animation-{f + 1:04d}.png", optimize=True)
    shapes = dots.glyphs()
    picture(["#"], 12, 0.7, accent=(224, 27, 36)).save(base / "bullet.png")
    picture(shapes["lock"], 3).save(base / "lock.png")
    picture(shapes["key"], 3).save(base / "keyboard.png")
    picture(shapes["arrow-out"], 3).save(base / "capslock.png")
    e = Image.new("RGBA", (320 * 4, 44 * 4), (0, 0, 0, 0))
    ImageDraw.Draw(e).rounded_rectangle([2, 2, 320 * 4 - 3, 44 * 4 - 3], 22 * 4, fill=(22, 22, 24, 255), outline=(40, 40, 44, 255), width=4)
    e.resize((320, 44), Image.LANCZOS).save(base / "entry.png")
    # the keyboard layout names, one after the other, as the spinner theme's file has them
    common = f"""ProgressBarBackgroundColor=0x2c2c30
ProgressBarForegroundColor=0xe01b24"""
    modes = "\n".join(f"""[{m}]
SuppressMessages=true
ProgressBarShowPercentComplete=true
UseProgressBar=true
Title={t}
SubTitle=Keep the computer switched on
""" for m, t in (("updates", "Installing updates"), ("system-upgrade", "Upgrading the system"), ("firmware-upgrade", "Upgrading firmware"), ("system-reset", "Resetting the system")))
    write(base / "stipple.plymouth", f"""[Plymouth Theme]
Name=Stipple
Description=Dot-matrix word mark with a ring of dots
ModuleName=two-step

[two-step]
Font=Inter 12
TitleFont=Inter Light 28
ImageDir=/usr/share/plymouth/themes/stipple
DialogHorizontalAlignment=.5
DialogVerticalAlignment=.6
TitleHorizontalAlignment=.5
TitleVerticalAlignment=.382
HorizontalAlignment=.5
VerticalAlignment=.66
WatermarkHorizontalAlignment=.5
WatermarkVerticalAlignment=.45
Transition=none
TransitionDuration=0.0
BackgroundStartColor=0x000000
BackgroundEndColor=0x000000
{common}
DialogClearsFirmwareBackground=true
MessageBelowAnimation=true

[boot-up]
UseEndAnimation=false
UseFirmwareBackground=false

[shutdown]
UseEndAnimation=false
UseFirmwareBackground=false

[reboot]
UseEndAnimation=false
UseFirmwareBackground=false

{modes}""")


def start_menu() -> None:
    """The menu that picks a system when the computer starts, for three sizes of screen.

    With Secure Boot on, GRUB accepts no fonts but the small one built into it. So every word is a picture here.
    """
    shapes = dots.glyphs()
    mono = str(FONTS / "SpaceMono-Regular.ttf")
    def name(glyph: str, text: str, k: float) -> Image.Image:
        """A line of the list: a picture and a word in dots."""
        im = Image.new("RGBA", (round(560 * k), round(84 * k)), (0, 0, 0, 0))
        sign, word = picture(shapes[glyph], 4.6 * k, 0.82), picture(spell(text), 6.6 * k, 0.8)
        im.alpha_composite(sign, (round((44 * k) - sign.width / 2), round((im.height - sign.height) / 2)))
        im.alpha_composite(word, (round(96 * k), round((im.height - word.height) / 2)))
        return im
    for label, k in (("1", 1), ("1.5", 1.5), ("2", 2)):
        base = SHARE / "stipple/grub" / label
        (base / "icons").mkdir(parents=True, exist_ok=True)
        for old in base.rglob("*.png"): old.unlink()
        for kind, glyph, text in (("stipple", "logo", "STIPPLE"), ("windows", "windows", "WINDOWS"), ("more", "list", "MORE")): name(glyph, text, k).save(base / f"icons/{kind}.png", optimize=True)
        # the pill behind the chosen line, cut into nine pieces, with a red dot at its left end
        r, tall, q = round(24 * k), round(60 * k), 4
        pill = Image.new("RGBA", ((2 * r + 8) * q, (2 * r + tall) * q), (0, 0, 0, 0))
        ImageDraw.Draw(pill).rounded_rectangle([0, 0, pill.width - 1, pill.height - 1], r * q, fill=(33, 33, 36, 255))
        pill = pill.resize((2 * r + 8, 2 * r + tall), Image.LANCZOS)
        xs, ys = (0, r, r + 8, 2 * r + 8), (0, r, r + tall, 2 * r + tall)
        for j, row in enumerate(("nw n ne", "w c e", "sw s se")):
            for i, part in enumerate(row.split()):
                piece = pill.crop((xs[i], ys[j], xs[i + 1], ys[j + 1])); piece.save(base / f"chosen_{part}.png", optimize=True)
                Image.new("RGBA", piece.size, (0, 0, 0, 0)).save(base / f"other_{part}.png", optimize=True)       # the same size, so that nothing jumps
        d = Image.new("RGBA", (r * q, tall * q), (33, 33, 36, 255)); m = 5 * k
        mid = r - m - 1
        ImageDraw.Draw(d).ellipse([(mid - m) * q, (tall / 2 - m) * q, (mid + m) * q, (tall / 2 + m) * q], fill=(224, 27, 36, 255))
        d.resize((r, tall), Image.LANCZOS).save(base / "chosen_w.png", optimize=True)
        # the time that is left: a ring of dots that go out one by one
        t = round(9 * k)
        picture(["#"], t, 0.72).save(base / "tick.png", optimize=True)
        Image.new("RGBA", (8, 8), (0, 0, 0, 0)).save(base / "nothing.png")
        # a planet of dots
        size, pitch = round(760 * k), 13 * k
        orb = Image.new("L", (size * 3, size * 3), 0); d = ImageDraw.Draw(orb); n = int(size / pitch)
        for y in range(n):
            for x in range(n):
                u, v = (x + 0.5) / n * 2 - 1, (y + 0.5) / n * 2 - 1
                z = 1 - u * u - v * v
                if z <= 0: continue
                light = max(0.0, (-0.62 * u + 0.55 * v + 0.42 * math.sqrt(z)))
                a = 0.10 + 0.9 * light ** 1.7
                if a < 0.03: continue
                cx, cy, w = (x + 0.5) * pitch * 3, (y + 0.5) * pitch * 3, pitch * 3 * (0.16 + 0.26 * light)
                d.ellipse([cx - w, cy - w, cx + w, cy + w], fill=int(255 * min(1, a)))
        orb = orb.resize((size, size), Image.LANCZOS)
        Image.merge("RGB", [orb.point(lambda v, c=c: v * c // 255) for c in (242, 241, 238)]).save(base / "planet.png", optimize=True)
        # which keys to press
        font, text = ImageFont.truetype(mono, round(15 * k)), "ARROW KEYS  CHOOSE     ENTER  START"
        width = round(font.getlength(text)) + 4
        im = Image.new("RGBA", (width, round(24 * k)), (0, 0, 0, 0)); ImageDraw.Draw(im).text((0, round(2 * k)), text, font=font, fill=(150, 149, 154, 255)); im.save(base / "keys.png", optimize=True)
        head = picture(spell("START"), 3.4 * k, 0.8, ink=(150, 149, 154)); head.save(base / "head.png", optimize=True)
        px = lambda v: str(round(v * k))
        # GRUB paints this list from the bottom up: what comes first here is on top
        write(base / "theme.txt", f"""# Stipple's start menu
title-text: ""
desktop-color: "#000000"
terminal-font: "Unifont Regular 16"
terminal-left: "8%"
terminal-top: "8%"
terminal-width: "84%"
terminal-height: "84%"
+ image {{ left = 8%+{px(34)} top = 50%-{px(250)} width = {head.width} height = {head.height} file = "head.png" }}
+ boot_menu {{
  left = 8%
  top = 50%-{px(200)}
  width = {px(640)}
  height = {px(440)}
  item_font = "Unifont Regular 16"
  item_color = "#000000"
  selected_item_color = "#212124"
  icon_width = {px(560)}
  icon_height = {px(84)}
  item_icon_space = 0
  item_height = {px(60)}
  item_padding = {px(24)}
  item_spacing = {px(58)}
  item_pixmap_style = "other_*.png"
  selected_item_pixmap_style = "chosen_*.png"
  scrollbar = false
}}
+ circular_progress {{
  id = "__timeout__"
  left = 8%+{px(30)}
  top = 50%+{px(244)}
  width = {px(64)}
  height = {px(64)}
  center_bitmap = "nothing.png"
  tick_bitmap = "tick.png"
  num_ticks = 16
  ticks_disappear = true
  start_angle = -64
}}
+ image {{ left = 8%+{px(122)} top = 50%+{px(264)} width = {im.width} height = {im.height} file = "keys.png" }}
+ image {{ left = 55% top = 50%-{px(380)} width = {px(760)} height = {px(760)} file = "planet.png" }}
""")


def terminal() -> None:
    body = "\n".join(f"[{k}]\nColor={rgb(v)}\n" for k, v in KONSOLE.items())
    write(SHARE / "konsole/Stipple.colorscheme", body + "\n[General]\nDescription=Stipple\nOpacity=1\nBlur=false")
    write(SHARE / "konsole/Stipple.profile", """[Appearance]
ColorScheme=Stipple
Font=JetBrains Mono,11,-1,5,400,0,0,0,0,0,0,0,0,0,0,1
LineSpacing=2

[Cursor Options]
CursorShape=0
UseCustomCursorColor=true
CustomCursorColor=224,27,36
CustomCursorTextColor=255,255,255

[General]
Name=Stipple
Parent=FALLBACK/
TerminalMargin=14

[Scrolling]
HistoryMode=2
ScrollBarPosition=2""")


if __name__ == "__main__":
    write(SHARE / "color-schemes/StippleDark.colors", scheme())
    plasma_style()
    controls()
    window_frames()
    icons()
    halftone()
    boot_screen()
    start_menu()
    terminal()
    write(ROOT / "system_files/etc/xdg/kdeglobals", kdeglobals())
    print("theme written")
