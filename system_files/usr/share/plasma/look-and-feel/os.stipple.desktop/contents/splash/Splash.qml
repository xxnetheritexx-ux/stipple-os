import QtQuick
import os.stipple.kit

// Shown between signing in and the desktop.
Rectangle {
    id: splash
    property int stage: 0
    color: "#000000"
    Column {
        anchors.centerIn: parent
        spacing: 56
        opacity: splash.stage >= 6 ? 0 : 1
        Behavior on opacity { NumberAnimation { duration: 240 } }
        DotMatrix { anchors.horizontalCenter: parent.horizontalCenter; text: "Stipple"; pitch: 9; unlit: "#161618" }
        DotBar {
            anchors.horizontalCenter: parent.horizontalCenter
            width: 330; pitch: 14; dot: 5
            property real shown: splash.stage / 6
            Behavior on shown { NumberAnimation { duration: 420; easing.type: Easing.OutCubic } }
            value: shown; head: Theme.red
        }
    }
}
