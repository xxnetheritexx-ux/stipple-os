import QtQuick
import org.kde.layershell as Shell
import os.stipple.kit

// The card that floats over the desktop while something starts.
Window {
    id: card
    property string name
    property string text                        // what is going on
    property string note                        // e.g. "312 MB"
    property string picture
    property string glyph: "windows"
    property real value: -1                     // 0 to 1, or below 0 when nobody knows
    signal hidden()

    readonly property bool dots: /^[ -~]{1,22}$/.test(name)

    width: 460
    height: 116
    flags: Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool
    color: "transparent"

    Shell.Window.scope: "stipple-launch"
    Shell.Window.layer: Shell.Window.LayerOverlay
    Shell.Window.anchors: Shell.Window.AnchorBottom
    Shell.Window.keyboardInteractivity: Shell.Window.KeyboardInteractivityNone
    Shell.Window.margins.bottom: 96
    Shell.Window.exclusionZone: -1

    Rectangle {
        anchors.fill: parent
        radius: 26
        color: Theme.panel
        border.width: 1
        border.color: Theme.line

        Picture {
            id: logo
            x: 24
            anchors.verticalCenter: parent.verticalCenter
            size: 56
            source: card.picture; glyph: card.glyph
        }
        Column {
            anchors { left: logo.right; leftMargin: 20; right: parent.right; rightMargin: 24; verticalCenter: parent.verticalCenter }
            spacing: 12
            Item {
                width: parent.width
                height: 22
                DotMatrix { anchors.verticalCenter: parent.verticalCenter; visible: card.dots; text: card.name; pitch: card.name.length <= 14 ? 3 : 2; accented: "." }
                Body { anchors.verticalCenter: parent.verticalCenter; visible: !card.dots; width: parent.width - 30; text: card.name; size: 18; font.weight: Font.DemiBold }
            }
            Item {
                id: track
                width: parent.width
                height: 5
                readonly property int count: Math.max(0, Math.floor(width / 9))
                property int step: 0
                Timer { interval: 45; repeat: true; running: card.visible && card.value < 0; onTriggered: track.step = (track.step + 1) % (track.count + 8) }
                Repeater {
                    model: track.count
                    Rectangle {
                        required property int index
                        readonly property int behind: track.step - index
                        x: index * 9; width: 5; height: 5; radius: 2.5
                        color: card.value >= 0 ? (index < Math.round(card.value * track.count) ? Theme.text : Theme.off)
                             : behind === 0 ? Theme.red : behind > 0 && behind < 8 ? Theme.text : Theme.off
                        opacity: card.value < 0 && behind > 0 && behind < 8 ? 1 - behind * 0.11 : 1
                    }
                }
            }
            Item {
                width: parent.width
                height: status.height
                Caps { id: status; anchors { left: parent.left; right: extra.left; rightMargin: 8 } text: card.text }
                Caps { id: extra; anchors.right: parent.right; text: card.note; color: Theme.text }
            }
        }
        MouseArea {
            anchors { right: parent.right; top: parent.top }
            width: 38; height: 38
            hoverEnabled: true
            cursorShape: Qt.PointingHandCursor
            Accessible.role: Accessible.Button
            Accessible.name: qsTr("Hide")
            onClicked: card.hidden()
            DotMatrix { anchors.centerIn: parent; glyph: "cross"; pitch: 1.5; color: parent.containsMouse ? Theme.text : Theme.faint }
        }
    }
}
