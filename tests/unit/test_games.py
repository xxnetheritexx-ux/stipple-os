"""Does the Arcade find every game once, and nothing else?"""
import pathlib
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "bench"))
from stipple import arcade_app, games


@pytest.fixture
def library(tmp_path, monkeypatch):
    import fakegames
    monkeypatch.setenv("HOME", str(tmp_path)); monkeypatch.delenv("XDG_DATA_HOME", raising=False); monkeypatch.setenv("XDG_DATA_DIRS", str(tmp_path / "none"))
    monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path / "cache"))
    fakegames.library(tmp_path, pictures=False)
    return tmp_path


def test_all(library):
    found = {g.name: g for g in games.everything()}
    assert "Hollow Orbit" in found and "Night Signal" in found                       # the second one is on another drive
    assert found["Hollow Orbit"].run == ["steam", "steam://rungameid/1000"] and found["Hollow Orbit"].minutes == 18 * 97 and found["Hollow Orbit"].played > 0
    assert found["My Emulator"].run[1] == f"steam://rungameid/{3000000001 << 32 | 0x02000000}"
    assert found["Kestrel"].source == "Epic" and found["Kestrel"].run == ["xdg-open", "heroic://launch/legendary/Kestrel"]
    assert found["Old Classic"].source == "Lutris" and found["Old Classic"].minutes == 150
    assert found["Marbles"].source == "Linux" and found["Marbles"].run == ["gtk-launch", "org.example.Marbles"]
    for name in ("Steamworks Common Redistributables", "Half Downloaded", "Not Installed", "Some DLC", "Gone", "In Steam Too", "Game Tool"): assert name not in found
    names = [g.name for g in games.everything()]
    assert len(names) == len(set(names)) and names[0] == "Hollow Orbit"              # played last, so it comes first


def test_started_moves_up(library):
    game = next(g for g in games.everything() if g.name == "Marbles")
    games.started(game)
    assert games.everything()[0].name == "Marbles"


def test_nothing(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path)); monkeypatch.delenv("XDG_DATA_HOME", raising=False); monkeypatch.setenv("XDG_DATA_DIRS", str(tmp_path)); monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path))
    assert games.everything() == []


def test_broken_files(library):
    steam = library / ".local/share/Steam"
    (steam / "userdata/42/config/shortcuts.vdf").write_bytes(b"\0shortcuts\0\x000\0\x99what")
    (steam / "steamapps/libraryfolders.vdf").write_text('"libraryfolders" { "0" { "path"')
    (library / ".local/share/lutris/pga.db").write_bytes(b"not a database, not a database, not a database")
    (library / ".var/app/com.heroicgameslauncher.hgl/config/heroic/store_cache/legendary_library.json").write_text("{")
    assert any(g.name == "Hollow Orbit" for g in games.everything())


def test_words():
    import time
    assert arcade_app.ago(0) == "Never played" and arcade_app.ago(time.time() - 5 * 86400) == "Played 5 days ago" and arcade_app.ago(time.time() - 100 * 86400) == "Played 3 months ago"
    assert [arcade_app.hours(m) for m in (0, 45, 150, 1200)] == ["", "45 min", "2.5 h", "20 h"]


def test_controller():
    """A made-up controller, plugged in, used and pulled out again, all inside SDL."""
    import ctypes, os
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PyQt6.QtCore import QCoreApplication
    from PyQt6.QtTest import QTest
    from stipple.pad import Pad
    app = QCoreApplication.instance() or QCoreApplication([])
    pad = Pad()
    if not pad.sdl: pytest.skip("no SDL")
    s, heard, brands = pad.sdl, [], []
    pad.pressed.connect(heard.append); pad.changed.connect(brands.append)
    class Desc(ctypes.Structure):
        _fields_ = [("version", ctypes.c_uint32), ("type", ctypes.c_uint16), ("padding", ctypes.c_uint16), ("vendor", ctypes.c_uint16), ("product", ctypes.c_uint16), ("naxes", ctypes.c_uint16), ("nbuttons", ctypes.c_uint16), ("nballs", ctypes.c_uint16), ("nhats", ctypes.c_uint16),
                    ("ntouchpads", ctypes.c_uint16), ("nsensors", ctypes.c_uint16), ("padding2", ctypes.c_uint16 * 2), ("button_mask", ctypes.c_uint32), ("axis_mask", ctypes.c_uint32), ("name", ctypes.c_char_p), ("touchpads", ctypes.c_void_p), ("sensors", ctypes.c_void_p), ("userdata", ctypes.c_void_p), ("calls", ctypes.c_void_p * 8)]
    d = Desc(type=1, vendor=0x045E, product=0x028E, naxes=6, nbuttons=15, name=b"Test pad"); d.version = ctypes.sizeof(Desc)
    s.SDL_AttachVirtualJoystick.argtypes = [ctypes.c_void_p]; s.SDL_AttachVirtualJoystick.restype = ctypes.c_uint32
    s.SDL_GetError.restype = ctypes.c_char_p
    ident = s.SDL_AttachVirtualJoystick(ctypes.byref(d)); assert ident, s.SDL_GetError()
    s.SDL_GetJoystickFromID.argtypes = [ctypes.c_uint32]; s.SDL_GetJoystickFromID.restype = ctypes.c_void_p
    s.SDL_SetJoystickVirtualButton.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_bool]; s.SDL_SetJoystickVirtualAxis.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_int16]
    QTest.qWait(80); assert brands and brands[-1] == "xbox"
    stick = s.SDL_GetJoystickFromID(ident)
    for button in (0, 6, 12):
        s.SDL_SetJoystickVirtualButton(stick, button, True); QTest.qWait(40); s.SDL_SetJoystickVirtualButton(stick, button, False); QTest.qWait(40)
    assert heard == ["a", "start", "down"]
    heard.clear(); s.SDL_SetJoystickVirtualAxis(stick, 0, 32000); QTest.qWait(720); s.SDL_SetJoystickVirtualAxis(stick, 0, 0); QTest.qWait(60)
    assert 3 <= len(heard) <= 6 and set(heard) == {"right"}                          # held to the side, it repeats, and then stops
    count = len(heard); QTest.qWait(200); assert len(heard) == count
    s.SDL_DetachVirtualJoystick.argtypes = [ctypes.c_uint32]; s.SDL_DetachVirtualJoystick(ident); QTest.qWait(80); assert brands[-1] == ""
