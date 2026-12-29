import QtQuick
import os.stipple.kit
import "parts"

// What a double-click on a Linux app file opens.
QtObject {
    property Window ask: Sheet {
        id: sheet
        visible: s.phase === "ask"
        title: s.name
        label: s.label; heading: s.name; note: s.note
        picture: s.picture
        glyph: ({ script: "terminal", entry: "arrow-out" })[s.kind] || "package"
        onDismissed: if (s.phase === "ask") app.leave()
        readonly property bool alarming: s.infected || s.notices.some(n => n.tone === "bad")

        Words { width: parent.width; visible: s.summary !== ""; text: s.summary; size: 13; color: Theme.dim }
        Rectangle {
            width: parent.width; height: line.implicitHeight + 24
            visible: s.command !== ""
            radius: 14; color: Theme.card
            Words { id: line; x: 16; y: 12; width: parent.width - 32; text: s.command; size: 12; font.family: Theme.mono; wrapMode: Text.WrapAnywhere; maximumLineCount: 6; elide: Text.ElideRight }
        }
        Repeater {
            model: s.notices
            Notice {
                required property var modelData
                width: parent.width
                tone: modelData.tone; title: modelData.title; text: modelData.text; action: modelData.action
                onActed: app.other_version()
            }
        }
        Rectangle {
            width: parent.width; height: checks.height + 20
            radius: Theme.radius
            color: s.infected ? "#26090b" : Theme.card
            border.width: s.infected ? 1 : 0; border.color: Theme.red
            Column {
                id: checks
                x: 16; y: 10
                width: parent.width - 32
                Check { width: parent.width; visible: s.origin !== ""; mark: "none"; title: qsTr("Downloaded from %1").arg(s.origin) }
                Check { width: parent.width; mark: s.virus.mark || "wait"; title: s.virus.title || ""; note: s.virus.text || "" }
            }
        }
        Column {
            width: parent.width
            visible: !s.infected && s.kind !== "deb" && s.kind !== "rpm" && s.kind !== "entry"
            Option {
                width: parent.width; title: qsTr("Protection")
                note: s.protect ? qsTr("Runs in a sandbox. It cannot see your files or change the system") : qsTr("Off: it may do everything that you can do")
                checked: s.protect; onToggled: v => app.set("protect", v)
            }
            Option { width: parent.width; visible: s.protect; title: qsTr("May use my files"); note: qsTr("Documents, Downloads, Pictures, Music, Videos and the desktop"); checked: s.files; onToggled: v => app.set("files", v) }
            Option { width: parent.width; visible: s.protect; title: qsTr("Internet"); checked: s.online; onToggled: v => app.set("online", v) }
        }
        buttons: [
            Pill { text: qsTr("Cancel"); visible: !s.infected; onClicked: app.leave() },
            Pill { text: qsTr("Read it"); visible: s.shows && s.kind === "script"; onClicked: app.read() },
            Pill { text: qsTr("Open anyway"); visible: s.infected; onClicked: app.once() },
            Pill { text: s.kind === "script" || s.kind === "elf" ? qsTr("Keep as app") : qsTr("Add to Start"); visible: !s.infected && s.runs && s.kind !== "appimage"; enabled: s.ready; onClicked: app.install() },
            Pill { text: qsTr("Just open"); visible: !s.infected && s.kind === "appimage"; enabled: s.ready; onClicked: app.once() },
            Pill { text: qsTr("Move to trash"); visible: s.infected; kind: "red"; onClicked: app.throw_away() },
            Pill { visible: !s.infected && s.runs && s.kind !== "appimage"; text: s.ready ? (sheet.alarming ? qsTr("Run anyway") : qsTr("Run")) : qsTr("Checking"); kind: sheet.alarming ? "plain" : "red"; enabled: s.ready; onClicked: app.once() },
            Pill { visible: !s.infected && (!s.runs || s.kind === "appimage"); text: !s.ready ? qsTr("Checking") : s.similar !== "" ? qsTr("Update") : qsTr("Install"); kind: "red"; enabled: s.ready; onClicked: app.install() }
        ]
    }

    property Window card: Launch {
        visible: s.phase === "run"
        name: s.name; text: s.status; note: s.amount
        picture: s.picture; glyph: "package"
        onHidden: app.set("phase", false)
    }

    property Window result: Sheet {
        readonly property bool good: s.phase === "done"
        visible: good || s.phase === "failed" || s.phase === "dead"
        title: s.title
        label: good ? qsTr("Installed") : qsTr("Linux app"); heading: s.title
        picture: s.phase === "dead" ? "" : s.picture
        onDismissed: if (visible) app.leave()

        Words { width: parent.width; text: s.text; size: 14; color: Theme.dim }
        buttons: [
            Pill { text: qsTr("Details"); visible: s.phase === "failed" && s.log !== ""; onClicked: app.show(s.log) },
            Pill { text: s.phase === "dead" || s.phase === "failed" ? qsTr("Close") : qsTr("Done"); onClicked: app.leave() },
            Pill { visible: s.phase === "dead" && s.notices.length > 0; text: s.notices.length ? s.notices[0].action : ""; kind: "red"; onClicked: app.other_version() },
            Pill { visible: s.phase === "done" && s.done !== ""; text: s.done; kind: "red"; onClicked: app.play() }
        ]
    }
}
