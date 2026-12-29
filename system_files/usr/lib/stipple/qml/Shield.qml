import QtQuick
import QtQuick.Dialogs
import os.stipple.kit
import "parts"

// Everything about safety on one page. What needs doing is on top.
Window {
    id: window
    width: 820; height: 780
    minimumWidth: 680; minimumHeight: 480
    visible: true
    title: qsTr("Shield")
    color: Theme.bg
    readonly property bool busy: s.busy !== "" || s.scanning
    Shortcut { sequences: [StandardKey.Close, "Escape"]; onActivated: window.close() }
    FolderDialog { id: folders; title: qsTr("Choose a folder"); onAccepted: app.scan(selectedFolder.toString()) }

    DotMatrix { id: head; x: 40; y: 38; text: "SHIELD"; pitch: 5 }
    RoundButton { anchors { right: parent.right; rightMargin: 40; verticalCenter: head.verticalCenter } glyph: "update"; label: qsTr("Look again"); visible: !s.loading && !window.busy; onClicked: app.refresh() }
    Column {
        anchors.centerIn: parent
        visible: s.loading; spacing: 22
        Spinner { anchors.horizontalCenter: parent.horizontalCenter; size: 48 }
        Body { text: qsTr("Looking around"); color: Theme.dim }
    }

    Flickable {
        id: flick
        anchors { fill: parent; topMargin: 104 }
        contentHeight: page.height + 40
        clip: true
        boundsBehavior: Flickable.StopAtBounds
        visible: !s.loading
        Column {
            id: page
            x: 40; width: parent.width - 80
            spacing: 16

            // the answer first
            Rectangle {
                id: answer
                readonly property bool found: s.hits.length > 0
                readonly property int count: s.open + (found ? 1 : 0)
                readonly property bool good: count === 0
                readonly property color ink: good ? Theme.ink : Theme.text
                width: parent.width; height: 150
                radius: Theme.radius; color: good ? Theme.paper : Theme.card
                DotMatrix { id: badge; x: 30; anchors.verticalCenter: parent.verticalCenter; glyph: answer.good ? "shield-check" : "shield"; pitch: 6; color: answer.ink; accent: Theme.red }
                Column {
                    anchors { left: badge.right; leftMargin: 32; right: parent.right; rightMargin: 24; verticalCenter: parent.verticalCenter }
                    spacing: 14
                    DotMatrix { text: s.busy !== "" ? qsTr("One moment") : answer.good ? qsTr("All good") : answer.found ? qsTr("Virus found") : answer.count === 1 ? qsTr("1 thing to do") : qsTr("%1 things to do").arg(answer.count); pitch: 4; color: answer.ink }
                    Row {
                        spacing: 12
                        visible: s.busy !== ""
                        Spinner { size: 18; running: visible }
                        Body { anchors.verticalCenter: parent.verticalCenter; text: s.busy; color: answer.good ? Theme.inkDim : Theme.dim }
                    }
                    DotBar { visible: s.busy !== "" && s.share >= 0; width: Math.min(parent.width, 380); value: Math.max(0, s.share); color: answer.ink; unlit: answer.good ? Theme.inkOff : Theme.off }
                    Body { width: parent.width; visible: s.busy === ""; text: answer.good ? qsTr("Your computer looks after itself. You need to do nothing.") : answer.found ? qsTr("Delete it in the list below. Do not open it.") : qsTr("Start with the first one below."); color: answer.good ? Theme.inkDim : Theme.dim }
                }
                Rectangle { visible: !answer.good && s.busy === ""; anchors { right: parent.right; top: parent.top; margins: 24 } width: 8; height: 8; radius: 4; color: Theme.red }
            }
            Notice { width: parent.width; visible: s.wrong !== ""; tone: "warn"; text: s.wrong }

            Group {
                spacing: 4
                Repeater {
                    model: s.rows
                    Item {
                        id: row
                        required property var modelData
                        width: parent.width; height: Math.max(48, line.height + 6)
                        Check {
                            id: line
                            anchors { left: parent.left; right: go.visible ? go.left : parent.right; rightMargin: 18; verticalCenter: parent.verticalCenter }
                            mark: row.modelData.mark; title: row.modelData.title; note: row.modelData.note
                        }
                        Pill {
                            id: go
                            visible: row.modelData.action !== ""
                            anchors { right: parent.right; verticalCenter: parent.verticalCenter }
                            size: 12; text: row.modelData.action
                            kind: row.modelData.mark === "bad" ? "red" : "plain"
                            enabled: !window.busy; opacity: enabled ? 1 : 0.5
                            onClicked: app.act(row.modelData["do"])
                        }
                    }
                }
            }

            // look through files by hand
            Group {
                label: qsTr("Look for viruses")
                Words { width: parent.width; visible: !s.scanning && !s.scanned && s.hits.length === 0; color: Theme.dim; text: qsTr("Not sure about something you downloaded or got on a USB stick? Let Shield look through it.") }
                Row {
                    visible: !s.scanning; spacing: 10
                    Pill { text: qsTr("Downloads"); glyph: "download"; enabled: !window.busy; onClicked: app.scan("downloads") }
                    Pill { text: qsTr("All my files"); glyph: "user"; enabled: !window.busy; onClicked: app.scan("home") }
                    Pill { text: qsTr("Choose a folder"); glyph: "folder"; enabled: !window.busy; onClicked: folders.open() }
                }
                Column {
                    width: parent.width; spacing: 12
                    visible: s.scanning
                    Item {
                        width: parent.width; height: 40
                        Column {
                            anchors { left: parent.left; right: halt.left; rightMargin: 16; verticalCenter: parent.verticalCenter }
                            spacing: 5
                            Body { width: parent.width; text: s.where; font.weight: Font.DemiBold }
                            Caps { width: parent.width; text: s.done === 0 ? qsTr("Getting ready") : qsTr("%1 of %2").arg(s.done).arg(s.all) + " · " + s.at }
                        }
                        Pill { id: halt; anchors { right: parent.right; verticalCenter: parent.verticalCenter } text: qsTr("Stop"); onClicked: app.stop_scan() }
                    }
                    DotBar { width: parent.width; value: s.all > 0 ? s.done / s.all : 0; head: Theme.red }
                }
                Check { width: parent.width; visible: s.scanned && s.hits.length === 0; mark: "good"; title: qsTr("Nothing found"); note: s.all === 0 ? qsTr("There are no files in %1.").arg(s.where) : qsTr("%1, %2 files.").arg(s.where).arg(s.all) }
                Column {
                    width: parent.width; spacing: 6
                    visible: s.hits.length > 0
                    Repeater {
                        model: s.hits
                        Item {
                            id: hit
                            required property var modelData
                            required property int index
                            width: parent.width; height: Math.max(48, what.height + 6)
                            Check { id: what; anchors { left: parent.left; right: choice.left; rightMargin: 14; verticalCenter: parent.verticalCenter } mark: "bad"; title: hit.modelData.name; note: hit.modelData.threat }
                            Row {
                                id: choice
                                anchors { right: parent.right; verticalCenter: parent.verticalCenter }
                                spacing: 8
                                Pill { size: 12; text: qsTr("Show"); onClicked: app.folder_of(hit.index) }
                                Pill { size: 12; text: qsTr("Delete"); glyph: "trash"; kind: "red"; onClicked: app["delete"](hit.index) }
                            }
                        }
                    }
                }
            }

            Group {
                visible: s.network !== ""
                label: qsTr("Your network")
                Option {
                    width: parent.width; enabled: !window.busy
                    title: qsTr("“%1” is my home network").arg(s.network)
                    note: qsTr("Other devices in it can then join your games and see shared folders. Leave this off in cafés and hotels.")
                    checked: s.home; onToggled: c => app.set_home(c)
                }
            }

            Group {
                label: qsTr("More")
                Item {
                    width: parent.width; height: 46
                    Column {
                        anchors { left: parent.left; right: permissions.left; rightMargin: 14; verticalCenter: parent.verticalCenter }
                        spacing: 3
                        Body { width: parent.width; text: qsTr("What apps may do"); font.weight: Font.Medium }
                        Words { width: parent.width; size: 12; color: Theme.dim; text: qsTr("Camera, files and more, for apps from the App Store") }
                    }
                    Pill { id: permissions; anchors { right: parent.right; verticalCenter: parent.verticalCenter } size: 12; text: qsTr("Open"); onClicked: app.act("apps") }
                }
            }
            Away {
                width: parent.width
                visible: s.before !== "" && !s.back
                text: qsTr("Go back to the version before"); glyph: "undo"; yes: qsTr("Go back"); no: qsTr("Stay")
                warning: qsTr("%1. Your files and apps stay.").arg(s.before)
                enabled: !window.busy
                onConfirmed: app.go_back()
            }
        }
    }
    Bar { target: flick; visible: flick.visible && flick.contentHeight > flick.height + 1 }
}
