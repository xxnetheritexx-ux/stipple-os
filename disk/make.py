#!/usr/bin/python3
"""make.py IMAGE: writes the installer's settings (config.toml for bootc-image-builder) to the screen."""
import base64
import io
import pathlib
import re
import sys
import tarfile
import textwrap

HERE = pathlib.Path(__file__).parent
PLACES = {".css": "usr/share/anaconda/pixmaps/fedora.css", ".png": "usr/share/anaconda/pixmaps/", ".ttf": "usr/share/fonts/stipple/"}      # in the installer's own system


def look() -> str:
    """The folder "look" as an archive, written in letters."""
    out = io.BytesIO()
    with tarfile.open(fileobj=out, mode="w:xz") as pack:
        for file in sorted((HERE / "look").iterdir()):
            place, data = PLACES[file.suffix], file.read_bytes(); one = tarfile.TarInfo(place + (file.name if place.endswith("/") else "")); one.size, one.mode = len(data), 0o644; pack.addfile(one, io.BytesIO(data))
    return textwrap.fill(base64.b64encode(out.getvalue()).decode(), 200)


def main(image: str) -> str:
    if not re.fullmatch(r"[a-z0-9.-]+(/[a-z0-9._-]+)+:[a-zA-Z0-9._-]+", image): raise SystemExit(f"not an image: {image}")
    script = (HERE / "installer.ks").read_text().replace("ANSWERS\n", (HERE / "answers.py").read_text()).replace("transport registry IMAGE\n", f"transport registry {image}\n").replace("\nLOOK\n", f"\n{look()}\n")
    if "'''" in script or "KICKSTART" in script or "\nANSWERS" in script or "\nLOOK" in script: raise SystemExit("the script can't be put into the settings")
    return (HERE / "iso.toml").read_text().replace("KICKSTART\n", script)


if __name__ == "__main__": print(main(sys.argv[1]), end="")
