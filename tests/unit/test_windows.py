import json
import os
import shutil
import struct
import threading

import pytest
from stipple import entries, guard, slug, windows, winfile


# --- what is this file? ---------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("file, kind, name, publisher, installer, maker, bits", [
    ("PaperBoat-2.4.1-x64.exe", "exe", "Paper Boat", "Paper Boat Ltd", False, "", 64),
    ("PaperBoat-Setup-2.4.1.exe", "exe", "Paper Boat", "Paper Boat Ltd", True, "NSIS", 32),
    ("noinfo.exe", "exe", "noinfo", "", False, "", 32),
    ("Boat Tools.msi", "msi", "Boat Tools", "Paper Boat Ltd", True, "Windows Installer", 0),
    ("hello.bat", "bat", "hello", "", False, "", 0),
    ("dos.exe", "dos", "dos", "", False, "", 16),
    ("broken.exe", "broken", "broken", "", False, "", 0),
    ("half.exe", "broken", "half", "", False, "", 0),
])
def test_inspect(samples, file, kind, name, publisher, installer, maker, bits):
    if file.endswith(".msi") and not shutil.which("msiinfo"): pytest.skip("needs msitools")
    got = winfile.inspect(samples / file)
    assert (got.kind, got.name, got.publisher, got.installer, got.maker, got.bits) == (kind, name, publisher, installer, maker, bits)


def test_games_are_noticed(samples, tmp_path):
    assert winfile.inspect(samples / "PaperBoat-2.4.1-x64.exe").game is False
    for f in ("PaperBoat-2.4.1-x64.exe",): shutil.copy(samples / f, tmp_path / "Racer.exe")
    (tmp_path / "Racer_Data").mkdir()
    assert winfile.inspect(tmp_path / "Racer.exe").game is True


def test_wrong_ending_does_not_matter(samples, tmp_path):
    shutil.copy(samples / "noinfo.exe", tmp_path / "photo.jpg")
    assert winfile.inspect(tmp_path / "photo.jpg").kind == "exe"


@pytest.mark.parametrize("stem, title", [
    ("My_App-Setup-1.2.3-x64", "My App"), ("VLC-3.0.21-win64", "VLC"), ("SteamSetup", "Steam"), ("npp.8.7.Installer.x64", "npp"), ("setup", "setup"),
    ("Install", "Install"), ("OBS-Studio-31.0-Windows-Installer (1)", "OBS Studio"), ("7z2408-x64", "7z2408"), ("Reinstaller", "Reinstaller")])
def test_title(stem, title):
    assert winfile.title(stem) == title


def test_text_from_files_is_cleaned():
    from stipple import one_line
    assert one_line("a\nb\t c\x1b[31m\u202e") == "a b c [31m"
    assert len(one_line("x" * 500)) == 120


def test_shortcut(samples):
    cut = winfile.shortcut(samples / "links/Paper Boat (safe mode).lnk")
    assert cut.target == r"C:\Program Files\Paper Boat\PaperBoat.exe"
    assert cut.arguments == '--safe "two words"'
    assert cut.folder == r"C:\Program Files\Paper Boat"


def test_shortcut_with_only_shell_items(samples):
    """Some installers write links without a plain path."""
    raw = bytearray((samples / "links/Paper Boat.lnk").read_bytes())
    flags = struct.unpack_from("<I", raw, 20)[0]
    items = struct.unpack_from("<H", raw, 76)[0]
    at = 78 + items
    if flags & 2:
        size = struct.unpack_from("<I", raw, at)[0]
        del raw[at:at + size]
    struct.pack_into("<I", raw, 20, flags & ~2)
    (samples.parent / "x").exists()
    path = os.path.join(os.environ["HOME"], "x.lnk")
    open(path, "wb").write(raw)
    assert winfile.shortcut(path).target == r"C:\Program Files\Paper Boat\PaperBoat.exe"


def test_shortcut_garbage(tmp_path):
    for i, raw in enumerate((b"", b"L\0\0\0", b"L\0\0\0" + b"\xff" * 90, b"nope")):
        (tmp_path / f"{i}.lnk").write_bytes(raw)
        assert winfile.shortcut(tmp_path / f"{i}.lnk") is None


