#!/usr/bin/python3
"""Test bench only: draw app windows without a desktop.   gallery.py NAME   saves /shots/g-NAME.png"""
import os
import pathlib
import shutil
import sys

os.environ |= {"QT_QPA_PLATFORM": "offscreen", "QT_QUICK_BACKEND": "software", "STIPPLE_PICTURE": f"/shots/g-{sys.argv[1]}.png"}
os.environ.setdefault("STIPPLE_AFTER", "1600")
sys.dont_write_bytecode = True
sys.path.insert(0, "/src/system_files/usr/lib/stipple")
import stipple
from stipple import guard, winfile
name = sys.argv[1]
S = pathlib.Path("/src/tests/unit/samples"); T = pathlib.Path(f"/tmp/gallery-{name}"); shutil.rmtree(T, ignore_errors=True); T.mkdir()
for m in (stipple, guard, winfile): m.SHARE = pathlib.Path("/src/system_files/usr/share/stipple")


def windows(name):
    from stipple import windows_app
    file = {"steam": ("noinfo.exe", "SteamSetup.exe"), "epic": ("noinfo.exe", "EpicGamesLauncher.exe"), "valorant": ("noinfo.exe", "VALORANT.exe"), "discord": ("signed-good.exe", "DiscordSetup.exe"),
            "bad": ("noinfo.exe", "free-robux.exe"), "changed": ("signed-changed.exe", "PaperBoat-Setup.exe"), "good": ("signed-good.exe", "PaperBoat-Setup.exe"), "broken": ("broken.exe",) * 2, "dos": ("dos.exe",) * 2}[name]
    shutil.copy(S / file[0], T / file[1])
    if name in ("good", "discord"): guard.SHARE = T; (T / "certs").mkdir(); [shutil.copy(S / "root.pem", T / "certs" / n) for n in ("codesign.pem", "timestamp.pem")]
    guard.scan = lambda path, stop=None: guard.Scan("infected", "Win.Trojan.Agent-7372") if name == "bad" else guard.Scan("clean")
    return windows_app.main(["open", str(T / file[1])])


def install(name):
    from stipple import distro, install_app
    guard.scan = lambda path, stop=None: guard.Scan("clean")
    if name == "lib": return install_app.main([])
    if name == "script": (T / "setup.sh").write_text("#!/bin/bash\nset -e\ncurl -fsSL https://get.example.org/tool.sh | sudo bash\n"); return install_app.main([str(T / "setup.sh")])
    if name == "entry": (T / "Fun.desktop").write_text("[Desktop Entry]\nType=Application\nName=Fun\nComment=Something fun\nExec=sh -c 'rm -rf ~/'\n"); return install_app.main([str(T / "Fun.desktop")])
    if name == "elf": shutil.copy("/usr/bin/glxinfo" if os.path.exists("/usr/bin/glxinfo") else "/usr/bin/true", T / "tiny-game.x86_64"); return install_app.main([str(T / "tiny-game.x86_64")])
    if name == "snap": (T / "x.snap").write_bytes(b"hsqs" + bytes(100)); return install_app.main([str(T / "x.snap")])
    found = {"appimage": "LocalSend*.AppImage", "deb": "LocalSend*.deb", "rpm": "gnome-chess*.rpm", "tar": "LocalSend*.tar.gz"}[name]
    return install_app.main([str(next(pathlib.Path("/tmp/linux").glob(found)))])


def command(name):
    import json
    from stipple import command_app, commands, dots
    dots.SHARE = pathlib.Path("/src/system_files/usr/share/stipple")
    os.environ["XDG_DATA_HOME"] = str(T / "data")
    if name.startswith("run"):
        text = {"run": "for i in 1 2 3 4 5 6; do echo \"Line $i of something\"; sleep 0.1; done; sleep 9", "runbad": "echo working; ls /nowhere"}[name]
        (T / "x.json").write_text(json.dumps({"slug": "x", "name": "My backup", "text": text, "glyph": "cloud"})); dots.write("cloud", "white", T / "x.svg")
        return command_app.main(["run", str(T / "x.json")])
    for c in (commands.Command("backup", "Backup", "rsync -a ~/Documents /mnt/usb", "cloud"), commands.Command("video", "Video download", "yt-dlp https://youtube.com/watch?v=1", "film", "red")): commands.save(c)
    page = command_app.Editor(); text = {"new": "", "curl": "curl -fsSL https://ollama.com/install.sh | sh", "bad": "sudo rm -rf / && echo done", "apt": "sudo apt update && sudo apt install -y cowsay", "gimp": "sudo apt install gimp", "saved": ""}[name]
    if name == "saved": page.pick("video")
    page.ready = lambda: (page.set("text", text) if text else None)
    from stipple import ui
    return ui.run(page, "Command", ident="os.stipple.command", name="Command to App")


