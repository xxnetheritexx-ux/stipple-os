import QtQuick
import org.kde.plasma.private.volume as Vol
import os.stipple.kit
import ".."

Page {
    id: page
    title: "Sound"
    settingsModule: "kcm_pulseaudio"
    Vol.SinkModel { id: sinks }
    Vol.SinkInputModel { id: streams }
    Caps { x: 14; text: "Play through"; bottomPadding: 6 }
    Repeater {
        model: sinks
        Entry {
            required property var model
            readonly property var device: model.PulseObject
            width: parent.width
            title: device?.description ?? ""
            lit: device?.default ?? false
            onClicked: device.default = true
        }
    }
    Caps { x: 14; topPadding: 18; bottomPadding: 6; text: "Apps"; visible: apps.count > 0 }
    Repeater {
        id: apps
        model: Vol.PulseObjectFilterModel { filters: [{ role: "VirtualStream", value: false }]; sourceModel: streams }
        Item {
            id: app
            required property var model
            readonly property var stream: model.PulseObject
            width: parent.width; height: 50
            Body { x: 14; width: 140; anchors.verticalCenter: parent.verticalCenter; text: app.stream?.client?.name || app.stream?.name || "App" }
            DotSlider {
                anchors { left: parent.left; leftMargin: 164; right: quiet.left; rightMargin: 14; verticalCenter: parent.verticalCenter }
                value: (app.stream?.volume ?? 0) / Vol.PulseAudio.NormalVolume
                active: !app.stream?.muted
                onMoved: v => { app.stream.volume = Math.round(v * Vol.PulseAudio.NormalVolume); app.stream.muted = false }
            }
            RoundButton { id: quiet; anchors { right: parent.right; rightMargin: 8; verticalCenter: parent.verticalCenter } width: 34; height: 34; pitch: 1.5; glyph: app.stream?.muted ? "volume-off" : "volume"; label: "Mute"; onClicked: app.stream.muted = !app.stream.muted }
        }
    }
}
