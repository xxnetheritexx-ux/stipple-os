#!/usr/bin/python3
"""Answers the few KWin D-Bus questions the shell asks at start. Test bench only."""
import dbus, dbus.service
from dbus.mainloop.glib import DBusGMainLoop
from gi.repository import GLib

DBusGMainLoop(set_as_default=True)
bus = dbus.SessionBus()


class KWin(dbus.service.Object):
    @dbus.service.method("org.kde.KWin", out_signature="s")
    def activeOutputName(self): return "HEADLESS-1"

    @dbus.service.method("org.kde.KWin", out_signature="s")
    def supportInformation(self): return "bench"

    @dbus.service.method("org.kde.KWin")
    def reconfigure(self): pass


name = dbus.service.BusName("org.kde.KWin", bus)
KWin(bus, "/KWin")
GLib.MainLoop().run()
