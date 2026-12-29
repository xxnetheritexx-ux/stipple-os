import QtQuick

// A text button. kind: "plain", "paper" (white) or "red".
Card {
    id: pill
    property string text
    property string glyph
    property string kind: "plain"
    property real size: 13
    readonly property color ink: kind === "paper" ? Theme.ink : Theme.text

    clickable: true
    implicitWidth: Math.ceil((glyph ? icon.width : 0) + (glyph && text ? row.spacing : 0) + (text ? label.implicitWidth : 0) + size * 2.6)
    implicitHeight: Math.round(size * 2.9)
    radius: height / 2
    base: kind === "red" ? Theme.red : kind === "paper" ? Theme.paper : Theme.cardHi
    color: kind === "red" ? (hovered || activeFocus ? Theme.redHi : base)
         : kind === "paper" ? (hovered || activeFocus ? Theme.paperHi : base)
         : pressed ? Theme.cardPress : hovered || activeFocus ? "#303035" : base
    border.color: kind === "plain" ? Theme.red : Theme.text
    Accessible.name: text

    Row {
        id: row
        anchors.centerIn: parent
        spacing: pill.size * 0.65
        DotMatrix {
            id: icon
            anchors.verticalCenter: parent.verticalCenter
            visible: pill.glyph !== ""
            glyph: pill.glyph; pitch: Math.max(1.5, pill.size / 8); color: pill.ink
        }
        Body {
            id: label
            anchors.verticalCenter: parent.verticalCenter
            width: Math.min(Math.ceil(implicitWidth), Math.max(0, pill.width - pill.size * 1.6 - (pill.glyph ? icon.width + row.spacing : 0)))
            visible: pill.text !== ""
            text: pill.text; size: pill.size; color: pill.ink; font.weight: Font.DemiBold
        }
    }
}
