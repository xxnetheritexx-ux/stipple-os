import QtQuick

// A thin scroll indicator for any Flickable:  Bar { target: list }
Item {
    id: bar
    property Flickable target
    anchors { right: parent?.right; top: parent?.top; bottom: parent?.bottom }
    width: 12
    visible: target && target.contentHeight > target.height + 1
    Rectangle {
        anchors.right: parent.right
        anchors.rightMargin: 3
        width: area.containsMouse || area.pressed ? 6 : 3
        radius: width / 2
        color: area.pressed ? Theme.red : area.containsMouse ? Theme.dim : Theme.faint
        height: bar.target ? Math.max(28, bar.height * bar.target.height / Math.max(1, bar.target.contentHeight)) : 0
        y: bar.target ? (bar.height - height) * (bar.target.contentY - bar.target.originY) / Math.max(1, bar.target.contentHeight - bar.target.height) : 0
        Behavior on width { NumberAnimation { duration: Theme.quick } }
        MouseArea {
            id: area
            anchors { fill: parent; leftMargin: -8; rightMargin: -3 }
            hoverEnabled: true
            preventStealing: true
            property real grab
            onPressed: m => grab = m.y
            onPositionChanged: m => {
                if (!pressed) return
                const y = Math.max(0, Math.min(bar.height - parent.height, parent.y + m.y - grab))
                bar.target.contentY = bar.target.originY + y / Math.max(1, bar.height - parent.height) * (bar.target.contentHeight - bar.target.height)
            }
        }
    }
}
