import QtQuick
import org.kde.bluezqt as BluezQt
import org.kde.plasma.private.bluetooth as PlasmaBt
import os.stipple.kit
import os.stipple.shell
import ".."

Page {
    id: page
    title: "Bluetooth"
    switchable: BluezQt.Manager.adapters.length > 0 || BluezQt.Manager.bluetoothBlocked
    checked: BluezQt.Manager.bluetoothOperational
    settingsModule: "kcm_bluetooth"
    onToggled: c => { BluezQt.Manager.bluetoothBlocked = !c; BluezQt.Manager.adapters.forEach(a => a.powered = c) }

    PlasmaBt.DevicesProxyModel { id: known; hideBlockedDevices: true; sourceModel: PlasmaBt.SharedDevicesStateProxyModel }
    Repeater {
        id: list
        model: page.checked ? known : null
        Entry {
            required property var model
            width: parent.width
            title: model.DeviceFullName
            lit: model.Connected
            note: model.Connecting ? "Connecting" : model.Disconnecting ? "Disconnecting" : model.ConnectionFailed ? "Could not connect"
                : model.Connected ? "Connected" + (model.Battery ? "  " + model.Battery.percentage + "%" : "") : "Saved"
            onClicked: {
                if (model.Connecting || model.Disconnecting) return
                if (model.Connected) PlasmaBt.SharedDevicesStateProxyModel.registerDisconnectingCallForDeviceUbi(model.Device.disconnectFromDevice(), model.Ubi)
                else PlasmaBt.SharedDevicesStateProxyModel.registerConnectingCallForDeviceUbi(model.Device.connectToDevice(), model.Ubi)
            }
        }
    }
    Body { visible: list.count === 0; x: 14; topPadding: 20; bottomPadding: 12; text: page.checked ? "No saved devices yet" : "Bluetooth is off"; color: Theme.dim }
    Item { width: 1; height: 8 }
    Pill { visible: page.checked; text: "Add a device"; glyph: "plus"; kind: "paper"; onClicked: { root.expanded = false; Run.start("bluedevil-wizard") } }
}