def test_icon(samples, tmp_path):
    from PIL import Image
    assert winfile.icon(samples / "PaperBoat-2.4.1-x64.exe", tmp_path / "a/i.png")
    assert Image.open(tmp_path / "a/i.png").size == (64, 64)
    assert not winfile.icon(samples / "noinfo.exe", tmp_path / "no.png")


# --- who made it? -----------------------------------------------------------------------------------------------------------

needs_signer = pytest.mark.skipif(not shutil.which("osslsigncode"), reason="needs osslsigncode")


@needs_signer
@pytest.mark.parametrize("file, state, signer", [
    ("signed-good.exe", "verified", "Paper Boat, Inc."), ("signed.msi", "verified", "Paper Boat, Inc."), ("signed-stranger.exe", "unknown", "Paper Boat, Inc."),
    ("signed-changed.exe", "broken", ""), ("noinfo.exe", "none", ""), ("Boat Tools.msi", "none", ""), ("broken.exe", "none", "")])
def test_signature(samples, tmp_path, monkeypatch, file, state, signer):
    (tmp_path / "certs").mkdir()
    for name in ("codesign.pem", "timestamp.pem"): shutil.copy(samples / "root.pem", tmp_path / "certs" / name)
    monkeypatch.setattr(guard, "SHARE", tmp_path)
    got = guard.signature(samples / file)
    assert (got.state, got.signer) == (state, signer)


@needs_signer
def test_our_test_root_is_not_trusted_for_real(samples):
    assert guard.signature(samples / "signed-good.exe").state == "unknown"


# --- viruses ----------------------------------------------------------------------------------------------------------------

@pytest.fixture
def viruses(tmp_path, monkeypatch):
    if not shutil.which("clamscan"): pytest.skip("needs clamav")
    db = tmp_path / "db"; db.mkdir()
    (db / "test.ndb").write_text("Test.Marker:0:*:" + b"THIS-IS-A-HARMLESS-TEST-MARKER".hex() + "\n")
    monkeypatch.setattr(guard, "VIRUS_DB", db)
    real = shutil.which("clamscan")
    tools = tmp_path / "bin"; tools.mkdir()
    (tools / "clamscan").write_text(f"#!/bin/sh\necho run >> {tmp_path}/runs\nexec {real} -d {db} \"$@\"\n"); (tools / "clamscan").chmod(0o755)
    monkeypatch.setenv("PATH", f"{tools}:{os.environ['PATH']}")
    return tmp_path / "runs"


def test_scan(samples, tmp_path, viruses):
    bad = tmp_path / "bad.exe"; bad.write_bytes(b"MZ" + b"x" * 500 + b"THIS-IS-A-HARMLESS-TEST-MARKER")
    assert guard.scan(bad) == guard.Scan("infected", "Test.Marker.UNOFFICIAL")
    assert guard.scan(samples / "noinfo.exe").state == "clean"
    runs = viruses.read_text().count("run")
    assert guard.scan(samples / "noinfo.exe").state == "clean" and viruses.read_text().count("run") == runs      # remembered
    os.utime(guard.VIRUS_DB / "test.ndb", (1, 1))                                                              # a newer list: look again
    assert guard.scan(samples / "noinfo.exe").state == "clean" and viruses.read_text().count("run") == runs + 1


def test_scan_without_a_virus_list(samples, tmp_path, monkeypatch):
    monkeypatch.setattr(guard, "VIRUS_DB", tmp_path / "nothing")
    assert guard.scan(samples / "noinfo.exe").state == "unknown"


def test_scan_can_be_stopped(samples, viruses, tmp_path):
    stop = threading.Event(); stop.set()
    assert guard.scan(samples / "PaperBoat-Setup-2.4.1.exe", stop).state in ("unknown", "clean")


# --- the library --------------------------------------------------------------------------------------------------------------

