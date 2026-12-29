"""Names for the apps that say what they are, the way Windows does it. The old name still finds them."""
import pathlib
import re

APPS = pathlib.Path("/usr/share/applications")
NAMES = {"io.github.kolunmi.Bazaar": "App Store", "org.kde.dolphin": "Files", "org.kde.konsole": "Terminal", "org.kde.spectacle": "Screenshot", "systemsettings": "Settings"}

for ident, name in NAMES.items():
    file = APPS / f"{ident}.desktop"
    if not file.is_file(): print("::warning::there is no", file); continue
    head, mark, rest = file.read_text().partition("\n[Desktop Action ")
    old = re.search(r"^Name=(.*)$", head, re.M)[1]
    head = re.sub(r"^Name\[.*\n", "", head, flags=re.M); head = re.sub(r"^Name=.*$", f"Name={name}", head, count=1, flags=re.M)
    head = re.sub(r"^(Keywords(?:\[[^]]*\])?=)", rf"\g<1>{old};", head, flags=re.M) if re.search(r"^Keywords=", head, re.M) else head.rstrip("\n") + f"\nKeywords={old};\n"
    file.write_text(head + mark + rest); print(f"{old} -> {name}")

# Ctrl+Shift+Esc opens the task manager, as in Windows
for file in [pathlib.Path("/usr/share/kglobalaccel/org.kde.plasma-systemmonitor.desktop"), APPS / "org.kde.plasma-systemmonitor.desktop"]:
    if file.is_file() and "Ctrl+Shift+Esc" not in (text := file.read_text()): file.write_text(re.sub(r"^(X-KDE-Shortcuts=.*)$", r"\1,Ctrl+Shift+Esc", text, flags=re.M))
