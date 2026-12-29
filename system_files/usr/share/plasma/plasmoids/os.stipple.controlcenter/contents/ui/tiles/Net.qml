import QtQuick
import org.kde.plasma.networkmanagement as PlasmaNM
import os.stipple.kit

Tile {
    readonly property bool wifi: devices.wirelessDeviceAvailable
    readonly property bool wired: /ethernet|wired/i.test(status.activeConnections) || (!wifi && status.connectivity === 4)
    readonly property string network: (status.activeConnections || "").split("\n")[0].replace(/^[^:]*:\s*/, "").replace(/^.*?(connected to|Connected to)\s*/i, "")

    PlasmaNM.EnabledConnections { id: enabledState }
    PlasmaNM.AvailableDevices { id: devices }
    PlasmaNM.NetworkStatus { id: status }
    PlasmaNM.Handler { id: handler }

    title: wifi ? "Wi-Fi" : "Network"
    on: wifi ? enabledState.wirelessEnabled : status.connectivity > 1
    note: !on ? "Off" : network || (wifi ? "On" : "Connected")
    onToggled: { if (wifi) handler.enableWireless(!enabledState.wirelessEnabled); else root.page = "Network" }
    onOpened: root.page = "Network"
}
