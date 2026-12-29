import QtQuick
import org.kde.plasma.private.brightnesscontrolplugin
import os.stipple.kit

// One slider per screen that can be dimmed. Many desktop monitors can, over the display cable.
Column {
    id: list
    readonly property bool ready: screens.count > 0
    spacing: 10
    ScreenBrightnessControl { id: control; isSilent: true }
    Repeater {
        id: screens
        model: control.displays
        Card {
            id: screen
            required property var model
            readonly property real level: model.maxBrightness > 0 ? model.brightness / model.maxBrightness : 0
            width: list.width; height: 54; radius: 18
            Body { x: 20; width: 96; anchors.verticalCenter: parent.verticalCenter; text: screens.count > 1 ? screen.model.label : "Brightness"; font.weight: Font.Medium }
            DotSlider {
                anchors { left: parent.left; leftMargin: 122; right: parent.right; rightMargin: 78; verticalCenter: parent.verticalCenter }
                value: screen.level
                Accessible.name: "Brightness"
                onMoved: v => control.setBrightness(screen.model.displayName, Math.max(1, Math.round(v * screen.model.maxBrightness)))
            }
            Caps { anchors { right: parent.right; rightMargin: 20; verticalCenter: parent.verticalCenter } text: Math.round(screen.level * 100) + "%"; color: Theme.text }
        }
    }
}
