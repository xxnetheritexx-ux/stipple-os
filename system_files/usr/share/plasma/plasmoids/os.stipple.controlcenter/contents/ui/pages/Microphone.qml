import QtQuick
import org.kde.plasma.private.volume as Vol
import os.stipple.kit
import ".."

Page {
    id: page
    readonly property var source: Vol.PreferredDevice.source
    title: "Microphone"
    settingsModule: "kcm_pulseaudio"
    switchable: !!source
    checked: !!source && !source.muted
    onToggled: c => source.muted = !c
    Vol.SourceModel { id: sources }
    Item {
        width: parent.width; height: 54
        visible: !!page.source
        Body { x: 14; anchors.verticalCenter: parent.verticalCenter; text: "Level" }
        DotSlider {
            anchors { left: parent.left; leftMargin: 100; right: parent.right; rightMargin: 14; verticalCenter: parent.verticalCenter }
            value: (page.source?.volume ?? 0) / Vol.PulseAudio.NormalVolume; active: page.checked
            onMoved: v => page.source.volume = Math.round(v * Vol.PulseAudio.NormalVolume)
        }
    }
    Caps { x: 14; text: "Listen with"; bottomPadding: 6 }
    Repeater {
        model: Vol.PulseObjectFilterModel { filters: [{ role: "Description", value: desc => !desc.startsWith("Monitor of ") }]; sourceModel: sources }
        Entry {
            required property var model
            readonly property var device: model.PulseObject
            width: parent.width
            title: device?.description ?? ""
            lit: device?.default ?? false
            onClicked: device.default = true
        }
    }
}
