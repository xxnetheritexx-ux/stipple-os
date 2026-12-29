import QtQuick
import QtQuick.Effects
import org.kde.plasma.plasmoid
import org.kde.plasma.core as PlasmaCore
import os.stipple.kit
import os.stipple.shell

PlasmoidItem {
    id: root
    Plasmoid.backgroundHints: PlasmaCore.Types.NoBackground
    preferredRepresentation: fullRepresentation
    fullRepresentation: Card {
        id: card
        readonly property real u: Math.min(width / 432, height / 200)
        implicitWidth: 432; implicitHeight: 200
        radius: 26 * u

        Item {
            id: disc
            x: 20 * card.u; y: 18 * card.u
            width: 96 * card.u; height: width
            Repeater {
                model: 3
                Rectangle {
                    required property int index
                    anchors.centerIn: parent
                    width: disc.width - index * 10 * card.u; height: width; radius: width / 2
                    color: index ? "transparent" : "#0c0c0e"
                    border.width: 1; border.color: "#2e2e32"
                }
            }
            Item {
                id: turning
                anchors.centerIn: parent
                width: 66 * card.u; height: width
                RotationAnimator on rotation { from: 0; to: 360; duration: 14000; loops: Animation.Infinite; running: true; paused: !Media.playing }
                Image {
                    id: cover
                    anchors.fill: parent
                    source: Media.cover
                    sourceSize: Qt.size(256, 256)
                    fillMode: Image.PreserveAspectCrop
                    asynchronous: true
                    visible: false
                    layer.enabled: true
                }
                Rectangle { id: round; anchors.fill: parent; radius: width / 2; visible: false; layer.enabled: true }
                MultiEffect { anchors.fill: parent; source: cover; maskEnabled: true; maskSource: round; visible: cover.status === Image.Ready }
                Rectangle {
                    anchors.fill: parent; radius: width / 2; color: Theme.cardHi
                    visible: cover.status !== Image.Ready
                    DotMatrix { anchors.centerIn: parent; glyph: "music"; pitch: 3 * card.u; color: Media.active ? Theme.text : Theme.faint }
                }
            }
        }
        Column {
            anchors { left: disc.right; leftMargin: 20 * card.u; right: parent.right; rightMargin: 24 * card.u; verticalCenter: disc.verticalCenter }
            spacing: 5 * card.u
            Row {
                spacing: 7 * card.u
                Rectangle { anchors.verticalCenter: parent.verticalCenter; width: 6 * card.u; height: width; radius: width / 2; color: Media.playing ? Theme.red : Theme.faint }
                Caps { text: !Media.active ? "Idle" : (Media.playing ? "Playing" : "Paused") + (Media.app ? "  /  " + Media.app : ""); size: 11 * card.u }
            }
            Body { width: parent.width; text: Media.active ? Media.title : "Nothing playing"; size: 19 * card.u; font.weight: Font.DemiBold; color: Media.active ? Theme.text : Theme.dim }
            Body { width: parent.width; text: Media.active ? Media.artist : "Press play in any app"; size: 13 * card.u; color: Theme.dim }
        }
        Row {
            id: keys
            anchors { right: parent.right; rightMargin: 24 * card.u; bottom: parent.bottom; bottomMargin: 20 * card.u }
            spacing: 16 * card.u
            RoundButton { anchors.verticalCenter: parent.verticalCenter; width: 46 * card.u; height: width; glyph: "prev"; pitch: 2.2 * card.u; label: "Previous"; enabled: Media.canPrevious; onClicked: Media.previous() }
            RoundButton { width: 60 * card.u; height: width; glyph: Media.playing ? "pause" : "play"; pitch: 3 * card.u; label: Media.playing ? "Pause" : "Play"; primary: true; enabled: Media.active; onClicked: Media.toggle() }
            RoundButton { anchors.verticalCenter: parent.verticalCenter; width: 46 * card.u; height: width; glyph: "next"; pitch: 2.2 * card.u; label: "Next"; enabled: Media.canNext; onClicked: Media.next() }
        }
        DotBar {
            anchors { left: parent.left; leftMargin: 26 * card.u; right: keys.left; rightMargin: 24 * card.u; verticalCenter: keys.verticalCenter }
            pitch: 6 * card.u; dot: 2.6 * card.u
            value: Media.length > 0 ? Media.position / Media.length : 0
            head: Theme.red; unlit: "#4a4a50"
            MouseArea { anchors { fill: parent; margins: -10 } onClicked: m => Media.seek(Math.max(0, Math.min(1, (m.x - 10) / parent.width))) }
        }
    }
}
