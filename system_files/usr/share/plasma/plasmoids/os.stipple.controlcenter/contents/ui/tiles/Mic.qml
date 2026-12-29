import QtQuick
import org.kde.plasma.private.volume as Vol
import os.stipple.kit

Tile {
    readonly property var source: Vol.PreferredDevice.source
    title: "Microphone"
    enabled: !!source
    on: !!source && !source.muted
    note: !source ? "None" : source.muted ? "Muted" : "Live"
    onToggled: source.muted = !source.muted
    onOpened: root.page = "Microphone"
}
