import QtQuick

// A ring of twelve dots with a red one running round.
Item {
    id: ring
    property real size: 44
    property bool running: true
    property int phase: 0
    implicitWidth: size
    implicitHeight: size
    Timer { interval: 90; repeat: true; running: ring.running && ring.visible; onTriggered: ring.phase = (ring.phase + 1) % 12 }
    Repeater {
        model: 12
        Rectangle {
            required property int index
            readonly property int age: (ring.phase - index + 12) % 12
            width: ring.size * 0.11; height: width; radius: width / 2
            x: ring.size / 2 - width / 2 + Math.sin(index * Math.PI / 6) * ring.size * 0.42
            y: ring.size / 2 - width / 2 - Math.cos(index * Math.PI / 6) * ring.size * 0.42
            color: !ring.running ? Theme.off : age === 0 ? Theme.red : Theme.text
            opacity: !ring.running || age === 0 ? 1 : Math.max(0.12, 1 - age / 9)
        }
    }
}
