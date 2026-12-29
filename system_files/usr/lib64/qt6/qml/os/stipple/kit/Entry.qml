import QtQuick

// One line in a list: lamp, dot glyph or picture, title, note, and anything you put inside goes to the right.
Card {
    id: entry
    property string title
    property string note
    property string glyph
    property string picture                     // a file path
    property bool lit: false                    // red lamp: this one is in use
    property bool lamp: true
    default property alias extra: tail.data

    clickable: true
    implicitWidth: 300
    implicitHeight: note === "" ? 44 : 54
    radius: 14
    base: "transparent"
    color: pressed ? Theme.cardPress : hovered || activeFocus ? Theme.cardHi : lit ? Theme.card : "transparent"
    Accessible.name: title + (note ? ", " + note : "")

    Item {
        id: mark
        x: 14
        anchors.verticalCenter: parent.verticalCenter
        width: entry.picture ? 28 : entry.glyph ? 22 : entry.lamp ? 7 : 0
        height: 28
        Image { anchors.fill: parent; visible: entry.picture !== ""; source: entry.picture ? "file://" + encodeURI(entry.picture).replace(/#/g, "%23") : ""; sourceSize: Qt.size(56, 56); fillMode: Image.PreserveAspectFit; asynchronous: true; cache: false }
        Rectangle { visible: !entry.glyph && !entry.picture && entry.lamp; anchors.centerIn: parent; width: 7; height: 7; radius: 3.5; color: entry.lit ? Theme.red : Theme.faint }
        DotMatrix { visible: entry.glyph !== "" && entry.picture === ""; anchors.centerIn: parent; glyph: entry.glyph; pitch: 2; color: entry.lit ? Theme.redHi : Theme.text }
    }
    Column {
        anchors { left: mark.right; leftMargin: mark.width ? 12 : 0; right: tail.left; rightMargin: 10; verticalCenter: parent.verticalCenter }
        spacing: 4
        Body { width: parent.width; text: entry.title; font.weight: entry.lit ? Font.DemiBold : Font.Medium }
        Caps { width: parent.width; visible: entry.note !== ""; text: entry.note }
    }
    Row {
        id: tail
        anchors { right: parent.right; rightMargin: 12; verticalCenter: parent.verticalCenter }
        spacing: 8
    }
}
