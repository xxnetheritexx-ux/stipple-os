import QtQuick

// A row of dots that fills up. value runs from 0 to 1.
Item {
    id: bar
    property real value: 0
    property real pitch: 9
    property real dot: 4
    property color color: Theme.text
    property color unlit: Theme.off
    property color head: color                      // colour of the last lit dot
    readonly property int count: Math.max(1, Math.floor((width - dot) / pitch) + 1)
    readonly property int lit: value > 0 ? Math.max(1, Math.round(Math.min(1, value) * count)) : 0

    implicitWidth: 200
    implicitHeight: dot
    Repeater {
        model: bar.count
        Rectangle {
            required property int index
            x: index * bar.pitch
            anchors.verticalCenter: parent.verticalCenter
            width: bar.dot; height: width; radius: width / 2
            color: index >= bar.lit ? bar.unlit : index === bar.lit - 1 ? bar.head : bar.color
        }
    }
}
