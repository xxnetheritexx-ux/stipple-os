import QtQuick
import org.kde.plasma.private.batterymonitor
import os.stipple.kit

Tile {
    readonly property var order: ["power-saver", "balanced", "performance"].filter(p => profiles.profiles.indexOf(p) >= 0)
    PowerProfilesControl { id: profiles; isSilent: true }
    title: "Power profile"
    enabled: order.length > 0
    on: profiles.activeProfile === "performance"
    busy: false
    note: ({ "power-saver": "Saver", "balanced": "Balanced", "performance": "Performance" })[profiles.activeProfile] || "Automatic"
    onToggled: profiles.setProfile(order[(order.indexOf(profiles.activeProfile) + 1) % order.length])
    onOpened: root.page = "Profile"
}
