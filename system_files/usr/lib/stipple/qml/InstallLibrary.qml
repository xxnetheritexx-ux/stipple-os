import QtQuick
import QtQuick.Dialogs
import os.stipple.kit
import "parts"

// Linux apps that came from a file.
Shelf {
    id: window
    readonly property var d: s.details
    title: qsTr("Apps from files")
    label: "APPS"; glyph: "package"
    items: s.apps; chosen: s.chosen
    filled: items.length > 0 && !!d.slug
    addText: qsTr("Install from a file")
    emptyText: qsTr("Double-click an AppImage, .deb, .rpm or any other Linux program, or drop it here.")
    takesFiles: true
    onPicked: slug => app.select(slug)
    onAdd: picker.open()
    onDropped: address => app.add(address)

    FileDialog {
        id: picker
        title: qsTr("Choose a Linux app")
        nameFilters: [qsTr("Linux apps (*.AppImage *.appimage *.deb *.rpm *.run *.sh *.tar.gz *.tar.xz *.zip)"), qsTr("All files (*)")]
        onAccepted: app.add(selectedFile.toString())
    }
    foot: Repeater {
        model: s.boxes
        Item {
            required property var modelData
            width: parent.width; height: 26
            Caps { anchors.verticalCenter: parent.verticalCenter; text: s.busy.indexOf(modelData.name) >= 0 && s.amount ? s.busy + " · " + s.amount : qsTr("%1 box").arg(modelData.name) }
            Spinner { anchors { right: parent.right; verticalCenter: parent.verticalCenter } size: 22; visible: s.busy.indexOf(modelData.name) >= 0 }
            RoundButton { anchors { right: parent.right; verticalCenter: parent.verticalCenter } implicitWidth: 26; implicitHeight: 26; pitch: 1.5; glyph: "update"; visible: s.busy === ""; label: qsTr("Update %1").arg(modelData.name); onClicked: app.renew(modelData.key) }
        }
    }

    Head { width: parent.width; picture: window.d.picture || ""; name: window.d.name || ""; facts: [window.d.publisher, window.d.version ? qsTr("Version %1").arg(window.d.version) : ""] }
    Row {
        spacing: 10
        Pill { text: window.d.windowed ? qsTr("Open") : qsTr("Open a terminal"); glyph: "play"; kind: "red"; onClicked: app.open(window.d.slug) }
        Pill { text: qsTr("Files"); glyph: "folder"; visible: window.d.kind !== "package"; onClicked: app.folder(window.d.slug) }
    }
    Notice { width: parent.width; visible: s.problem !== ""; tone: "warn"; text: s.problem }
    Notice { width: parent.width; visible: s.busy !== ""; text: s.busy }
    Notice { width: parent.width; visible: !!window.d.system; text: qsTr("It lives in the small %1 next to your system. Your files are the same in there.").arg(window.d.system || "") + ((window.d.commands || []).length ? "\n" + qsTr("In a terminal, type: %1").arg(window.d.commands.join(", ")) : "") }
    Column {
        width: parent.width
        visible: window.d.kind !== "package"
        Caps { text: qsTr("Safety"); bottomPadding: 6 }
        Option { width: parent.width; title: qsTr("Protection"); note: qsTr("Runs in a sandbox. It cannot see your files or change the system"); checked: !!window.d.protected; onToggled: v => app.set(window.d.slug, "protected", v) }
        Option { width: parent.width; enabled: !!window.d.protected; title: qsTr("May use my files"); note: qsTr("Documents, Downloads, Pictures, Music, Videos and the desktop"); checked: !!window.d.files || !window.d.protected; onToggled: v => app.set(window.d.slug, "files", v) }
        Option { width: parent.width; enabled: !!window.d.protected; title: qsTr("Internet"); checked: !!window.d.online || !window.d.protected; onToggled: v => app.set(window.d.slug, "online", v) }
    }
    Away { width: parent.width; subject: window.d.slug || ""; warning: window.d.kind === "package" ? qsTr("This removes the app. Your own files stay.") : qsTr("This deletes the app and everything saved in it."); onConfirmed: app.remove(window.d.slug) }
}
