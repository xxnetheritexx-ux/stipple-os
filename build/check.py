"""Part of check.sh: do all our windows and desktop parts still load with this Qt and this Plasma? Without a screen, so everything is drawn by the processor."""
import importlib
import os
import pathlib
import subprocess
import sys

sys.dont_write_bytecode = True
QML, PLASMOIDS = pathlib.Path("/usr/lib/stipple/qml"), pathlib.Path("/usr/share/plasma/plasmoids")
ENV = {**os.environ, "QT_QPA_PLATFORM": "offscreen", "QT_QUICK_BACKEND": "software", "HOME": "/tmp/home", "XDG_RUNTIME_DIR": "/tmp/run", "QT_LOGGING_RULES": "*.debug=false", "DBUS_SESSION_BUS_ADDRESS": "disabled:"}
WINDOWS = [["welcome"], ["shield"], ["boot"], ["steam"], ["fortnite"], ["arcade"], ["command"], ["windows"], ["install"]]


def compiles() -> int:
    """Every QML file by itself: finds imports and types that are gone."""
    from PyQt6.QtCore import QUrl
    from PyQt6.QtGui import QGuiApplication
    from PyQt6.QtQml import QQmlComponent, QQmlEngine
    app, engine, bad = QGuiApplication([]), QQmlEngine(), 0                      # noqa: F841 (the engine needs an app)
    files = [*QML.glob("*.qml"), *QML.glob("parts/*.qml"), *PLASMOIDS.glob("os.stipple.*/contents/**/*.qml"), *pathlib.Path("/usr/share/plasma/look-and-feel/os.stipple.desktop").rglob("*.qml")]
    for file in files:
        part = QQmlComponent(engine, QUrl.fromLocalFile(str(file)))
        if part.isError(): bad += 1; print(f"FAIL  {file}\n      " + "\n      ".join(e.toString() for e in part.errors()[:3]))
    print(f"{len(files) - bad} of {len(files)} QML files load"); return bad


def main() -> int:
    if sys.argv[1:] == ["qml"]: return compiles()
    for folder in ("/tmp/home", "/tmp/run"): os.makedirs(folder, mode=0o700, exist_ok=True)
    bad = subprocess.run([sys.executable, __file__, "qml"], env=ENV).returncode
    sys.path.insert(0, "/usr/lib/stipple")
    for file in sorted(pathlib.Path("/usr/lib/stipple/stipple").glob("*.py")): importlib.import_module(f"stipple.{file.stem}") if file.stem != "__init__" else None
    running = [(w, picture := f"/tmp/{w[0]}.png", subprocess.Popen(["stipple", *w], env={**ENV, "STIPPLE_PICTURE": picture, "STIPPLE_AFTER": "2500"}, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)) for w in WINDOWS]
    for w, picture, p in running:
        try: said = p.communicate(timeout=90)[0]
        except subprocess.TimeoutExpired: p.kill(); said = "it did not finish"
        lines = [l for l in said.splitlines() if "Error" in l or "error" in l or "Traceback" in l or "is not a type" in l]
        size = os.path.getsize(picture) if os.path.exists(picture) else 0
        if size < 3000: bad += 1; print(f"FAIL  stipple {w[0]}: no picture\n" + "\n".join(said.splitlines()[-12:]))
        elif lines: bad += 1; print(f"FAIL  stipple {w[0]}:", *lines[:5], sep="\n      ")
        else: print(f"ok    stipple {w[0]}")
    return min(bad, 100)


if __name__ == "__main__": sys.exit(main())