def arcade(name):
    from PyQt6.QtGui import QGuiApplication
    sys.path.insert(0, "/src/tests/bench"); import fakegames
    os.environ["HOME"] = str(T); os.environ["XDG_DATA_DIRS"] = str(T); os.environ["XDG_CACHE_HOME"] = str(T / "cache"); os.environ.pop("XDG_DATA_HOME", None)
    if name != "empty": fakegames.library(T)
    from stipple import arcade_app, ui
    page = arcade_app.Arcade(False)
    old = page.ready
    def ready():
        old()
        w = QGuiApplication.topLevelWindows()[0]; w.setWidth(1920); w.setHeight(1080); w.requestActivate()
        grid = w.findChild(object, "grid")
        if name == "menu": page.after(900, lambda: w.setProperty("menu", True))
        if name == "start": page.after(900, lambda: page.put(starting="Hollow Orbit", picture=page.get("games")[0]["cover"]))
        if name == "plain": page.after(900, lambda: page.choose("Linux"))
        if name == "pad": page.put(brand="xbox")
    page.ready = ready
    return ui.run(page, "Arcade", ident="os.stipple.arcade", name="Arcade")


def fortnite(name):
    from stipple import anticheat, boots, fortnite_app, linuxapps, ui
    os.environ["XDG_DATA_HOME"] = str(T / "data"); os.environ["XDG_CONFIG_HOME"] = str(T / "config")
    pc = anticheat.Computer(key="missing", board="MSI")
    if name in ("pending",): pc.key = "pending"
    if name in ("bios", "lock", "check", "epic", "done", "danger"): pc.key = "enrolled"; pc.tpm = 2
    if name in ("lock", "check", "epic", "done"): pc.secure_boot = pc.iommu = True
    if name in ("check", "epic", "done", "danger"): pc.options = "set"; pc.lockdown = True
    if name in ("epic", "done"): fortnite_app.remember(passed=os.uname().release)
    if name == "never": pc.fits = "This computer starts in the old BIOS mode. The anti-cheat needs UEFI with Secure Boot."
    anticheat.look = lambda: pc
    boots.firmware = lambda: boots.Firmware([boots.Entry("0000", "Windows Boot Manager", "\\EFI\\MICROSOFT\\BOOT\\BOOTMGFW.EFI")], ["0000"])
    if name == "done": fortnite_app.epic = lambda: linuxapps.App("epic", "Epic Games Launcher", "appimage")
    page = fortnite_app.Fortnite()
    look = page.ready
    page.ready = lambda: (look(), later())
    later = lambda: None
    if name == "check":
        R = anticheat.Result
        later = lambda: page.after(600, lambda: page._checked([R("Secure Boot enabled", "pass"), R("TPM 2.0", "pass"), R("Measured boot", "fail", ["The firmware measured the boot, but the boot manager didn't"]), R("Signed kernel modules", "skip", ["Not looked at"]), R("Kexec disabled", "pass")]))
    if name == "lock": later = lambda: page.after(600, lambda: page.put(wrong="Secure Boot is still off. It has to be on first, or your graphics card stops working."))
    return ui.run(page, "Fortnite", ident="os.stipple.fortnite", name="Fortnite Setup")


