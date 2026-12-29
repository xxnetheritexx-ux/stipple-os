import QtQuick
import QtQuick.Dialogs
import os.stipple.kit
import "parts"

// Paste a command on the right; the ones you kept are on the left.
Shelf {
    id: window
    readonly property bool any: s.text.trim() !== ""
    readonly property bool held: s.worst === "stop" && !s.sure
    title: qsTr("Command to App")
    label: "COMMANDS"; glyph: "terminal"
    items: s.apps; chosen: s.chosen
    filled: true
    addText: qsTr("New command")
    onPicked: slug => app.pick(slug)
    onAdd: { app.pick(""); box.input.forceActiveFocus() }
    Component.onCompleted: box.input.forceActiveFocus()

    FolderDialog { id: folders; title: qsTr("Choose where it runs"); onAccepted: app.set("folder", decodeURIComponent(selectedFolder.toString().replace("file://", ""))) }
    readonly property string typed: s.text                  // the page may change them too: a saved command, a guessed name
    readonly property string called: s.name
    onTypedChanged: if (box.text !== typed) box.text = typed
    onCalledChanged: if (title.text !== called) title.text = called

    Column {
        width: parent.width
        spacing: 12
        Item {
            width: parent.width; height: 28
            Body { anchors.verticalCenter: parent.verticalCenter; text: s.editing ? s.name : qsTr("Turn a command into an app"); size: 22; font.weight: Font.DemiBold; width: parent.width - 100 }
        }
        Field {
            id: box
            width: parent.width
            lines: Math.max(3, Math.min(9, Math.ceil(input.lineCount)))
            mono: true; size: 13
            placeholder: qsTr("Paste a terminal command")
            Component.onCompleted: text = s.text
            onEdited: app.set("text", text)
            Pill { anchors { right: parent.right; bottom: parent.bottom; margins: 10 } visible: !window.any; size: 12; text: qsTr("Paste"); glyph: "list"; onClicked: app.paste() }
        }
    }
    Notice { width: parent.width; visible: s.wrong !== ""; tone: "warn"; text: s.wrong }

    Column {
        width: parent.width
        visible: s.steps.length > 0
        spacing: 2
        Caps { text: qsTr("What it does"); bottomPadding: 6 }
        Repeater {
            model: s.steps
            Item {
                required property var modelData
                required property int index
                width: parent.width; height: 34
                Item { width: 24; height: parent.height; DotMatrix { anchors.centerIn: parent; glyph: modelData.glyph; pitch: 1.75; color: Theme.dim } }
                Body { x: 38; anchors.verticalCenter: parent.verticalCenter; width: parent.width - x; text: modelData.text }
            }
        }
    }
    Column {
        width: parent.width
        spacing: 10
        visible: s.risks.length > 0 || !!s.hint.title
        Repeater {
            model: s.risks
            Notice { required property var modelData; width: parent.width; tone: modelData.level === "stop" ? "bad" : "warn"; title: modelData.title; text: modelData.text }
        }
        Notice { width: parent.width; visible: !!s.hint.title; title: s.hint.title || ""; text: s.hint.text || ""; action: s.hint.action || ""; onActed: app.other_version() }
        Option { width: parent.width; visible: s.worst === "stop"; title: qsTr("I know what this does"); checked: s.sure; onToggled: v => app.set("sure", v) }
    }

    Grid {
        width: parent.width
        visible: window.any
        columns: 2
        columnSpacing: 30; rowSpacing: 22
        readonly property real half: 308
        readonly property real rest: width - columnSpacing - half
        Column {
            width: parent.half; spacing: 10
            Caps { text: qsTr("Runs in") }
            Flow {
                width: parent.width; spacing: 6
                Repeater {
                    model: [["", qsTr("Stipple")], ["ubuntu", "Ubuntu"], ["fedora", "Fedora"], ["arch", "Arch"]]
                    Pill { required property var modelData; size: 12; text: modelData[1]; kind: s.where === modelData[0] ? "paper" : "plain"; onClicked: app.set("where", modelData[0]) }
                }
            }
        }
        Column {
            width: parent.rest; spacing: 10
            Caps { text: qsTr("Shows") }
            Flow {
                width: parent.width; spacing: 8
                Repeater {
                    model: [["window", qsTr("Its output")], ["terminal", qsTr("A terminal")], ["nothing", qsTr("Nothing")]]
                    Pill { required property var modelData; size: 12; text: modelData[1]; kind: s.shows === modelData[0] ? "paper" : "plain"; onClicked: app.set("shows", modelData[0]) }
                }
            }
        }
        Column {
            width: parent.half; spacing: 10
            Caps { text: qsTr("Name") }
            Field { id: title; width: parent.width; size: 13; placeholder: qsTr("Name"); Component.onCompleted: text = s.name; onEdited: if (text !== s.name) app.set("name", text) }
        }
        Column {
            width: parent.rest; spacing: 10
            Caps { text: qsTr("Folder") }
            Pill { size: 13; glyph: "folder"; text: s.folder ? s.folder.split("/").pop() : qsTr("Home"); onClicked: folders.open() }
        }
    }
    Column {
        width: parent.width
        visible: window.any
        spacing: 10
        Caps { text: qsTr("Icon") }
        Flow {
            width: parent.width; spacing: 6
            Repeater {
                model: s.icons
                Card {
                    id: tile
                    required property string modelData
                    width: 40; height: 40; radius: 12
                    clickable: true
                    color: s.glyph === modelData ? Theme.paper : hovered ? Theme.cardHi : Theme.card
                    Accessible.name: modelData
                    onClicked: app.set("glyph", modelData)
                    DotMatrix { anchors.centerIn: parent; glyph: tile.modelData; pitch: 2; color: s.glyph === tile.modelData ? Theme.ink : Theme.text }
                }
            }
        }
        Row {
            spacing: 10
            Repeater {
                model: s.inks
                Rectangle {
                    required property string modelData
                    width: 24; height: 24; radius: 12
                    color: ({ white: "#ffffff", red: "#e01b24", amber: "#f2b84b", green: "#8fd19e", blue: "#7fb2f0" })[modelData]
                    border.width: s.ink === modelData ? 3 : 0; border.color: Theme.bg
                    Rectangle { anchors { fill: parent; margins: -3 } z: -1; radius: 15; color: s.ink === modelData ? Theme.text : "transparent" }
                    MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor; Accessible.role: Accessible.Button; Accessible.name: modelData; onClicked: app.set("ink", modelData) }
                }
            }
        }
        Option { width: parent.width; title: qsTr("Ask before it runs"); checked: s.ask; onToggled: v => app.set("ask", v) }
    }
    Away { width: parent.width; visible: s.editing; subject: s.chosen; warning: qsTr("This only removes the button. Files it made stay."); onConfirmed: app.remove(s.chosen) }

    barShown: any
    bar: [
        Pill { text: s.only ? qsTr("Install now") : qsTr("Run once"); glyph: "play"; kind: s.only ? "red" : "plain"; enabled: !window.held && s.wrong === ""; opacity: enabled ? 1 : 0.4; onClicked: app.run() },
        Pill { text: s.editing ? qsTr("Save") : qsTr("Make it an app"); glyph: s.editing ? "check" : "plus"; kind: s.only ? "plain" : "red"; enabled: !window.held && s.wrong === ""; opacity: enabled ? 1 : 0.4; onClicked: app.save() },
        Caps { visible: s.saved !== ""; anchors.verticalCenter: parent?.verticalCenter; text: s.saved; color: Theme.good }
    ]
}
