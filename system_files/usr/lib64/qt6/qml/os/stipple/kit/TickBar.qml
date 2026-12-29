import QtQuick

// Short upright ticks that fill up. value runs from 0 to 1.
Item {
    id: bar
    property real value: 0
    property int count: 12
    property color color: Theme.text
    property color unlit: Theme.off
    readonly property int lit: value > 0 ? Math.max(1, Math.round(Math.min(1, value) * count)) : 0
    readonly property real slot: width / count

    implicitWidth: 100
    implicitHeight: 13
    Repeater {
        model: bar.count
        Rectangle {
            required property int index
            x: Math.round(index * bar.slot)
            width: Math.max(2, Math.floor(bar.slot * 0.56)); height: bar.height
            radius: 1.5
            color: index < bar.lit ? bar.color : bar.unlit
        }
    }
}
