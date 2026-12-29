import hashlib
import os
import pathlib
import subprocess

import pytest

from stipple import login

start = subprocess.Popen                                                                                    # the real one: runs() puts another in its place

@pytest.fixture(autouse=True)
def share(monkeypatch): monkeypatch.setattr(login, "SHARE", pathlib.Path(__file__).parents[2] / "system_files/usr/share/stipple")


def runs(monkeypatch):
    seen = []; monkeypatch.setattr(login, "_run", lambda *a, **k: seen.append(a) or 0); monkeypatch.setattr(login.subprocess, "Popen", lambda a, **k: seen.append(tuple(a))); return seen


def test_new_person(home, monkeypatch):
    seen = runs(monkeypatch); login.main(["now"]); assert seen == [("stipple", "welcome")]
    login.main(["now"]); assert seen == [("stipple", "welcome")] * 2                                         # until they have been through it
    (login.marks() / "welcome").touch(); seen.clear(); login.main(["now"]); assert [s[:3] for s in seen] == [("stipple", "steam", "tell"), ("stipple", "shield", "--login")]


def before_the_desktop(home):
    """What Plasma does with the file before the desktop starts."""
    file = home / "stipple.sh"; news = home / "news"; news.mkdir(exist_ok=True)
    file.write_text((pathlib.Path(__file__).parents[2] / "system_files/etc/xdg/plasma-workspace/env/stipple.sh").read_text().replace("/usr/share/ublue-os/announcements", str(news)))
    done = start(["sh", "-euc", f". {file}; echo still here"], env={"HOME": str(home), "PATH": os.environ["PATH"]}, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True); assert (done.communicate()[0], done.returncode) == ("still here\n", 0)
    return (login.marks() / "old-desktop").exists()


def desktop(home, text):
    file = home / ".config/plasma-org.kde.plasma.desktop-appletsrc"; file.parent.mkdir(parents=True, exist_ok=True); file.write_text(text)


def test_came_from_bazzite(home, monkeypatch):
    seen = runs(monkeypatch); desktop(home, "[Containments][1]\nplugin=org.kde.panel\n"); (home / ".config/kdeglobals").write_text("x"); assert before_the_desktop(home)
    login.main(["now"]); assert seen[0] == ("plasma-apply-lookandfeel", "--apply", "os.stipple.desktop", "--resetLayout") and (home / ".local/state/stipple/before-stipple/kdeglobals").read_text() == "x"
    seen.clear(); assert not before_the_desktop(home); login.main(["now"]); assert not any("plasma-apply" in s[0] for s in seen)       # their later changes are theirs


def test_slow_first_start(home, monkeypatch):
    """The new desktop is still being written when we come along. It looks like somebody else's then."""
    seen = runs(monkeypatch); assert not before_the_desktop(home); desktop(home, "[Containments][1]\nplugin=org.kde.plasma.folder\n"); login.main(["now"]); assert seen == [("stipple", "welcome")]
    assert not before_the_desktop(home)


def test_old_news(home, monkeypatch):
    """Bazzite's news from before the first day stay quiet, later ones show up. The name is what Bazzite's own script looks for."""
    runs(monkeypatch); (home / "news").mkdir(); (home / "news/a.msg.json").write_text('{ "title": "Old",\n "body": "x y" }\n'); before_the_desktop(home); login.main(["now"])
    seen = home / ".local/share/bazzite/announcements_seen"; old = [f.name for f in seen.iterdir()]; assert old == [hashlib.sha256(b'{"title":"Old","body":"xy"}').hexdigest()]
    (home / "news/b.msg.json").write_text("{}"); before_the_desktop(home); assert [f.name for f in seen.iterdir()] == old


def test_our_desktop_is_left_alone(home, monkeypatch):
    seen = runs(monkeypatch); desktop(home, "[Containments][1]\nplugin=os.stipple.dock\n"); assert not before_the_desktop(home); login.main(["now"]); assert seen == [("stipple", "welcome")]


def test_gtk(home):
    css = home / ".config/gtk-4.0/gtk.css"; login.gtk(); assert css.read_text() == "@import 'colors.css';\n" + login.GTK + "\n"; login.gtk(); assert css.read_text().count("stipple") == 1
    css.write_text("@import 'colors.css';\n@import 'kde_window_geometry.css';\nwindow { color: red; }\n"); login.gtk(); assert css.read_text() == "@import 'colors.css';\n" + login.GTK + "\nwindow { color: red; }\n"


def test_steam(home, monkeypatch, tmp_path):
    entry = home / ".config/autostart/steam.desktop"; source = tmp_path / "s.desktop"; source.write_text("Exec=steam -silent"); monkeypatch.setattr(login, "STEAM", source)
    login.steam(); assert not entry.exists()
    users = login.steamfiles.folder() / "config/loginusers.vdf"; users.parent.mkdir(parents=True); users.write_text("x"); login.steam(); assert entry.read_text() == "Exec=steam -silent"
    entry.unlink(); login.steam(); assert not entry.exists()                                                    # turned off: stays off
