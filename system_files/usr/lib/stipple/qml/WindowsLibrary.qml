import QtQuick
import QtQuick.Dialogs
import os.stipple.kit
import "parts"

// All Windows apps, and the settings of the chosen one.
Shelf {
    id: window
    readonly property var d: s.details
    title: qsTr("Windows apps")
    label: "WINDOWS"; glyph: "windows"
    items: s.apps; chosen: s.chosen
    filled: items.length > 0 && !!d.slug
    addText: qsTr("Add a Windows app")
    emptyText: qsTr("Double-click any .exe or .msi file, or drop it here. Proton is set up for you, and each app gets its own space.")
    takesFiles: true
    onPicked: slug => app.select(slug)
    onAdd: picker.open()
    onDropped: address => app.add(address)

    FileDialog {
        id: picker
        title: qsTr("Choose a Windows program or installer")
        nameFilters: [qsTr("Windows programs (*.exe *.msi *.bat *.cmd *.EXE *.MSI)"), qsTr("All files (*)")]
        onAccepted: app.add(selectedFile.toString())
    }
    foot: Item {
        width: parent.width; height: 26
        Caps { anchors { left: parent.left; right: renew.left; rightMargin: 8; verticalCenter: parent.verticalCenter } text: s.busy ? s.busy + (s.amount ? " · " + s.amount : "") : s.proton || qsTr("Proton comes with the first app") }
        Spinner { anchors { right: parent.right; verticalCenter: parent.verticalCenter } size: 22; visible: s.busy !== "" }
        RoundButton { id: renew; anchors { right: parent.right; verticalCenter: parent.verticalCenter } implicitWidth: 26; implicitHeight: 26; pitch: 1.5; glyph: "update"; visible: s.busy === "" && s.proton !== ""; label: qsTr("Update Proton"); onClicked: app.update() }
    }

    Head { width: parent.width; picture: window.d.picture || ""; glyph: "windows"; name: window.d.name || ""; facts: [window.d.publisher, window.d.version ? qsTr("Version %1").arg(window.d.version) : "", window.d.size] }
    Row {
        spacing: 10
        Pill { text: qsTr("Open"); glyph: "play"; kind: "red"; onClicked: app.open(window.d.slug, "") }
        Pill { text: qsTr("Stop"); glyph: "cross"; visible: !!window.d.running; onClicked: app.stop(window.d.slug) }
        Pill { text: qsTr("Files"); glyph: "folder"; onClicked: app.folder(window.d.slug) }
        Pill { text: qsTr("Details"); glyph: "list"; onClicked: app.log(window.d.slug) }
    }
    Notice { width: parent.width; visible: s.problem !== ""; tone: "warn"; text: s.problem }
    Notice { width: parent.width; visible: !!window.d.running; text: qsTr("Changes count from the next start.") }

    Column {
        width: parent.width
        visible: (window.d.programs || []).length > 1
        spacing: 4
        Caps { text: qsTr("Also in this app") }
        Repeater {
            model: (window.d.programs || []).slice(1)
            Entry { required property var modelData; width: parent.width; glyph: "play"; title: modelData.name; onClicked: app.open(window.d.slug, modelData.ident) }
        }
    }
    Column {
        width: parent.width
        Caps { text: qsTr("Safety"); bottomPadding: 6 }
        Option { width: parent.width; title: qsTr("Protection"); note: qsTr("Runs in a sandbox. It cannot see your files or change the system"); checked: !!window.d.protected; onToggled: v => app.set(window.d.slug, "protected", v) }
        Option { width: parent.width; enabled: !!window.d.protected; title: qsTr("May use my files"); note: qsTr("Documents, Downloads, Pictures, Music, Videos and the desktop"); checked: !!window.d.files || !window.d.protected; onToggled: v => app.set(window.d.slug, "files", v) }
        Option { width: parent.width; enabled: !!window.d.protected; title: qsTr("Internet"); checked: !!window.d.online || !window.d.protected; onToggled: v => app.set(window.d.slug, "online", v) }
    }
    Column {
        width: parent.width
        Caps { text: qsTr("While it runs"); bottomPadding: 6 }
        Option { width: parent.width; title: qsTr("Show speed and temperatures"); note: qsTr("Frames per second, graphics card and processor along the top. Right Shift + F12 hides it"); checked: !!window.d.meter; onToggled: v => app.set(window.d.slug, "meter", v) }
    }
    Column {
        width: parent.width
        spacing: 4
        Caps { text: qsTr("If something does not work, add"); bottomPadding: 6 }
        Repeater {
            model: s.fixes
            Entry {
                id: fix
                required property var modelData
                readonly property bool has: (window.d.fixes || []).indexOf(modelData.verb) >= 0
                width: parent.width
                glyph: "wand"; title: modelData.name; note: modelData.note
                clickable: !has && s.busy === ""
                onClicked: app.fix(window.d.slug, modelData.verb)
                Caps { anchors.verticalCenter: parent?.verticalCenter; text: fix.has ? qsTr("Added") : ""; color: Theme.good }
                DotMatrix { anchors.verticalCenter: parent?.verticalCenter; visible: !fix.has; glyph: "plus"; pitch: 2; color: Theme.dim }
            }
        }
    }
    Away { width: parent.width; subject: window.d.slug || ""; onConfirmed: app.remove(window.d.slug) }
}
