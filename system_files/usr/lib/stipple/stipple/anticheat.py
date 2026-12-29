"""Easy Anti-Cheat on Linux, which Fortnite needs: what this computer still lacks, in the order that is safe.

Epic asks for Secure Boot, a TPM and a locked down kernel. Bazzite brings the tool that sets and checks this ("ujust check-anticheat"); this module
finds out where the person is on the way, without asking for a password, and calls that tool when it is its turn.

The order matters. With lockdown on and Secure Boot off, the graphics driver is not allowed to load. So the kernel options come last.
"""
from __future__ import annotations

import os
import pathlib
import re
import subprocess
from dataclasses import dataclass, field

ROOT = pathlib.Path("/")                        # the tests look at a made-up computer
KEY = "/etc/pki/akmods/certs/akmods-ublue.der"
OPTIONS = ("lockdown=integrity", "iommu.passthrough=0", "intel_iommu=on", "sysctl.kernel.kexec_load_disabled=1")
LAUNCHER = "https://launcher.epicgames.com/"
HELPER = "/usr/libexec/stipple/secure-key"
PASSWORD = "universalblue"                      # what the blue screen asks for; the same on every Bazzite, it only protects against accidents


class Trouble(Exception):
    """Something went wrong. The message is for the person."""


def _text(path: str) -> str:
    try: return (ROOT / path.lstrip("/")).read_text(errors="replace")
    except OSError: return ""


