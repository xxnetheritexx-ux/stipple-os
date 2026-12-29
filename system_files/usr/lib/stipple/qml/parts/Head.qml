import QtQuick
import os.stipple.kit

// Picture, name and small facts at the top of a page.
Item {
    id: head
    property string picture
    property string glyph: "package"
    property string name
    property var facts: []
    implicitWidth: 400
    implicitHeight: 84
    Picture { id: logo; size: 84; source: head.picture; glyph: head.glyph }
    Column {
        anchors { left: logo.right; leftMargin: 22; right: parent.right; verticalCenter: parent.verticalCenter }
        spacing: 8
        Body { width: parent.width; text: head.name; size: 24; font.weight: Font.DemiBold }
        Caps { width: parent.width; visible: text !== ""; text: head.facts.filter(t => t).join(" · ") }
    }
}
