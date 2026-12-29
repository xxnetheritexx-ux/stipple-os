"""Is this file what it says it is, and is it known to be harmful?"""
from __future__ import annotations

import dataclasses
import hashlib
import json
import pathlib
import re
import shutil
import subprocess

from . import SHARE, cache, one_line

VIRUS_DB = pathlib.Path("/var/lib/clamav")


# --- who made it ----------------------------------------------------------------------------------------------------------

@dataclasses.dataclass
class Signature:
    state: str = "none"               # verified, unknown (signed, but not by someone we can check), broken (changed after signing), none
    signer: str = ""


def signature(path: str | pathlib.Path) -> Signature:
    """Check the publisher's signature on a Windows file."""
    roots, stamps = SHARE / "certs/codesign.pem", SHARE / "certs/timestamp.pem"
    argv = ["osslsigncode", "verify", "-ignore-cdp", "-CAfile", str(roots), "-TSA-CAfile", str(stamps), "-in", str(path)]
    try:
        run = subprocess.run(argv, capture_output=True, timeout=90, stdin=subprocess.DEVNULL)
    except (OSError, subprocess.TimeoutExpired):
        return Signature()
    text = run.stdout.decode("utf-8", "replace") + "\n" + run.stderr.decode("utf-8", "replace")
    worst = Signature()
    for part in text.split("Signature Index:")[1:]:          # a file can be signed more than once; one good signature covers all of it
        signer = _signer(part)
        if "MISMATCH" in part: return Signature("broken", signer)
        if re.search(r"Signature verification:\s*ok", part): return Signature("verified", signer)
        worst = Signature("unknown", signer or worst.signer)
    return worst


def _signer(text: str) -> str:
    """The company name from 'Subject: CN=Paper Boat\\, Inc.,O=Paper Boat\\, Inc.,C=US'"""
    line = re.search(r"Signer's certificate:.*?Subject:\s*(.+)", text, re.S)
    if not line: return ""
    fields = dict(p.split("=", 1) for p in re.split(r"(?<!\\),\s*", line.group(1).split("\n")[0]) if "=" in p)
    return one_line(re.sub(r"\\(.)", r"\1", fields.get("CN") or fields.get("O") or ""))


# --- viruses --------------------------------------------------------------------------------------------------------------

@dataclasses.dataclass
class Scan:
    state: str = "unknown"            # clean, infected, unknown (could not be checked)
    found: str = ""


def definitions() -> str:
    """Which virus list is installed. Empty while it is still being downloaded."""
    files = sorted(p for p in VIRUS_DB.glob("*") if p.suffix in (".cvd", ".cld", ".ndb", ".hdb"))
    return " ".join(f"{p.name}:{int(p.stat().st_mtime)}" for p in files)


def scan(path: str | pathlib.Path, stop=None) -> Scan:
    """Check one file with ClamAV. Remembers clean files until the virus list changes."""
    path, listed = pathlib.Path(path), definitions()
    if not listed or not shutil.which("clamscan"):
        return Scan()
    memory, known = cache("scans.json"), {}
    try:
        known = json.loads(memory.read_text())
    except (OSError, ValueError):
        pass
    if known.get("list") != listed: known = {"list": listed, "clean": []}
    mark = digest(path)
    if mark in known["clean"]: return Scan("clean")
    argv = ["clamscan", "--no-summary", "--stdout", "--max-filesize=2000M", "--max-scansize=2000M", "--", str(path)]
    try:
        with subprocess.Popen(argv, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, stdin=subprocess.DEVNULL) as run:
            for waited in range(600):
                try:
                    out, _ = run.communicate(timeout=1); break
                except subprocess.TimeoutExpired:
                    if stop is not None and stop.is_set():
                        run.kill(); return Scan()
            else:
                run.kill(); return Scan()
    except OSError:
        return Scan()
    if run.returncode == 1:
        hit = re.search(r": (.+) FOUND\s*$", out.decode("utf-8", "replace"), re.M)
        return Scan("infected", one_line(hit.group(1) if hit else "something harmful", 80))
    if run.returncode == 0:
        known["clean"] = [*known["clean"][-499:], mark]
        memory.parent.mkdir(parents=True, exist_ok=True)
        memory.write_text(json.dumps(known))
        return Scan("clean")
    return Scan()


def digest(path: pathlib.Path) -> str:
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()
