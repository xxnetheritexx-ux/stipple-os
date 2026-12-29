import QtQuick
import org.kde.plasma.private.sessions as Sessions
import os.stipple.kit
import os.stipple.shell

Column {
    id: panel
    spacing: 10

    Sessions.SessionManagement { id: session }

    // clock, date, battery or uptime
    Item {
        width: parent.width; height: 58
        Row {
            id: face
            anchors { left: parent.left; leftMargin: 6; verticalCenter: parent.verticalCenter }
            spacing: 5
            readonly property string digits: Now.time.padStart(5, " ")
            Repeater {
                model: 5
                DotMatrix {
                    required property int index
                    readonly property string c: face.digits[index]
                    rows: c === ":" ? [".", ".", "r", ".", "r", ".", "."] : c === " " ? Array(7).fill(".....") : spell(c)
                    pitch: 6.5; unlit: c === ":" ? "transparent" : Theme.off
                }
            }
        }
        Column {
            anchors { right: parent.right; rightMargin: 6; verticalCenter: parent.verticalCenter }
            spacing: 7
            Body { anchors.right: parent.right; text: Qt.locale().toString(Now.date, "dddd, d MMMM"); size: 15; font.weight: Font.Medium }
            Caps {
                anchors.right: parent.right
                text: Vitals.hasBattery ? (Vitals.charging ? "Charging  " : "Battery  ") + Vitals.percent(Vitals.battery01)
                    : "Up  " + Math.floor(Vitals.uptime / 3600) + "h " + Math.floor(Vitals.uptime % 3600 / 60) + "m"
            }
        }
    }

    Grid {
        width: parent.width
        columns: 3; spacing: 10
        Repeater {
            model: ["Net", "Blue", "Profile", "Sound", "Mic", "Night"]
            Loader {
                required property string modelData
                width: (panel.width - 20) / 3; height: 76
                source: "tiles/" + modelData + ".qml"
                visible: status === Loader.Ready
            }
        }
    }

    Loader { width: parent.width; source: "tiles/Volume.qml"; visible: status === Loader.Ready && item.ready; height: visible ? 54 : 0 }
    Loader { width: parent.width; source: "tiles/Brightness.qml"; visible: status === Loader.Ready && item.ready; height: visible ? item.implicitHeight : 0 }

    Card {
        width: parent.width; height: 76; radius: 18
        visible: Media.active
        Column {
            anchors { left: parent.left; leftMargin: 20; right: keys.left; rightMargin: 16; verticalCenter: parent.verticalCenter }
            spacing: 6
            Body { width: parent.width; text: Media.title; size: 14; font.weight: Font.DemiBold }
            Caps { width: parent.width; text: Media.artist || Media.app }
        }
        Row {
            id: keys
            anchors { right: parent.right; rightMargin: 16; verticalCenter: parent.verticalCenter }
            spacing: 8
            RoundButton { glyph: "prev"; label: "Previous"; enabled: Media.canPrevious; onClicked: Media.previous() }
            RoundButton { glyph: Media.playing ? "pause" : "play"; label: Media.playing ? "Pause" : "Play"; onClicked: Media.toggle() }
            RoundButton { glyph: "next"; label: "Next"; enabled: Media.canNext; onClicked: Media.next() }
        }
    }

    Card {
        width: parent.width; height: meters.height + 34; radius: 18
        Column {
            id: meters
            anchors { left: parent.left; right: parent.right; margins: 20; verticalCenter: parent.verticalCenter }
            spacing: 13
            Repeater {
                model: ["CPU", "RAM"].concat(Vitals.hasGpu ? ["GPU"] : [], Vitals.hasBattery ? ["BAT"] : [])
                Item {
                    id: meter
                    required property string modelData
                    readonly property real value: modelData === "CPU" ? Vitals.cpu : modelData === "RAM" ? Vitals.ram : modelData === "GPU" ? Vitals.gpu : Vitals.battery01
                    width: meters.width; height: 13
                    Caps { anchors.verticalCenter: parent.verticalCenter; text: meter.modelData }
                    DotBar { x: 54; width: parent.width - 116; anchors.verticalCenter: parent.verticalCenter; value: meter.value; pitch: 10; dot: 4.5; unlit: "#48484d"; color: meter.value > 0.9 && meter.modelData !== "BAT" ? Theme.red : Theme.text }
                    Caps { anchors { right: parent.right; verticalCenter: parent.verticalCenter } text: Vitals.percent(meter.value); color: Theme.text }
                }
            }
        }
    }

    Row {
        spacing: 10
        Repeater {
            model: [
                { name: "Shut Down", glyph: "power", go: () => session.requestShutdown() },
                { name: "Restart", glyph: "restart", go: () => session.requestReboot() },
                { name: "Sleep", glyph: "moon", go: () => session.suspend() },
                { name: "Log Out", glyph: "logout", go: () => session.requestLogout() }
            ]
            Card {
                id: act
                required property var modelData
                required property int index
                width: (panel.width - 30) / 4; height: 76; radius: 18; clickable: true
                Accessible.name: modelData.name
                onClicked: { root.expanded = false; modelData.go() }
                DotMatrix { anchors { horizontalCenter: parent.horizontalCenter; top: parent.top; topMargin: 15 } glyph: act.modelData.glyph; pitch: 2.5; color: act.index === 0 ? Theme.red : Theme.text }
                Body { anchors { horizontalCenter: parent.horizontalCenter; bottom: parent.bottom; bottomMargin: 13 } text: act.modelData.name; size: 12; font.weight: Font.DemiBold }
            }
        }
    }

    Row {
        spacing: 10
        Repeater {
            model: [
                { name: "System Settings", run: "systemsettings" },
                { name: "Security", run: "stipple shield" },
                { name: "Game Mode", run: "stipple arcade" }
            ]
            Card {
                id: link
                required property var modelData
                width: (panel.width - 20) / 3; height: 44; radius: 16; clickable: true
                Accessible.name: modelData.name
                onClicked: { root.expanded = false; Run.start(modelData.run) }
                Row {
                    anchors.centerIn: parent
                    spacing: 10
                    Body { text: link.modelData.name; font.weight: Font.Medium }
                    DotMatrix { anchors.verticalCenter: parent.verticalCenter; glyph: "arrow-out"; pitch: 1.5; color: Theme.dim }
                }
            }
        }
    }
}
