"""Game controllers, read with SDL so that every brand has the same buttons."""
from __future__ import annotations

import ctypes
import os

from PyQt6.QtCore import QObject, QTimer, pyqtSignal

BUTTONS = {0: "a", 1: "b", 2: "x", 3: "y", 4: "back", 5: "guide", 6: "start", 9: "l", 10: "r", 11: "up", 12: "down", 13: "left", 14: "right"}
AXIS, DOWN, UP, ADDED, REMOVED = 0x650, 0x651, 0x652, 0x653, 0x654
FIRST, NEXT = 380, 110              # held directions repeat after this long, and then this often (ms)
BRANDS = {1: "xbox", 2: "xbox", 3: "xbox", 4: "sony", 5: "sony", 6: "sony", 7: "nintendo", 8: "nintendo", 9: "nintendo", 10: "nintendo"}


class Pad(QObject):
    pressed = pyqtSignal(str)       # a b x y l r start back up down left right
    changed = pyqtSignal(str)       # xbox, sony, nintendo, or "" when none is connected

    def __init__(self, parent=None):
        super().__init__(parent)
        self.pads: dict[int, int] = {}
        self.held = ""
        self.stick = {0: 0, 1: 0}
        try: self.sdl = ctypes.CDLL("libSDL3.so.0")
        except OSError: self.sdl = None; return
        s = self.sdl
        s.SDL_SetHint.argtypes = [ctypes.c_char_p, ctypes.c_char_p]
        s.SDL_Init.argtypes = [ctypes.c_uint32]; s.SDL_Init.restype = ctypes.c_bool
        s.SDL_PollEvent.argtypes = [ctypes.c_void_p]; s.SDL_PollEvent.restype = ctypes.c_bool
        s.SDL_OpenGamepad.argtypes = [ctypes.c_uint32]; s.SDL_OpenGamepad.restype = ctypes.c_void_p
        s.SDL_CloseGamepad.argtypes = [ctypes.c_void_p]
        s.SDL_GetGamepadType.argtypes = [ctypes.c_void_p]; s.SDL_GetGamepadType.restype = ctypes.c_int
        for hint, value in ((b"SDL_JOYSTICK_ALLOW_BACKGROUND_EVENTS", b"1"), (b"SDL_NO_SIGNAL_HANDLERS", b"1"), (b"SDL_GAMECONTROLLER_ALLOW_STEAM_VIRTUAL_GAMEPAD", b"1")): s.SDL_SetHint(hint, value)
        if not s.SDL_Init(0x2000): self.sdl = None; return                                              # gamepads only: no window, no sound
        self.event = ctypes.create_string_buffer(256)
        self.timer = QTimer(self); self.timer.timeout.connect(self._poll); self.timer.start(12)
        self.again = QTimer(self); self.again.timeout.connect(self._repeat)

    @property
    def brand(self) -> str:
        for pad in self.pads.values(): return BRANDS.get(self.sdl.SDL_GetGamepadType(pad), "xbox")
        return ""

    def _poll(self) -> None:
        raw = self.event
        while self.sdl.SDL_PollEvent(raw):
            kind = int.from_bytes(raw[0:4], "little")
            if kind not in (AXIS, DOWN, UP, ADDED, REMOVED): continue
            which = int.from_bytes(raw[16:20], "little")
            if kind == ADDED:
                if which not in self.pads and (pad := self.sdl.SDL_OpenGamepad(which)): self.pads[which] = pad; self.changed.emit(self.brand)
            elif kind == REMOVED:
                if pad := self.pads.pop(which, None): self.sdl.SDL_CloseGamepad(pad); self._hold(""); self.changed.emit(self.brand)
            elif kind == AXIS:
                axis, value = raw[20][0], int.from_bytes(raw[24:26], "little", signed=True)
                if axis not in self.stick: continue
                limit = 14000 if self.stick[axis] else 20000                                             # a little slack, so the edge does not flicker
                self.stick[axis] = 0 if abs(value) < limit else 1 if value > 0 else -1
                x, y = self.stick[0], self.stick[1]
                self._hold("left" if x < 0 else "right" if x > 0 else "up" if y < 0 else "down" if y > 0 else "")
            else:
                name = BUTTONS.get(raw[20][0], "")
                if name in ("up", "down", "left", "right"): self._hold(name if kind == DOWN else "")
                elif name and kind == DOWN: self.pressed.emit(name)

    def _hold(self, way: str) -> None:
        if way == self.held: return
        self.held = way; self.again.stop()
        if way: self.pressed.emit(way); self.again.start(FIRST)

    def _repeat(self) -> None:
        self.again.setInterval(NEXT)
        if self.held: self.pressed.emit(self.held)


def available() -> bool: return os.path.isdir("/dev/input")
