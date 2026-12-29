import QtQuick
import org.kde.plasma.plasmoid
import org.kde.plasma.core as PlasmaCore
import os.stipple.kit
import os.stipple.shell

PlasmoidItem {
    id: root
    Plasmoid.backgroundHints: PlasmaCore.Types.NoBackground
    preferredRepresentation: fullRepresentation
    fullRepresentation: Item {
        id: view
        implicitWidth: 300; implicitHeight: 350
        readonly property real d: Math.min(width, height - 56)
        readonly property int n: 25
        property int mode: 0                       // 0 load, 1 time, 2 dice, 3 counter
        property int count: 0
        property int face: 5
        property int second: 0
        readonly property real load: Vitals.hasBattery ? Vitals.battery01 : Vitals.cpu

        // what the disc shows: a set of lit cells, rebuilt when something changes
        readonly property var lit: {
            const on = {}, mid = (n - 1) / 2
            function put(text, row) {
                const rows = probe.spell(text), left = Math.round(mid - rows[0].length / 2 + 0.01)
                rows.forEach((r, y) => { for (let x = 0; x < r.length; x++) if (r[x] !== ".") on[(row + y) * n + left + x] = 1 })
            }
            function ring(share, steps) {
                for (let i = 0; i < Math.round(share * steps); i++) {
                    const a = i / steps * 2 * Math.PI
                    on[Math.round(mid - Math.cos(a) * 11) * n + Math.round(mid + Math.sin(a) * 11)] = i === Math.round(share * steps) - 1 ? 2 : 1
                }
            }
            if (mode === 0) { ring(load, 64); put(String(Math.round(load * 100)), 10) }
            else if (mode === 1) { ring((second + 1) / 60, 60); const t = Now.time.split(":"); put(t[0].padStart(2, "0"), 6); put(t[1], 14) }
            else if (mode === 2) {
                const spots = { 1: [4], 2: [0, 8], 3: [0, 4, 8], 4: [0, 2, 6, 8], 5: [0, 2, 4, 6, 8], 6: [0, 2, 3, 5, 6, 8] }[face]
                for (const s of spots) for (let y = 0; y < 3; y++) for (let x = 0; x < 3; x++)
                    if (!(x !== 1 && y !== 1)) on[(5 + Math.floor(s / 3) * 6 + y) * n + 5 + s % 3 * 6 + x] = face === 1 || s === 4 ? 2 : 1
            }
            else put(String(count), 10)
            return on
        }
        DotMatrix { id: probe; small: true; visible: false }
        Timer { interval: 1000; repeat: true; running: view.mode === 1; triggeredOnStart: true; onTriggered: view.second = new Date().getSeconds() }
        Timer { id: roll; property int left: 0; interval: 70; repeat: true; onTriggered: { view.face = 1 + Math.floor(Math.random() * 6); if (--left <= 0) stop() } }

        Rectangle {
            id: disc
            anchors.horizontalCenter: parent.horizontalCenter
            width: view.d; height: width; radius: width / 2
            color: "#d90b0b0d"
            border.width: 1; border.color: "#4a4a50"
            readonly property real pitch: width / (view.n + 1.6)
            Repeater {
                model: view.n * view.n
                Rectangle {
                    required property int index
                    readonly property real cx: index % view.n - (view.n - 1) / 2
                    readonly property real cy: Math.floor(index / view.n) - (view.n - 1) / 2
                    readonly property real far: Math.sqrt(cx * cx + cy * cy)
                    readonly property int state3: view.lit[index] || 0
                    visible: far < 12.4
                    width: disc.pitch * 0.62; height: width; radius: width / 2
                    x: disc.width / 2 + cx * disc.pitch - width / 2
                    y: disc.height / 2 + cy * disc.pitch - width / 2
                    color: state3 === 2 ? Theme.red : state3 ? Theme.text : far > 9.6 ? "#4b4b51" : "#2f2f34"
                }
            }
            MouseArea {
                anchors.fill: parent
                acceptedButtons: Qt.LeftButton | Qt.RightButton
                cursorShape: view.mode >= 2 ? Qt.PointingHandCursor : Qt.ArrowCursor
                onClicked: m => {
                    if (view.mode === 2) { roll.left = 9; roll.start() }
                    else if (view.mode === 3) view.count = m.button === Qt.RightButton ? 0 : (view.count + 1) % 10000
                }
            }
        }
        Row {
            anchors { horizontalCenter: parent.horizontalCenter; bottom: parent.bottom }
            spacing: 7
            Repeater {
                model: [Vitals.hasBattery ? "BAT" : "CPU", "TIME", "DICE", "+1"]
                Card {
                    id: pill
                    required property int index
                    required property string modelData
                    readonly property bool current: view.mode === index
                    width: 58; height: 32; radius: 16; clickable: true
                    base: Theme.cardHi
                    color: current ? Theme.red : hovered ? "#303035" : base
                    Accessible.name: modelData
                    onClicked: {
                        if (current && index === 3) view.count++
                        view.mode = index
                        if (index === 2) { roll.left = 9; roll.start() }
                    }
                    Caps { anchors.centerIn: parent; text: pill.modelData; size: 11; color: pill.current ? "#ffffff" : Theme.text }
                }
            }
        }
    }
}
