"""The bridge between Python and the QML windows.

An app is a Page. QML sees it as `app`, and everything it `put()` as `s.<name>`. Work goes to threads with `later()`; put() may be called from any of them.
"""
from __future__ import annotations

import os
import pathlib
import signal
import sys
import threading
import traceback

os.environ.setdefault("QT_QUICK_CONTROLS_STYLE", "Basic")
os.environ.setdefault("QT_QUICK_FLICKABLE_WHEEL_DECELERATION", "10000")

from PyQt6.QtCore import QObject, QTimer, QUrl, Qt, pyqtSignal, pyqtSlot
from PyQt6.QtGui import QDesktopServices, QGuiApplication, QIcon
from PyQt6.QtQml import QQmlApplicationEngine, QQmlPropertyMap

from . import QML


class Page(QObject):
    _put = pyqtSignal(dict)
    _call = pyqtSignal(object, object)

    def __init__(self, **start):
        super().__init__()
        self.s = QQmlPropertyMap(self)
        self._put.connect(self._insert, Qt.ConnectionType.QueuedConnection)
        self._call.connect(lambda run, args: run(*args), Qt.ConnectionType.QueuedConnection)
        self._insert(start)

    def put(self, **values) -> None:
        """Show new values. Safe from every thread."""
        if threading.current_thread() is threading.main_thread(): self._insert(values)
        else: self._put.emit(values)

    def get(self, name: str):
        return self.s.value(name)

    def _insert(self, values: dict) -> None:
        for k, v in values.items(): self.s.insert(k, v)

    def later(self, work, *args, then=None, failed=None) -> threading.Thread:
        """work(*args) in a thread; then(result) or failed(error) back here."""
        def run():
            try:
                result = work(*args)
            except Exception as e:
                if failed is None: traceback.print_exc()
                else: self._call.emit(failed, (e,))
            else:
                if then: self._call.emit(then, (result,))
        thread = threading.Thread(target=run, daemon=True)
        thread.start()
        return thread

    def after(self, ms: int, work) -> None:
        QTimer.singleShot(ms, work)

    @pyqtSlot(str)
    def visit(self, address: str) -> None:
        QDesktopServices.openUrl(QUrl(address))

    @pyqtSlot(str)
    def show(self, path: str) -> None:
        QDesktopServices.openUrl(QUrl.fromLocalFile(path))

    @pyqtSlot(str)
    def copy(self, text: str) -> None:
        QGuiApplication.clipboard().setText(text)

    @pyqtSlot(list)
    def start(self, argv: list) -> None:
        start([str(a) for a in argv])

    @pyqtSlot()
    def quit(self) -> None:
        QGuiApplication.quit()


def start(argv: list[str]) -> bool:
    """Start another program and forget about it."""
    import subprocess
    try:
        subprocess.Popen(argv, start_new_session=True, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return True
    except OSError:
        return False


def application(ident: str, name: str) -> QGuiApplication:
    """ident is the name of the .desktop file, so the dock shows the right icon."""
    app = QGuiApplication.instance() or QGuiApplication(["stipple"])
    app.setApplicationName(ident); app.setApplicationDisplayName(name); app.setDesktopFileName(ident)
    app.setWindowIcon(QIcon.fromTheme(ident.replace("os.stipple.", "stipple-")))
    return app


def run(page: Page, qml: str, *, ident: str, name: str, stay: bool = False) -> int:
    """Show qml/<qml>.qml until its last window closes (or, with stay, until page.quit())."""
    app = application(ident, name)
    app.setQuitOnLastWindowClosed(not stay)
    signal.signal(signal.SIGINT, signal.SIG_DFL)
    engine = QQmlApplicationEngine()
    engine.rootContext().setContextProperty("app", page)
    engine.rootContext().setContextProperty("s", page.s)
    engine.load(QUrl.fromLocalFile(str(QML / f"{qml}.qml")))
    if not engine.rootObjects():
        print(f"{qml}.qml could not be shown", file=sys.stderr)
        return 1
    picture = os.environ.get("STIPPLE_PICTURE")                 # for the tests: save a picture of the first window, then quit
    if picture: QTimer.singleShot(int(os.environ.get("STIPPLE_AFTER", "1500")), lambda: _picture(engine, pathlib.Path(picture)))
    if hasattr(page, "ready"): QTimer.singleShot(0, page.ready)
    code = app.exec()
    del engine
    return code


def _picture(engine: QQmlApplicationEngine, path: pathlib.Path) -> None:
    from PyQt6.QtQuick import QQuickWindow                      # noqa: F401  (so that Python knows the windows as Quick windows)
    for window in [w for w in QGuiApplication.topLevelWindows() if w.isVisible()][:1]:
        window.grabWindow().save(str(path))
    QGuiApplication.exit(0)
