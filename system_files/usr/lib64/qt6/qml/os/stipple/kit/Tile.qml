import QtQuick

// The white-when-on switch tile. Click toggles it; the arrow opens its details.
Card {
    id: tile
    property string title
    property string note
    property bool arrow: true
    property bool busy: false
    signal toggled()
    signal opened()

    clickable: true
    implicitWidth: 180
    implicitHeight: 72
    radius: 18
    Accessible.name: title + ", " + note
    onClicked: toggled()

    Rectangle {
        id: lamp
        x: 16; y: 23
        width: 7; height: 7; radius: 3.5
        color: tile.on || tile.busy ? Theme.red : Theme.faint
        SequentialAnimation on opacity {
            running: tile.busy; loops: Animation.Infinite; alwaysRunToEnd: true
            NumberAnimation { to: 0.2; duration: 400 }
            NumberAnimation { to: 1; duration: 400 }
        }
    }
    Body {
        id: name
        anchors { left: lamp.right; leftMargin: 9; verticalCenter: lamp.verticalCenter; right: chevron.left; rightMargin: 4 }
        text: tile.title
        color: tile.on ? Theme.ink : Theme.text
        font.weight: Font.DemiBold
    }
    Caps {
        anchors { left: name.left; top: name.bottom; topMargin: 6; right: name.right }
        text: tile.note
        color: tile.on ? Theme.inkDim : Theme.dim
    }
    Item {
        id: chevron
        anchors { right: parent.right; top: parent.top; bottom: parent.bottom }
        width: tile.arrow ? 36 : 10
        visible: tile.arrow
        DotMatrix {
            anchors.centerIn: parent
            glyph: "chevron-right"
            pitch: 2
            color: tile.on ? Theme.ink : (area.containsMouse ? Theme.text : Theme.dim)
        }
        MouseArea {
            id: area
            anchors.fill: parent
            hoverEnabled: true
            cursorShape: Qt.PointingHandCursor
            onClicked: tile.opened()
        }
    }
}