def _run(argv: list[str], stdin: str | None = None, limit: float = 30) -> tuple[int, str]:
    try: run = subprocess.run(argv, input=stdin, stdin=None if stdin is not None else subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace", timeout=limit)
    except (OSError, subprocess.TimeoutExpired) as e: return 127, str(e)
    return run.returncode, re.sub(r"\x1b\[[0-9;]*m", "", run.stdout)


@dataclass
class Computer:
    fits: str = ""                  # why this computer cannot do it at all; empty when it can
    uefi: bool = True
    secure_boot: bool = False
    key: str = "unknown"            # enrolled, pending (the next start asks for it), missing, unknown
    tpm: int = 0
    iommu: bool = False
    options: str = "missing"        # set, pending (after a restart), missing
    lockdown: bool = False
    board: str = ""

    @property
    def firmware(self) -> bool: return self.secure_boot and self.tpm == 2 and self.iommu
    @property
    def danger(self) -> bool:
        """The graphics driver cannot load like this."""
        return self.lockdown and not self.secure_boot


def look() -> Computer:
    c = Computer()
    c.uefi = (ROOT / "sys/firmware/efi").is_dir()
    code, said = _run(["mokutil", "--sb-state"])
    c.secure_boot = "SecureBoot enabled" in said and "validation is disabled" not in said
    if (ROOT / KEY.lstrip("/")).is_file():
        code, said = _run(["mokutil", "--test-key", KEY])
        c.key = "pending" if "enrollment request" in said else "missing" if "is not enrolled" in said else "enrolled" if "already enrolled" in said else "unknown"
    if c.key == "unknown" and c.secure_boot: c.key = "enrolled"          # it could not have started otherwise
    version = _text("/sys/class/tpm/tpm0/tpm_version_major").strip()
    c.tpm = int(version) if version.isdigit() else 1 if (ROOT / "sys/class/tpm/tpm0").exists() else 0
    place = ROOT / "sys/class/iommu"
    c.iommu = place.is_dir() and any(place.iterdir())
    now = _text("/proc/cmdline").split()
    c.lockdown = "lockdown=integrity" in now or "[integrity]" in _text("/sys/kernel/security/lockdown")
    if all(o in now for o in OPTIONS): c.options = "set"
    else:
        code, said = _run(["rpm-ostree", "kargs"])
        if code == 0 and all(o in said.split() for o in OPTIONS): c.options = "pending"
    c.board = maker(_text("/sys/class/dmi/id/board_vendor") + " " + _text("/sys/class/dmi/id/sys_vendor"))
    if not c.uefi: c.fits = "This computer starts in the old BIOS mode. The anti-cheat needs UEFI with Secure Boot."
    elif _run(["systemd-detect-virt", "--vm"])[0] == 0 and not os.environ.get("STIPPLE_VM"): c.fits = "This is a virtual machine. The anti-cheat only works on a real computer."
    elif re.search(r"(?i)\bvalve\b", _text("/sys/class/dmi/id/sys_vendor")): c.fits = "The anti-cheat does not support Valve's own devices yet."
    return c


# --- where the switches are in the BIOS -----------------------------------------------------------------------------------------------------------------

def maker(text: str) -> str:
    for pattern, name in ((r"asustek|\basus\b", "ASUS"), (r"micro-star|\bmsi\b", "MSI"), (r"gigabyte|\baorus\b", "Gigabyte"), (r"asrock", "ASRock"), (r"lenovo", "Lenovo"), (r"\bdell\b|alienware", "Dell"), (r"hewlett|\bhp\b|\bomen\b", "HP"), (r"\bacer\b", "Acer")):
        if re.search(pattern, text.lower()): return name
    return ""


# Menus differ between models, so the window says "usually".
WHERE = {
    "secure": {"ASUS": "Boot › Secure Boot › OS Type: Windows UEFI mode", "MSI": "Settings › Security › Secure Boot", "Gigabyte": "Boot › Secure Boot (CSM has to be off)", "ASRock": "Security › Secure Boot", "": "Boot or Security › Secure Boot"},
    "tpm": {"ASUS": "Advanced › AMD fTPM configuration › Firmware TPM", "MSI": "Settings › Security › Trusted Computing", "Gigabyte": "Settings › Miscellaneous › AMD CPU fTPM", "ASRock": "Advanced › CPU Configuration › AMD fTPM switch", "": "Security › TPM, fTPM or Security Device"},
    "iommu": {"ASUS": "Advanced › AMD CBS › IOMMU", "MSI": "OC › Advanced CPU Configuration › AMD CBS › IOMMU", "Gigabyte": "Settings › Miscellaneous › IOMMU", "ASRock": "Advanced › AMD CBS › NBIO › IOMMU", "": "Advanced › AMD CBS › IOMMU"},
}


def switches(c: Computer) -> list[dict]:
    """What has to be on in the BIOS."""
    return [{"name": name, "on": on, "where": WHERE[key].get(c.board, WHERE[key][""])} for key, name, on in (("secure", "Secure Boot", c.secure_boot), ("tpm", "TPM 2.0", c.tpm == 2), ("iommu", "IOMMU", c.iommu))]


# --- doing it --------------------------------------------------------------------------------------------------------------------------------------------

def add_key() -> None:
    """Asks for the key to be added. The computer's own blue screen then asks the person during the next start."""
    code, said = _run(["pkexec", HELPER], limit=300)
    if code in (126, 127): raise Trouble("It needs your password to go on.")
    if code: raise Trouble(said.strip().splitlines()[-1] if said.strip() else "The key could not be added.")


@dataclass
class Result:
    title: str
    state: str                      # pass, fail, skip
    hints: list[str] = field(default_factory=list)


# Bazzite's tool talks to people with a terminal. These are the same things in our words.
NAMES = {"Supported hardware": "This computer is supported", "Secure Boot enabled": "Secure Boot is on", "Only well-known Machine Owner Keys": "Only known keys are trusted", "TPM 2.0": "TPM 2.0 is on", "Measured boot": "The start is recorded", "Signed kernel": "The system is signed",
         "Signed kernel modules": "All drivers are signed", "IOMMU enabled, passthrough disabled": "Memory protection (IOMMU) is on", "Kernel lockdown integrity mode": "The system is locked down", "Kexec disabled": "The system cannot be swapped while it runs", "BPF LSM active": "The anti-cheat can watch the system"}


def results(text: str) -> list[Result]:
    out: list[Result] = []
    for line in text.splitlines():
        if m := re.match(r"\[(PASS|FAIL|SKIP)\] (.+)", line.strip()): out.append(Result(m[2].strip(), m[1].lower()))
        elif out and line.startswith("       ") and line.strip(): out[-1].hints.append(line.strip())
        elif not line.strip(): continue
    return out


def check() -> list[Result]:
    """Everything that the anti-cheat will look at. Asks for the password."""
    code, said = _run(["ujust", "check-anticheat"], limit=300)
    found = results(said)
    if not found: raise Trouble("It needs your password for this check." if code in (126, 127) or "dismissed" in said or "Not authorized" in said else "The check did not work. Try again after an update.")
    return found


def _options(flag: str) -> bool:
    """Lets Bazzite's tool change the kernel options for the next start. True when a restart is needed."""
    code, said = _run(["ujust", "check-anticheat", flag], stdin="y\n", limit=600)
    last = [line for line in said.splitlines() if line.strip()]
    if re.search(r"^Done\. Reboot", said, re.M): return True
    if re.search(r"already set|None of EAC's", said): return "Reboot to apply" in said
    refused = next((line for line in last if line.startswith("Can't set")), "")
    if refused: raise Trouble(_plain(refused))
    if code in (126, 127) or "dismissed" in said or "Not authorized" in said or not last: raise Trouble("It needs your password to go on.")
    raise Trouble(last[-1])


def _plain(text: str) -> str:
    if "Secure Boot is off" in text: return "Secure Boot is still off. It has to be on first, or your graphics card stops working."
    if "IOMMU is turned off" in text: return "The IOMMU was turned off on purpose on this system. That usually means that the hardware has trouble with it, so nothing was changed."
    if "Unsigned kernel modules" in text: return "A driver that is not signed is in use. Restart and try again."
    return re.sub(r"^Can't set EAC's kernel arguments\.\s*", "", text)


def set_up() -> bool: return _options("--set-kargs")
def undo() -> bool: return _options("--unset-kargs")


def downloads() -> pathlib.Path:
    code, said = _run(["xdg-user-dir", "DOWNLOAD"], limit=5)
    path = pathlib.Path(said.strip()) if code == 0 and said.strip().startswith("/") else pathlib.Path.home() / "Downloads"
    return path if path.is_dir() else pathlib.Path.home()


def launcher_file() -> pathlib.Path | None:
    """Epic's launcher among the downloads, the newest one."""
    try: found = [p for p in downloads().iterdir() if re.search(r"(?i)epic.*\.appimage$", p.name) and p.is_file()]
    except OSError: return None
    return max(found, key=lambda p: p.stat().st_mtime, default=None)
