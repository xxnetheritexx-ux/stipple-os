import QtQuick

Card {
    id: button
    property string glyph
    property real pitch: 2
    property string label                       // read out by screen readers
    property color tint: on ? Theme.ink : Theme.text
    property bool primary: false                // the red one

    clickable: true
    implicitWidth: 40
    implicitHeight: 40
    radius: width / 2
    base: primary ? (hovered ? Theme.redHi : Theme.red) : on ? Theme.paper : Theme.cardHi
    color: primary ? base : pressed ? Theme.cardPress : hovered ? "#323237" : base
    Accessible.name: label
    DotMatrix { anchors.centerIn: parent; glyph: button.glyph; pitch: button.pitch; color: button.tint }
}