def installed(samples, app):
    """A C: drive the way the test installer leaves it."""
    c = app.prefix / "drive_c"
    place = c / "Program Files/Paper Boat"; place.mkdir(parents=True)
    shutil.copy(samples / "PaperBoat-2.4.1-x64.exe", place / "PaperBoat.exe")
    shutil.copy(samples / "noinfo.exe", place / "uninstall.exe")
    menu = c / "users/steamuser/AppData/Roaming/Microsoft/Windows/Start Menu/Programs/Paper Boat"; menu.mkdir(parents=True)
    for link in (samples / "links").iterdir(): shutil.copy(link, menu / link.name)
    desk = c / "users/steamuser/Desktop"; desk.mkdir(parents=True)
    shutil.copy(samples / "links/Paper Boat.lnk", desk / "Paper Boat.lnk")


def test_installed_programs_are_found(samples):
    app = windows.create(winfile.inspect(samples / "PaperBoat-Setup-2.4.1.exe"), protected=True)
    installed(samples, app)
    got = windows.settle(app)
    assert [(p.ident, p.name, p.exe, p.arguments) for p in got] == [
        ("paper-boat", "Paper Boat", "drive_c/Program Files/Paper Boat/PaperBoat.exe", ""),
        ("paper-boat-safe-mode", "Paper Boat (safe mode)", "drive_c/Program Files/Paper Boat/PaperBoat.exe", '--safe "two words"')]
    first = (entries.folder() / "stipple-windows-paper-boat.desktop").read_text()
    assert "Name=Paper Boat\n" in first and "Exec=stipple windows run paper-boat\n" in first and "StartupWMClass=steam_app_paper_boat\n" in first
    assert "Exec=stipple windows run paper-boat paper-boat-safe-mode\n" in (entries.folder() / "stipple-windows-paper-boat-paper-boat-safe-mode.desktop").read_text()
    assert app.picture.is_file()
    again = windows.load("paper-boat")
    assert again == app and windows.apps() == [again]
    assert windows.similar(winfile.inspect(samples / "PaperBoat-Setup-2.4.1.exe")) == again
    windows.forget(again)
    assert not app.room.exists() and not list(entries.folder().glob("stipple-windows*")) and windows.apps() == []


def test_programs_without_shortcuts(samples):
    app = windows.create(winfile.inspect(samples / "PaperBoat-Setup-2.4.1.exe"), protected=True)
    place = app.prefix / "drive_c/users/steamuser/AppData/Local/Programs/boat/bin"; place.mkdir(parents=True)
    shutil.copy(samples / "PaperBoat-2.4.1-x64.exe", place / "boat.exe")
    shutil.copy(samples / "noinfo.exe", place / "Update.exe")
    assert [p.exe.split("/")[-1] for p in windows.settle(app)] == ["boat.exe"]


def test_nothing_installed(samples):
    app = windows.create(winfile.inspect(samples / "PaperBoat-Setup-2.4.1.exe"), protected=True)
    (app.prefix / "drive_c").mkdir(parents=True)
    assert windows.settle(app) == [] and not app.installed and not entries.folder().exists()


def test_two_apps_of_the_same_name(samples):
    info = winfile.inspect(samples / "PaperBoat-Setup-2.4.1.exe")
    assert [windows.create(info, protected=True).slug for _ in range(3)] == ["paper-boat", "paper-boat-2", "paper-boat-3"]


def test_owner(samples, home):
    app = windows.create(winfile.inspect(samples / "PaperBoat-Setup-2.4.1.exe"), protected=True)
    installed(samples, app)
    assert windows.owner(app.prefix / "drive_c/Program Files/Paper Boat/PaperBoat.exe") == app
    assert windows.owner(home / "x.exe") is None


def test_portable(samples, home):
    down = home / "Downloads"; down.mkdir()
    shutil.copy(samples / "PaperBoat-2.4.1-x64.exe", down / "boat.exe")
    info = winfile.inspect(down / "boat.exe")
    app = windows.create(info, protected=True)
    windows.keep(app, down / "boat.exe", info)
    (down / "boat.exe").unlink()                                   # tidying up Downloads must not break the app
    assert app.path(app.programs[0]).is_file() and app.outside == []
    game = home / "Games/Racer"; game.mkdir(parents=True)
    shutil.copy(samples / "PaperBoat-2.4.1-x64.exe", game / "Racer.exe")
    info = winfile.inspect(game / "Racer.exe")
    app = windows.create(info, protected=True)
    windows.keep(app, game / "Racer.exe", info)
    assert app.outside == [str(game)] and app.path(app.programs[0]) == game / "Racer.exe"


