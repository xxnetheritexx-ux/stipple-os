import QtQuick
import org.kde.bluezqt as BluezQt
import os.stipple.kit

Tile {
    readonly property var manager: BluezQt.Manager
    readonly property int joined: manager.connectedDevices.length
    title: "Bluetooth"
    enabled: manager.adapters.length > 0 || manager.bluetoothBlocked
    on: manager.bluetoothOperational
    note: !enabled ? "None" : !on ? "Off" : joined === 1 ? manager.connectedDevices[0].name : joined ? joined + " joined" : "On"
    onToggled: {
        const off = manager.bluetoothOperational
        manager.bluetoothBlocked = off
        manager.adapters.forEach(a => a.powered = !off)
    }
    onOpened: root.page = "Bluetooth"
}
