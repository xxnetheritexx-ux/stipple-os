import QtQuick
import os.stipple.kit

// A setting with a switch.
Item {
    id: option
    property string title
    property string note
    property bool checked: false
    signal toggled(bool checked)
    implicitWidth: 300
    implicitHeight: Math.max(48, words.height + 16)
    opacity: enabled ? 1 : 0.45

    Column {
        id: words
        anchors { left: parent.left; right: button.left; rightMargin: 18; verticalCenter: parent.verticalCenter }
        spacing: 3
        Body { width: parent.width; text: option.title; font.weight: Font.Medium }
        Words { width: parent.width; visible: option.note !== ""; text: option.note; size: 12; color: Theme.dim }
    }
    Toggle {
        id: button
        anchors { right: parent.right; verticalCenter: parent.verticalCenter }
        label: option.title
        checked: option.checked
        onToggled: c => option.toggled(c)
    }
}
