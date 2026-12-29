import QtQuick
import org.kde.kirigami as Kirigami
import os.stipple.kit

// The pop-up for volume, brightness and other keys.
Item {
    id: root
    property int timeout: 1800
    property var osdValue
    property int osdMaxValue: 100
    property string osdAdditionalText: ""
    property string icon
    property bool showingProgress: false
    readonly property real share: osdMaxValue > 0 ? Number(osdValue) / osdMaxValue : 0

    implicitWidth: showingProgress ? 330 : Math.min(520, words.implicitWidth + 74)
    implicitHeight: osdAdditionalText !== "" && showingProgress ? 62 : 44

    Kirigami.Icon { id: picture; x: 8; anchors.verticalCenter: parent.verticalCenter; width: 28; height: 28; source: root.icon; visible: valid }
    Body {
        id: words
        visible: text !== ""
        anchors { left: picture.right; leftMargin: 16; right: parent.right; rightMargin: 8 }
        y: root.showingProgress ? 6 : (parent.height - height) / 2
        text: (root.showingProgress ? root.osdAdditionalText : root.osdValue) ?? ""
        size: root.showingProgress ? 12 : 14
        color: root.showingProgress ? Theme.dim : Theme.text
    }
    DotBar {
        visible: root.showingProgress
        anchors { left: picture.right; leftMargin: 16; right: percent.left; rightMargin: 14 }
        y: root.osdAdditionalText !== "" ? 34 : (parent.height - height) / 2
        pitch: 11; dot: 5
        value: Math.min(1, root.share); color: root.share > 1 ? Theme.red : Theme.text; head: Theme.red
    }
    DotMatrix {
        id: percent
        visible: root.showingProgress
        anchors { right: parent.right; rightMargin: 8 }
        y: root.osdAdditionalText !== "" ? 32 : (parent.height - height) / 2
        text: Math.round(root.share * 100).toString().padStart(3, " "); pitch: 2.5
    }
}
