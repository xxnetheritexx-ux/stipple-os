import QtQuick
import org.kde.plasma.workspace.dbus as DBus
import os.stipple.kit
import os.stipple.shell

Tile {
    DBus.Properties {
        id: night
        busType: DBus.BusType.Session
        service: "org.kde.KWin.NightLight"; path: "/org/kde/KWin/NightLight"; iface: "org.kde.KWin.NightLight"
    }
    title: "Night Light"
    on: Boolean(night.properties.enabled)
    note: on ? "Warm" : "Off"
    onToggled: Run.start("kwriteconfig6 --notify --file kwinrc --group NightColor --key Active " + (on ? "false" : "true"))
    onOpened: { root.expanded = false; Run.start("systemsettings kcm_nightlight") }
}
