#!/usr/bin/python3
"""make.py IMAGE: writes the installer's settings (config.toml for bootc-image-builder) to the screen."""
import pathlib
import re
import sys

HERE = pathlib.Path(__file__).parent


def main(image: str) -> str:
    if not re.fullmatch(r"[a-z0-9.-]+(/[a-z0-9._-]+)+:[a-zA-Z0-9._-]+", image): raise SystemExit(f"not an image: {image}")
    script = (HERE / "installer.ks").read_text().replace("ANSWERS\n", (HERE / "answers.py").read_text()).replace("transport registry IMAGE\n", f"transport registry {image}\n")
    if "'''" in script or "KICKSTART" in script or "\nANSWERS" in script: raise SystemExit("the script can't be put into the settings")
    return (HERE / "iso.toml").read_text().replace("KICKSTART\n", script)


if __name__ == "__main__": print(main(sys.argv[1]), end="")
