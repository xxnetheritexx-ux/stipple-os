import QtQuick
import os.stipple.kit

// A window with a list on the left and the chosen thing on the right.
Window {
    id: shelf
    property string label                       // large dot text above the list
    property string glyph: "package"
    property var items: []                      // {slug, name, note, picture, glyph, running}
    property string chosen
    property string addText
    property string addGlyph: "plus"
    property string emptyText                   // shown while there is nothing in the list
    property bool filled: items.length > 0      // is there something to show on the right?
    property bool takesFiles: false
    default property alias content: page.data
    property alias foot: feet.data
    property alias flick: flick
    property alias bar: tail.data               // buttons that stay at the bottom while the page scrolls
    property bool barShown: tail.children.length > 0
    signal picked(string slug)
    signal add()
    signal dropped(string address)

    width: 980; height: 680
    minimumWidth: 760; minimumHeight: 480
    visible: true
    color: Theme.bg

    DropArea {
        id: drop
        anchors.fill: parent
        enabled: shelf.takesFiles
        z: 9
        onDropped: e => { for (const u of e.urls) shelf.dropped(u.toString()) }
        Rectangle {
            anchors { fill: parent; margins: 14 }
            visible: drop.containsDrag
            radius: 26; color: "#e6000000"; border.width: 2; border.color: Theme.red
            DotMatrix { anchors.centerIn: parent; text: qsTr("Drop it"); pitch: 6 }
        }
    }

    Item {
        id: side
        width: 300; height: parent.height
        DotMatrix { x: 26; y: 30; text: shelf.label; pitch: shelf.label.length > 9 ? 3 : 4 }
        ListView {
            id: list
            anchors { left: parent.left; right: parent.right; top: parent.top; bottom: under.top; topMargin: 84; leftMargin: 14; rightMargin: 14; bottomMargin: 10 }
            model: shelf.items
            spacing: 2
            clip: true
            boundsBehavior: Flickable.StopAtBounds
            delegate: Entry {
                required property var modelData
                width: ListView.view.width
                title: modelData.name
                note: modelData.running ? qsTr("Running") : modelData.note || ""
                picture: modelData.picture || ""; glyph: modelData.picture ? "" : modelData.glyph || shelf.glyph
                lit: modelData.slug === shelf.chosen
                onClicked: shelf.picked(modelData.slug)
            }
            Bar { target: list }
        }
        Column {
            id: under
            anchors { left: parent.left; right: parent.right; bottom: parent.bottom; margins: 24 }
            spacing: 14
            Pill { width: parent.width; visible: shelf.addText !== ""; glyph: shelf.addGlyph; text: shelf.addText; kind: "red"; onClicked: shelf.add() }
            Column { id: feet; width: parent.width; spacing: 10 }
        }
        Rectangle { anchors { right: parent.right; top: parent.top; bottom: parent.bottom } width: 1; color: Theme.line }
    }

    Column {
        visible: !shelf.filled
        anchors { centerIn: parent; horizontalCenterOffset: side.width / 2 }
        width: 380
        spacing: 22
        DotMatrix { anchors.horizontalCenter: parent.horizontalCenter; glyph: shelf.glyph; pitch: 9; color: Theme.faint }
        Words { width: parent.width; horizontalAlignment: Text.AlignHCenter; size: 14; color: Theme.dim; text: shelf.emptyText }
    }

    Flickable {
        id: flick
        visible: shelf.filled
        anchors { left: side.right; right: parent.right; top: parent.top; bottom: strip.top }
        contentHeight: page.height + 60
        boundsBehavior: Flickable.StopAtBounds
        clip: true
        Column {
            id: page
            x: 34; y: 30
            width: Math.min(flick.width - 68, 640)
            spacing: 26
        }
    }
    Item {
        id: strip
        readonly property bool used: shelf.barShown && shelf.filled
        anchors { left: side.right; right: parent.right; bottom: parent.bottom }
        height: used ? tail.implicitHeight + 36 : 0
        visible: used
        Rectangle { width: parent.width; height: 1; color: Theme.line }
        Row { id: tail; x: 34; anchors.verticalCenter: parent.verticalCenter; spacing: 10 }
    }
    Bar { target: flick; visible: flick.visible && flick.contentHeight > flick.height + 1 }
}
