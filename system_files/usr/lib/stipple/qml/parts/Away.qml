import QtQuick
import os.stipple.kit

// "Remove this app", with a second question before it happens.
Item {
    id: away
    property string subject                     // starts over when this changes
    property string text: qsTr("Remove this app")
    property string warning: qsTr("This deletes the app and everything saved in it.")
    property string glyph: "trash"
    property string yes: qsTr("Remove")
    property string no: qsTr("Keep it")
    property bool sure: false
    signal confirmed()
    onSubjectChanged: sure = false
    implicitWidth: 400
    implicitHeight: 60
    Rectangle { width: parent.width; height: 1; color: Theme.line }
    Body { visible: away.sure; anchors { left: parent.left; right: choice.left; rightMargin: 14; verticalCenter: choice.verticalCenter } text: away.warning; color: Theme.dim }
    Row {
        id: choice
        anchors { right: parent.right; bottom: parent.bottom }
        spacing: 10
        Pill { visible: away.sure; text: away.no; onClicked: away.sure = false }
        Pill { text: away.sure ? away.yes : away.text; glyph: away.glyph; kind: away.sure ? "red" : "plain"; onClicked: { if (away.sure) away.confirmed(); away.sure = !away.sure } }
    }
}
