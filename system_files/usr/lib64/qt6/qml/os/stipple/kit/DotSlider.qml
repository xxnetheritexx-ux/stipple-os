import QtQuick

// White line, red knob. value runs from 0 to 1.
Item {
    id: slider
    property real value: 0
    property bool active: true
    property real step: 0.05
    signal moved(real value)
    readonly property bool dragging: area.pressed

    implicitWidth: 200
    implicitHeight: 28
    activeFocusOnTab: true
    Accessible.role: Accessible.Slider
    Keys.onLeftPressed: moved(Math.max(0, value - step))
    Keys.onRightPressed: moved(Math.min(1, value + step))

    Rectangle {
        id: track
        anchors { left: parent.left; right: parent.right; verticalCenter: parent.verticalCenter }
        height: 6; radius: 3
        color: "#3a3a3d"
        Rectangle {
            width: Math.max(height, track.width * Math.min(1, slider.value))
            height: parent.height; radius: 3
            color: slider.active ? Theme.text : Theme.faint
        }
    }
    Rectangle {
        x: (slider.width - width) * Math.min(1, slider.value)
        anchors.verticalCenter: parent.verticalCenter
        width: area.pressed || area.containsMouse || slider.activeFocus ? 18 : 15
        height: width; radius: width / 2
        color: slider.active ? Theme.red : Theme.faint
        Behavior on width { NumberAnimation { duration: Theme.quick } }
    }
    MouseArea {
        id: area
        anchors.fill: parent
        hoverEnabled: true
        preventStealing: true
        cursorShape: Qt.PointingHandCursor
        function at(x) { return Math.max(0, Math.min(1, (x - 7) / (slider.width - 14))) }
        onPressed: m => slider.moved(at(m.x))
        onPositionChanged: m => { if (pressed) slider.moved(at(m.x)) }
        onWheel: w => slider.moved(Math.max(0, Math.min(1, slider.value + (w.angleDelta.y > 0 ? slider.step : -slider.step))))
    }
}
