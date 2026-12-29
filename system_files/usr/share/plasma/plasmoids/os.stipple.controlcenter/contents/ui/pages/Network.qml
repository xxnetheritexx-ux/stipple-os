import QtQuick
import org.kde.plasma.networkmanagement as PlasmaNM
import os.stipple.kit
import ".."

Page {
    id: page
    title: devices.wirelessDeviceAvailable ? "Wi-Fi" : "Network"
    switchable: devices.wirelessDeviceAvailable
    checked: enabledState.wirelessEnabled
    settingsModule: "kcm_networkmanagement"
    onToggled: c => handler.enableWireless(c)
    property string asking: ""                    // the network whose password box is open

    PlasmaNM.EnabledConnections { id: enabledState }
    PlasmaNM.AvailableDevices { id: devices }
    PlasmaNM.Handler { id: handler }
    PlasmaNM.NetworkModel { id: networks }
    PlasmaNM.AppletProxyModel { id: sorted; sourceModel: networks }
    Timer { interval: 12000; running: enabledState.wirelessEnabled && page.asking === ""; repeat: true; triggeredOnStart: true; onTriggered: handler.requestScan() }

    Repeater {
        id: list
        model: sorted
        Column {
            id: item
            required property var model
            readonly property string key: model.ItemUniqueName + model.SpecificPath
            readonly property bool wireless: model.Type === PlasmaNM.Enums.Wireless
            readonly property bool joined: model.ConnectionState === PlasmaNM.Enums.Activated
            readonly property bool busy: model.ConnectionState === PlasmaNM.Enums.Activating || model.ConnectionState === PlasmaNM.Enums.Deactivating
            readonly property bool open: wireless && model.SecurityType <= PlasmaNM.Enums.NoneSecurity
            readonly property bool needsPassword: !model.Uuid && wireless
                && [PlasmaNM.Enums.StaticWep, PlasmaNM.Enums.WpaPsk, PlasmaNM.Enums.Wpa2Psk, PlasmaNM.Enums.SAE].includes(model.SecurityType)
            width: parent.width
            function press() {
                if (joined || busy) handler.deactivateConnection(model.ConnectionPath, model.DevicePath)
                else if (needsPassword) page.asking = page.asking === key ? "" : key
                else if (model.Uuid) handler.activateConnection(model.ConnectionPath, model.DevicePath, model.SpecificPath)
                else handler.addAndActivateConnection(model.DevicePath, model.SpecificPath)
            }
            Entry {
                width: parent.width
                title: item.model.ItemUniqueName
                note: item.joined ? "Connected" : item.busy ? "Connecting" : item.model.Uuid ? "Saved" : item.open ? "Open, not protected" : ""
                lit: item.joined
                onClicked: item.press()
                DotMatrix { anchors.verticalCenter: parent?.verticalCenter; visible: item.wireless && !item.open; glyph: "lock"; pitch: 1.5; color: Theme.dim }
                DotBar { anchors.verticalCenter: parent?.verticalCenter; visible: item.wireless; width: 40; pitch: 9; dot: 5; value: Math.max(0.2, item.model.Signal / 100) }
            }
            Row {
                visible: page.asking === item.key
                height: visible ? 52 : 0
                x: 14; spacing: 8
                Field {
                    id: secret
                    anchors.verticalCenter: parent.verticalCenter
                    width: item.width - 172; secret: !peek.on; placeholder: "Password"
                    onVisibleChanged: if (visible) input.forceActiveFocus(); else { text = ""; peek.on = false }
                    onAccepted: join.clicked(null)
                }
                RoundButton { id: peek; anchors.verticalCenter: parent.verticalCenter; glyph: "eye"; label: "Show the password"; onClicked: { on = !on; secret.input.forceActiveFocus() } }
                Pill {
                    id: join
                    anchors.verticalCenter: parent.verticalCenter
                    text: "Join"; kind: "red"; enabled: secret.text.length >= 5
                    onClicked: { handler.addAndActivateConnection(item.model.DevicePath, item.model.SpecificPath, secret.text); secret.text = ""; page.asking = "" }
                }
            }
        }
    }
    Body { visible: list.count === 0; x: 14; topPadding: 20; text: !devices.wirelessDeviceAvailable ? "Nothing found. Is the network cable plugged in?" : enabledState.wirelessEnabled ? "Looking for networks" : "Wi-Fi is off"; color: Theme.dim }
}
