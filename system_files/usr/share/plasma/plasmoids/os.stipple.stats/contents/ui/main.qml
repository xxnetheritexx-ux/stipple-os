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
        id: row
        readonly property real u: Math.min(width / 432, height / 137)
        readonly property real gap: 15 * u
        implicitWidth: 432; implicitHeight: 137
        Repeater {
            model: 3
            Card {
                id: tile
                required property int index
                readonly property var stat: index === 1 ? { name: "CPU", value: Vitals.cpu }
                    : index === 2 ? { name: "RAM", value: Vitals.ram }
                    : Vitals.hasBattery ? { name: "BATT", value: Vitals.battery01, low: Vitals.battery01 < 0.25 && !Vitals.charging }
                    : { name: "GPU", value: Vitals.gpu, none: !Vitals.hasGpu }
                x: index * (width + row.gap)
                width: (row.width - 2 * row.gap) / 3
                height: 137 * row.u
                radius: 24 * row.u
                on: index === 0
                clickable: true
                Accessible.name: stat.name + " " + Vitals.percent(stat.value)
                onClicked: Run.start("plasma-systemmonitor")
                Caps { x: 18 * row.u; y: 20 * row.u; text: tile.stat.name; size: 14 * row.u; color: tile.on ? Theme.ink : Theme.text }
                Body {
                    x: 18 * row.u; y: 43 * row.u
                    text: tile.stat.none ? "–" : Vitals.percent(tile.stat.value)
                    size: 31 * row.u; font.weight: Font.Medium; color: tile.on ? Theme.ink : Theme.text
                }
                TickBar {
                    anchors { left: parent.left; right: parent.right; bottom: parent.bottom; margins: 18 * row.u; bottomMargin: 22 * row.u }
                    height: 13 * row.u
                    value: tile.stat.value
                    color: tile.on ? (tile.stat.low || !Vitals.hasBattery ? Theme.red : Theme.ink) : tile.stat.value > 0.9 ? Theme.red : Theme.text
                    unlit: tile.on ? Theme.inkOff : "#3a3a3e"
                }
            }
        }
    }
}
