# Stipple OS

A Linux for gaming PCs, drawn in dots. Near-black, one red accent, and nobody needs a terminal.

![The desktop](docs/desktop.jpg)

It is [Bazzite](https://bazzite.gg) underneath: Fedora, KDE Plasma, Steam, Proton and the NVIDIA driver, already set up. Stipple adds the look and the parts that make it feel as easy as Windows.

> **This is young.** It was built and tested on virtual PCs, not yet on many real ones. Back up your files before you install it.

## What it does

| | |
|---|---|
| **Windows apps** | Double-click an `.exe` or `.msi`. Stipple shows who made it, checks it for viruses, and runs or installs it with Proton. Every app gets its own space and its own entry in the Start menu. |
| **Linux apps** | Double-click works, too: AppImage, `.deb`, `.rpm`, `.flatpakref`, `.run`, `.sh` and plain programs. |
| **App store** | Bazaar, with thousands of apps from Flathub. |
| **Command to App** | Paste a terminal command. It becomes an app with a name and an icon. Commands written for Ubuntu, Fedora or Arch run in a small copy of that system. |
| **Arcade** | All your games on one full screen, for a controller or a keyboard. Steam, Epic, GOG, Lutris. |
| **Fortnite** | A guide through everything that Easy Anti-Cheat asks for on Linux. |
| **Games from Windows** | Steam games that are installed in Windows show up in Steam here, without a second download. |
| **Dual boot** | Windows and Stipple on one PC. Choose at the start, or switch with one click. |
| **Shield** | Updates, firewall, virus check, secure start: one page that says if all is well. |

| Arcade | Command to App |
|---|---|
| ![Arcade](docs/arcade.jpg) | ![Command to App](docs/command.jpg) |

<details>
<summary>More pictures</summary>

| Shield | Dual Boot |
|---|---|
| ![Shield](docs/shield.jpg) | ![Dual Boot](docs/dual-boot.jpg) |
| **Fortnite Setup** | **Games from Windows** |
| ![Fortnite Setup](docs/fortnite.jpg) | ![Games from Windows](docs/steam-games.jpg) |
| **Opening a Windows app** | |
| ![Opening a Windows app](docs/windows-app.jpg) | |

</details>

## What your PC needs

- An AMD or Intel processor from the last ten years, and 8 GB of memory (16 GB for new games)
- An NVIDIA card, GTX 900 or newer. AMD and Intel graphics work as well
- 64 GB of free room, better 200 GB, and UEFI (every PC that came with Windows 10 or 11 has it)

There are two builds. **stipple** is for GTX 16, RTX 20 and newer, and for AMD and Intel graphics. **stipple-gtx** is for GTX 900 and GTX 10. Stipple Setup picks the right one.

## Install it next to Windows

1. **Back up** the files you can't lose.
2. Get **StippleSetup.exe** from the [newest release](../../releases/latest) and open it. Windows warns about it, because it isn't signed. *More info*, then *Run anyway*.
   - No *Run anyway*? Then Windows 11's *Smart App Control* is on, and it blocks every program without a signature. You can turn it off in *Windows Security* → *App & browser control* → *Smart App Control settings*, and on again when you are done. (Before the updates of April 2026, Windows could not turn it on again. Update first.)
3. It checks your PC and tells you if something is in the way.
4. Choose how much room Stipple gets: up to everything that is free, except 20 GB that stay for Windows. Your files stay where they are.
5. Choose a name and a password. If your drive is locked with BitLocker, write down the recovery key that it shows you.
6. It downloads about 7 GB and prepares everything. **Take a photo of the last page**, then press *Restart and install*.
7. Stipple installs itself, asks nothing and restarts. Then a **blue screen** appears once and waits for you: it asks whether the PC may trust Stipple's key. Choose with the arrow keys and Enter: *Enroll MOK*, *Continue*, *Yes*. Type `universalblue` (it stays invisible), then choose *Reboot*. The first start takes a few minutes, and the PC may restart by itself once more.

![Stipple Setup](docs/setup.jpg)

From then on, the PC asks at every start which system you want:

![The menu at the start](docs/start-menu.jpg)

If Windows starts again by itself in step 7, open Stipple Setup once more, or press F8, F11 or F12 right after switching the PC on and choose *Install Stipple OS*.

If nothing changes on the screen for more than 20 minutes in step 7 (before that, it may still be installing itself), hold the power button until the PC is off, and switch it on again: Windows starts as always. Open Stipple Setup, press *Restart and install* once more, and in the list choose the line with *simple picture*.

**About the room:** Windows can't move all of its own files while it runs, so often it gives only a part of what is free. The installer then does the rest after the restart, before anything else, and shows how far it is. Don't switch the PC off during that. Afterwards, Windows checks its drive once at its next start, and its restore points are gone. When BitLocker (*Device encryption* in Windows' settings) locks the drive, there is only what Windows gives, and the page tells you how much more there would be without it.

**To remove it:** open *Stipple Setup* in Windows and choose *Remove Stipple*. Windows gets its room back.

### With a USB stick

For a PC without Windows, or a second drive. Stipple Setup can make the stick (*Make a USB stick instead*). On Linux, download all pieces of one build, then join them:

```bash
cat stipple.iso.* > stipple.iso
```

Write `stipple.iso` to a stick with Fedora Media Writer or Ventoy and start the PC from it. **This way asks which disk to use, and it erases what you give it.** If text at the start stands still, press Enter.

## After the first start

A short welcome sets the look, the apps and the games. Good to know:

- **Fortnite**: open *Fortnite Setup*. It goes through the key, Secure Boot, TPM and the start-up protection, checks each one, and then gets the Epic Games Launcher. Epic calls this a beta, and tournaments are not included. If your Windows drive uses BitLocker, have the recovery key ready before you change anything in the BIOS.
- **Steam games from Windows**: open *Games from Windows*. The Windows drive is only read, never changed. Updates and saves from Stipple stay on this side.
- **Something broke after an update?** Open *Shield* and choose *Go back to the version before*.

Some games don't work on Linux at all, because their anti-cheat refuses it: Valorant, League of Legends, Call of Duty, Battlefield 6 and others. That is what Windows is still there for. [areweanticheatyet.com](https://areweanticheatyet.com) keeps the list.

## Make your own

1. Copy this repository into your account. It has to be **public**: the PCs fetch their updates from it.
2. Under *Actions*, allow workflows, choose *System* and press *Run workflow*. It builds the system, and after that the installer. All of this happens at GitHub, so you can close the page and come back later.
3. The first time, *System* stops after a minute, because GitHub makes new packages private. It names the two pages where you change that. Then run it again.

After that it looks for updates once a day and builds a new installer about once a month.

| Folder | What is in it |
|---|---|
| `system_files/` | Everything that ends up in the system: desktop, apps, theme |
| `build/`, `overrides/` | How the system gets built, and the check that stops a broken one |
| `disk/` | The installer: its answers and its layout |
| `windows/` | Stipple Setup, the program for Windows |
| `tools/` | Makes the icons, the wallpapers and the lists |
| `tests/` | Tests: `python3 -m pytest tests/unit` |

## Credits

Stipple is its own project. It has nothing to do with Nothing Technology Limited; it only shares a taste for dots. Its parts come from many people:
[Universal Blue and Bazzite](https://github.com/ublue-os/bazzite),
[KDE](https://kde.org),
[Valve's Proton](https://github.com/ValveSoftware/Proton) and [umu-launcher](https://github.com/Open-Wine-Components/umu-launcher),
[Bazaar](https://github.com/kolunmi/bazaar),
[YAMIS icons by dirn](https://bitbucket.org/dirn-typo/yet-another-monochrome-icon-set),
[Are We Anti-Cheat Yet](https://github.com/AreWeAntiCheatYet/AreWeAntiCheatYet),
and the fonts Doto, Inter, Space Mono and JetBrains Mono.

[GPL 3](LICENSE). Fonts, icons and lists keep their own licences, which lie next to them.
