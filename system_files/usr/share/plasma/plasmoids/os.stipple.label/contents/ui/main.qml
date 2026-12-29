import QtQuick
import org.kde.plasma.plasmoid
import org.kde.plasma.core as PlasmaCore
import os.stipple.kit

PlasmoidItem {
    id: root
    Plasmoid.backgroundHints: PlasmaCore.Types.NoBackground
    preferredRepresentation: fullRepresentation
    fullRepresentation: Item {
        implicitWidth: 180; implicitHeight: 60
        Column {
            spacing: 12
            DotMatrix { text: "STIPPLE"; pitch: 2.4; color: Theme.dim }
            Row {
                spacing: 12
                DotMatrix { text: "OS"; pitch: 2.4; color: Theme.dim }
                Rectangle {
                    y: 15
                    width: 16; height: 2.5; color: Theme.red
                    SequentialAnimation on opacity {
                        loops: Animation.Infinite
                        PropertyAction { value: 1 } PauseAnimation { duration: 700 }
                        PropertyAction { value: 0 } PauseAnimation { duration: 500 }
                    }
                }
            }
        }
    }
}
