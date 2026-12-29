"""stipple <app> [...] - starts one of the apps that come with Stipple OS."""
from __future__ import annotations

import importlib
import sys

HIDDEN = {"login": ("login", "")}
APPS = {
    "windows": ("windows_app", "open, run and manage Windows apps"),
    "install": ("install_app", "install a Linux app from a file"),
    "command": ("command_app", "turn a terminal command into an app"),
    "arcade": ("arcade_app", "your games, full screen"),
    "fortnite": ("fortnite_app", "get Fortnite and its anti-cheat going"),
    "shield": ("shield_app", "security at a glance"),
    "steam": ("steam_app", "the Steam games that are installed in Windows"),
    "boot": ("boot_app", "switch between Stipple and Windows"),
    "welcome": ("welcome_app", "first steps"),
}


def main(argv: list[str]) -> int:
    if not argv or argv[0] not in APPS | HIDDEN:
        print("stipple <app>\n")
        for name, (_, what) in APPS.items(): print(f"  {name:10}{what}")
        return 0 if argv in ([], ["--help"], ["-h"]) else 2
    return importlib.import_module(f"stipple.{(APPS | HIDDEN)[argv[0]][0]}").main(argv[1:]) or 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
