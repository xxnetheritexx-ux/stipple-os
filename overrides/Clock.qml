import QtQuick
import os.stipple.kit

// The big clock on the lock screen and the login screen.
Column {
    id: root
    spacing: 30
    readonly property string digits: Now.time.padStart(5, " ")

    Row {
        id: face
        anchors.horizontalCenter: parent.horizontalCenter
        spacing: 14
        Repeater {
            model: 5
            DotMatrix {
                required property int index
                readonly property string c: root.digits[index]
                visible: c !== " "
                rows: c === ":" ? [".", ".", "r", ".", "r", ".", "."] : spell(c)
                pitch: 17
                unlit: c === ":" ? "transparent" : "#1d1d20"
            }
        }
    }
    Caps {
        anchors.horizontalCenter: parent.horizontalCenter
        text: Qt.locale().toString(Now.date, "dddd d MMMM")
        size: 16
        color: Theme.text
    }
}
