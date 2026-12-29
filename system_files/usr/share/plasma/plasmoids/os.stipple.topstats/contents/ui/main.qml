import QtQuick
import QtQuick.Layouts
import org.kde.plasma.plasmoid
import org.kde.plasma.core as PlasmaCore
import os.stipple.kit
import os.stipple.shell

PlasmoidItem {
    id: root
    preferredRepresentation: fullRepresentation
    toolTipMainText: "Open System Monitor"
    fullRepresentation: MouseArea {
        implicitWidth: row.implicitWidth + 16
        Layout.preferredWidth: implicitWidth
        Layout.minimumWidth: implicitWidth
        hoverEnabled: true
        cursorShape: Qt.PointingHandCursor
        onClicked: Run.start("plasma-systemmonitor")
        Row {
            id: row
            anchors.centerIn: parent
            spacing: 18
            Caps { text: "CPU " + Vitals.percent(Vitals.cpu); size: 11; color: Vitals.cpu > 0.9 ? Theme.redHi : parent.parent.containsMouse ? Theme.text : Theme.dim }
            Caps { text: "RAM " + Vitals.percent(Vitals.ram); size: 11; color: Vitals.ram > 0.9 ? Theme.redHi : parent.parent.containsMouse ? Theme.text : Theme.dim }
            Caps { visible: Vitals.hasGpu; text: "GPU " + Vitals.percent(Vitals.gpu); size: 11; color: parent.parent.containsMouse ? Theme.text : Theme.dim }
            Caps { visible: Vitals.hasBattery; text: "BAT " + Vitals.percent(Vitals.battery01); size: 11; color: Vitals.battery01 < 0.15 ? Theme.redHi : parent.parent.containsMouse ? Theme.text : Theme.dim }
        }
    }
}
