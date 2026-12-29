import QtQuick
import org.kde.plasma.private.volume as Vol
import os.stipple.kit

Card {
    readonly property var sink: Vol.PreferredDevice.sink
    readonly property bool ready: !!sink
    readonly property real level: sink ? sink.volume / Vol.PulseAudio.NormalVolume : 0
    radius: 18
    Body { x: 20; anchors.verticalCenter: parent.verticalCenter; text: "Volume"; font.weight: Font.Medium }
    DotSlider {
        anchors { left: parent.left; leftMargin: 122; right: parent.right; rightMargin: 78; verticalCenter: parent.verticalCenter }
        value: parent.level; active: !!parent.sink && !parent.sink.muted
        Accessible.name: "Volume"
        onMoved: v => { parent.sink.volume = Math.round(v * Vol.PulseAudio.NormalVolume); if (parent.sink.muted) parent.sink.muted = false }
    }
    Caps { anchors { right: parent.right; rightMargin: 20; verticalCenter: parent.verticalCenter } text: Math.round(parent.level * 100) + "%"; color: Theme.text }
}
