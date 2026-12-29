import QtQuick
import org.kde.plasma.private.batterymonitor
import os.stipple.kit
import ".."

Page {
    title: "Power"
    settingsModule: "kcm_powerdevilprofilesconfig"
    PowerProfilesControl { id: profiles; isSilent: true }
    Repeater {
        model: [
            { id: "performance", glyph: "bolt", name: "Performance", note: "Full speed, for games" },
            { id: "balanced", glyph: "balance", name: "Balanced", note: "Quiet until it is needed" },
            { id: "power-saver", glyph: "leaf", name: "Power saver", note: "Slower, cooler, less power" }
        ].filter(p => profiles.profiles.indexOf(p.id) >= 0)
        Entry {
            required property var modelData
            width: parent.width; height: 64
            glyph: modelData.glyph; title: modelData.name; note: modelData.note
            lit: profiles.activeProfile === modelData.id
            onClicked: profiles.setProfile(modelData.id)
        }
    }
}
