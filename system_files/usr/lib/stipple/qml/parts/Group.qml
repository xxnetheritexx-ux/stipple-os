import QtQuick
import os.stipple.kit

// A card with a small label and things below each other.
Rectangle {
    id: group
    property string label
    default property alias content: inside.data
    property alias spacing: inside.spacing
    implicitWidth: 300
    width: parent ? parent.width : implicitWidth
    height: inside.height + 44
    radius: Theme.radius; color: Theme.card
    Column {
        id: inside
        x: 24; y: 22; width: parent.width - 48
        spacing: 14
        Caps { visible: text !== ""; text: group.label }
    }
}
