import QtQuick
import os.stipple.kit
import "parts"

// What a double-click on a Windows file opens: a question, then a card while it starts, then what came of it.
QtObject {
    id: root

    property Window ask: Sheet {
        visible: s.phase === "ask"
        title: s.name
        label: s.label
        heading: s.name
        note: s.note
        picture: s.picture
        glyph: "windows"
        onDismissed: if (s.phase === "ask") app.leave()

        Repeater {
            model: s.notices
            Notice {
                required property var modelData
                width: parent.width
                tone: modelData.tone; title: modelData.title; text: modelData.text; action: modelData.action
                onActed: if (modelData.do === "other") app.other_version()
            }
        }
        Rectangle {
            width: parent.width
            height: checks.height + 20
            radius: Theme.radius
            color: s.infected ? "#26090b" : Theme.card
            border.width: s.infected ? 1 : 0
            border.color: Theme.red
            Column {
                id: checks
                x: 16; y: 10
                width: parent.width - 32
                Check { width: parent.width; mark: s.publisher.mark || "wait"; title: s.publisher.title || ""; note: s.publisher.text || "" }
                Check { width: parent.width; mark: s.virus.mark || "wait"; title: s.virus.title || ""; note: s.virus.text || "" }
            }
        }
        Column {
            width: parent.width
            visible: !s.infected
            Option {
                width: parent.width; visible: s.similar !== ""
                title: qsTr("Update %1").arg(s.similar); note: qsTr("Off: install it as a second, separate app")
                checked: s.update; onToggled: v => app.set("update", v)
            }
            Column {
                width: parent.width
                visible: s.similar === "" || !s.update
                Option {
                    width: parent.width
                    title: qsTr("Protection"); note: qsTr("Runs in a sandbox. It cannot see your files or change the system")
                    checked: s.protect; onToggled: v => app.set("protect", v)
                }
                Option {
                    width: parent.width; visible: s.protect
                    title: qsTr("May use my files"); note: qsTr("Documents, Downloads, Pictures, Music, Videos and the desktop")
                    checked: s.files; onToggled: v => app.set("files", v)
                }
                Option {
                    width: parent.width; visible: s.protect
                    title: qsTr("Internet")
                    checked: s.online; onToggled: v => app.set("online", v)
                }
                Option {
                    width: parent.width; visible: s.keeps
                    title: qsTr("Add to the Start menu"); note: s.keep ? "" : qsTr("Everything it saves is deleted when you close it")
                    checked: s.keep; onToggled: v => app.set("keep", v)
                }
            }
        }
        buttons: [
            Pill { text: qsTr("Cancel"); visible: !s.infected; onClicked: app.leave() },
            Pill { text: qsTr("Open anyway"); visible: s.infected; enabled: s.ready; onClicked: app.go() },
            Pill { text: qsTr("Move to trash"); visible: s.infected; kind: "red"; onClicked: app.throw_away() },
            Pill { text: s.ready ? s.go : qsTr("Checking"); visible: !s.infected; kind: "red"; enabled: s.ready; onClicked: app.go() }
        ]
    }

    property Window card: Launch {
        visible: s.phase === "run"
        name: s.name
        text: s.status
        note: s.amount
        picture: s.picture
        onHidden: app.hide()
    }

    property Window result: Sheet {
        readonly property bool good: s.phase === "done"
        visible: good || s.phase === "failed" || s.phase === "dead"
        title: s.title
        label: good ? qsTr("Installed") : qsTr("Windows app")
        heading: s.title
        picture: s.phase === "dead" ? "" : s.picture
        glyph: "windows"
        onDismissed: if (visible) app.done()

        Words { width: parent.width; text: s.text; size: 14; color: Theme.dim }
        buttons: [
            Pill { text: qsTr("Details"); visible: s.phase === "failed" && s.log !== ""; onClicked: app.show(s.log) },
            Pill { text: qsTr("Settings"); visible: s.phase === "failed" && s.again; onClicked: app.settings() },
            Pill { text: s.phase === "dead" ? qsTr("Close") : qsTr("Done"); onClicked: app.done() },
            Pill { text: s.phase === "dead" && s.notices.length ? s.notices[0].action : ""; visible: s.phase === "dead" && s.notices.length > 0; kind: "red"; onClicked: app.other_version() },
            Pill { text: qsTr("Try again"); visible: s.phase === "failed" && s.again; kind: "red"; onClicked: app.retry() },
            Pill { text: qsTr("Open"); visible: s.phase === "done"; kind: "red"; onClicked: app.play() }
        ]
    }
}