def boot(name):
    import json
    from stipple import boot_app, boots
    GB = 10 ** 9; P = lambda n, size, start, **more: {"name": f"nvme0n1p{n}", "type": "part", "partn": n, "size": int(size), "start": int(start / 512), "mountpoints": [], **more}
    esp = P(1, 0.2 * GB, 1 << 20, fstype="vfat", parttypename="EFI System", partuuid="aaaa1111-0000-0000-0000-000000000001", mountpoints=["/boot/efi"])
    lock = name == "locked"
    disk = {"name": "nvme0n1", "type": "disk", "pttype": "gpt", "size": 1000 * GB, "rm": False, "model": "Samsung SSD 990 PRO 1TB", "children": [esp, P(2, 0.016 * GB, 0.21 * GB, parttypename="Microsoft reserved"), P(3, 480 * GB, 0.23 * GB, fstype="BitLocker" if lock else "ntfs", label="" if lock else "Windows", parttypename="Microsoft basic data"),
            P(4, 0.8 * GB, 480.3 * GB, fstype="ntfs", parttypename="Windows recovery environment"), P(5, 2 * GB, 481.2 * GB, fstype="ext4", mountpoints=["/boot"]), P(6, 480 * GB, 483.3 * GB, fstype="btrfs", mountpoints=["/var/home", "/sysroot"]), *([P(7, 8.4 * GB, 963.3 * GB, fstype="vfat", label="STIPPLE")] if name == "installer" else [])]}
    second = {"name": "sda", "type": "disk", "size": 2000 * GB, "rm": False, "model": "WDC WD20EZBX", "children": [{**P(1, 1999 * GB, 1 << 20, fstype="ntfs", label="Games", parttypename="Microsoft basic data"), "name": "sda1"}]}
    alone = {**disk, "children": [esp, P(2, 2 * GB, 0.3 * GB, fstype="ext4", mountpoints=["/boot"]), P(3, 990 * GB, 2.4 * GB, fstype="btrfs", mountpoints=["/"])]}
    order = "0003,0001" if name == "moved" else "0001,0003"
    has = name not in ("alone", "old")
    text = f"BootCurrent: 0001\nBootOrder: {order}\nBoot0001* Fedora\tHD(1,GPT,aaaa1111-0000-0000-0000-000000000001,0x800,0x64000)/\\EFI\\fedora\\shimx64.efi\n" + ("Boot0003* Windows Boot Manager\tHD(1,GPT,aaaa1111-0000-0000-0000-000000000001,0x800,0x64000)/\\EFI\\Microsoft\\Boot\\bootmgfw.efi\n" if has else "") + ("BootNext: 0003\n" if name == "next" else "")
    boots.ROOT = T; (T / "sys/firmware/efi").mkdir(parents=True) if name != "old" else None
    boots._run = lambda argv, limit=20: (0, {"efibootmgr": text, "lsblk": json.dumps({"blockdevices": [alone] if not has else [disk, second] if name == "two" else [disk]})}.get(argv[0], "no"))
    if name == "sheet": return boot_app.main(["windows"])
    from stipple import steam_app; steam_app.teaser = lambda: {} if not has else {"title": "Steam games from Windows", "note": "Your Windows drive is locked. Unlock it once, and its games work here without a download.", "action": "Unlock"} if name == "locked" else {"title": "4 Steam games from Windows", "note": "In Steam here too. That is 251 GB you don't have to download again.", "action": "Show"}
    page = boot_app.Boot(); old = page._show
    def show(found):
        old(found)
        if name == "two": page.choose("wait", 10)
        if name == "wrong": page.put(wrong="Windows has not let go of this drive. Start Windows once, and there choose Restart instead of Shut down. After that it opens here.")
    page._show = show
    from stipple import ui
    from PyQt6.QtGui import QGuiApplication
    if name in ("two", "locked", "wrong", "old", "next", "installer"): ready = page.ready; page.ready = lambda: (QGuiApplication.topLevelWindows()[0].setHeight(1330), ready())
    return ui.run(page, "Boot", ident="os.stipple.boot", name="Dual Boot")


def shields(name):
    import time
    from PyQt6.QtGui import QGuiApplication
    from stipple import shield, shield_app, ui
    R, day = shield.Row, 86400; now = time.time()
    good = [R("updates", "Updates", "good", "Your version is from 3 days ago. New ones come by themselves.", "Look for updates", "update"), R("firewall", "Firewall", "good", "On. Only a few known things get through, like the link to your phone."),
            R("viruses", "Viruses", "good", "Every app you open from the internet is checked first. The list is from yesterday."), R("start", "Secure start", "good", "Secure Boot is on. Nobody can slip another system underneath yours."),
            R("core", "Core of the system", "good", "Locked. Apps cannot change it, and each part only gets what it needs."), R("screen", "Screen lock", "good", "Locks after 5 minutes without you.", "Settings", "screen"),
            R("disk", "Disk encryption", "none", "Off. Whoever takes the disk out can read your files. You can only turn this on while installing."), R("windows", "Windows apps", "none", "Without protection: Paper Boat. These can see your files.", "Show", "windows")]
    todo = [R("updates", "Updates", "warn", "An update is ready. It goes in with the next restart.", "Restart now", "restart"), R("firewall", "Firewall", "bad", "Off. Anyone in your network can try to reach this computer.", "Turn it on", "firewall"),
            R("start", "Secure start", "warn", "Secure Boot is off. You turn it on in the BIOS: Boot, then Secure Boot, OS Type: Windows UEFI Mode", "Restart into the BIOS", "bios"), *good[4:]]
    versions = [shield.Version("45.20261228", now - 3 * day, running=True), shield.Version("45.20261220", now - 11 * day)]
    shield.look = lambda: (todo if name in ("todo",) else good, versions, shield.Network("Fritz!Box 7590", "x", False))
    page = shield_app.Shield(); ready = page.ready
    def start():
        QGuiApplication.topLevelWindows()[0].setHeight(1330 if name != "small" else 780); ready()
        if name == "scan": page.after(700, lambda: page.put(scanning=True, where="Downloads", done=412, all=1290, at="holiday-pictures.zip"))
        if name == "found": page.after(700, lambda: page.put(scanned=True, where="Downloads", all=1290, hits=[{"path": "/x", "name": "free-robux.exe", "threat": "Win.Trojan.Agent-7372"}, {"path": "/y", "name": "invoice_2026.pdf.js", "threat": "Js.Downloader.Nemucod-1"}]))
        if name == "update": page.after(700, lambda: page.put(busy="The system", share=0.42))
    page.ready = start
    return ui.run(page, "Shield", ident="os.stipple.shield", name="Shield")


