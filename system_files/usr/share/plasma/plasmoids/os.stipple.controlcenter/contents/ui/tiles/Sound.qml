import QtQuick
import org.kde.plasma.private.volume as Vol
import os.stipple.kit

Tile {
    readonly property var sink: Vol.PreferredDevice.sink
    title: "Sound"
    enabled: !!sink
    on: !!sink && !sink.muted
    note: !sink ? "No device" : sink.muted ? "Muted" : Math.round(sink.volume / Vol.PulseAudio.NormalVolume * 100) + "%"
    onToggled: sink.muted = !sink.muted
    onOpened: root.page = "Sound"
}