def test_a_broken_library_entry_does_no_harm(samples):
    windows.create(winfile.inspect(samples / "noinfo.exe"), protected=True)
    (windows.library() / "bad").mkdir(); (windows.library() / "bad/app.json").write_text("{")
    assert [a.slug for a in windows.apps()] == ["noinfo"]


@pytest.mark.parametrize("path, found", [("C:\\program files\\PAPER boat\\paperboat.EXE", True), ("C:\\nope\\x.exe", False), ("C:\\..\\..\\etc\\passwd", False), ("D:\\x.exe", False)])
def test_windows_paths(samples, path, found):
    app = windows.create(winfile.inspect(samples / "PaperBoat-Setup-2.4.1.exe"), protected=True)
    installed(samples, app)
    assert (windows.find_file(app, path) is not None) is found


def test_command(samples, monkeypatch, tmp_path):
    tool = tmp_path / "GE-Proton10-30"; monkeypatch.setattr(windows, "proton", lambda: tool)
    app = windows.App("paper-boat", "Paper Boat", meter=True)
    run, env = windows.command(app, samples / "Boat Tools.msi", "msi", [], tmp_path / "boxed")
    assert run[:3] == ["umu-run", "msiexec", "/i"] and run[3].startswith("Z:\\") and run[3].endswith("\\Boat Tools.msi") and "/" not in run[3]
    assert env["PROTONPATH"] == str(tool) and env["WINEPREFIX"] == str(app.prefix) and env["UMU_FOLDERS_PATH"] == str(tmp_path / "boxed") and env["MANGOHUD"] == "1"
    assert windows.command(app, tmp_path / "a b.exe", "exe", ["-x", "1 2"], None)[0] == ["umu-run", str(tmp_path / "a b.exe"), "-x", "1 2"]
    assert "UMU_FOLDERS_PATH" not in windows.command(app, tmp_path / "a.exe", "exe", [], None)[1]


def test_newest_proton_wins(home):
    base = home / ".local/share/Steam/compatibilitytools.d"
    for name in ("GE-Proton9-27", "GE-Proton10-4", "GE-Proton10-30", "UMU-Proton-11.0-1", "Something"):
        (base / name).mkdir(parents=True); (base / name / "proton").touch()
    (base / "GE-Proton11-1").mkdir()                               # half unpacked
    assert windows.proton().name == "GE-Proton10-30"


# --- Start menu entries -------------------------------------------------------------------------------------------------------

def test_entry_quoting():
    from gi.repository import GLib
    odd = ["a b", 'quote"s', "back\\slash", "$HOME", "`id`", "100%", "", "plain", "new\nline"]
    path = entries.write("x", name="Nice\nName\\n", argv=["prog", *odd])
    key = GLib.KeyFile(); key.load_from_file(str(path), GLib.KeyFileFlags.NONE)
    line = key.get_string("Desktop Entry", "Exec")
    ok, argv = GLib.shell_parse_argv(line.replace("%%", "%"))
    assert ok and argv[1:-1] == odd[:-1] and argv[-1] == "new line"
    assert key.get_string("Desktop Entry", "Name") == "Nice Name\\n"


@pytest.mark.parametrize("text, want", [("Notepad++", "notepad-plus-plus"), ("Café déjà", "cafe-deja"), ("../../etc", "etc"), ("日本", "app"), ("C#", "c-sharp"), ("x" * 90, "x" * 48)])
def test_slug(text, want):
    assert slug(text) == want


def test_json_is_readable(samples):
    app = windows.create(winfile.inspect(samples / "noinfo.exe"), protected=True)
    assert json.loads((app.room / "app.json").read_text())["protected"] is True