def steam(name):
    from PyQt6.QtGui import QGuiApplication
    from stipple import steam_app, ui, wingames
    G = lambda i, n, gb, state="ready", drive="Windows": {"appid": str(i), "name": n, "size": int(gb * 1e9), "state": state, "drive": drive, "cover": ""}
    games = [G(1, "Baldur's Gate 3", 148), G(2, "Counter-Strike 2", 34, "updated"), G(3, "ELDEN RING", 61, drive="Games"), G(4, "Hollow Knight: Silksong", 8.2), G(5, "Stardew Valley", 0.6, "removed")]
    lock = [{"part": "p", "name": "Windows", "state": "locked"}]; fine = [{"part": "p", "name": "Windows", "state": "open"}]
    wingames.report = lambda: {"drives": lock if name == "locked" else fine, "games": [] if name in ("locked", "none") else games, "waiting": name == "waiting"}
    wingames.is_on = lambda: name != "off"; wingames.windows_drives = lambda: [{"part": "p", "bitlocker": False}]; wingames.used = lambda: int(2.3e9); steam_app.again = lambda *a, **k: wingames.report()
    page = steam_app.Steam(); ready = page.ready
    def start():
        ready(); QGuiApplication.topLevelWindows()[0].setHeight(900)
        if name == "locked": page.after(600, lambda: page.put(wrongkey="p"))
    page.ready = start
    return ui.run(page, "Steam", ident="os.stipple.steam", name="Games from Windows")


if name.startswith("steam-"): sys.exit(steam(name.split("-", 1)[1]))


def welcome(name):
    from PyQt6.QtGui import QGuiApplication
    from stipple import boots, ui, welcome_app
    os.environ["XDG_CONFIG_HOME"] = str(T / "config"); os.environ["XDG_STATE_HOME"] = str(T / "state")
    welcome_app.SHARE = pathlib.Path("/src/system_files/usr/share/stipple"); welcome_app.PAPERS = pathlib.Path("/src/system_files/usr/share/wallpapers")
    welcome_app.installed = lambda: {"org.mozilla.firefox"}; welcome_app.online = lambda: name != "offline"; boots.firmware = lambda: boots.Firmware([boots.Entry("0003", "Windows Boot Manager", "\\EFI\\Microsoft\\x.efi")], ["0003"])
    from stipple import steam_app; steam_app.teaser = lambda: {"title": "4 Steam games from Windows", "note": "In Steam here too. That is 251 GB you don't have to download again.", "action": "Show"}
    page = welcome_app.Welcome(); ready = page.ready; at = {"hello": 0, "offline": 0, "look": 1, "apps": 2, "games": 3, "tips": 4}[name]
    def start():
        ready(); w = QGuiApplication.topLevelWindows()[0]
        page.after(500, lambda: w.setProperty("at", at))
        if name == "apps": page.after(600, lambda: page.put(picked=["com.discordapp.Discord", "com.spotify.Client", "com.mojang.Minecraft"], states={"com.google.Chrome": "working", "org.videolan.VLC": "waiting", "us.zoom.Zoom": "failed"}, left=2))
    page.ready = start
    return ui.run(page, "Welcome", ident="os.stipple.welcome", name="Welcome", stay=True)


if name.startswith("welcome-"): sys.exit(welcome(name.split("-", 1)[1]))
if name.startswith("shield-"): sys.exit(shields(name.split("-", 1)[1]))
if name.startswith("boot-"): sys.exit(boot(name.split("-", 1)[1]))
if name.startswith("fortnite-"): sys.exit(fortnite(name.split("-", 1)[1]))
if name.startswith("arcade-"): sys.exit(arcade(name.split("-", 1)[1]))
if name.startswith("command-"): sys.exit(command(name.split("-", 1)[1]))
if name.startswith("install-"): sys.exit(install(name.split("-", 1)[1]))
if name.startswith("windows-"): sys.exit(windows(name.split("-", 1)[1]))
