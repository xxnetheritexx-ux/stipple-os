import QtQuick
import os.stipple.kit
import "parts"

// A command at work.
QtObject {
    property Window ask: Sheet {
        visible: s.phase === "ask"
        title: s.name; label: qsTr("Command"); heading: qsTr("Run %1?").arg(s.name); picture: s.picture; glyph: "terminal"
        onDismissed: if (s.phase === "ask") app.quit()
        Rectangle {
            width: parent.width; height: line.implicitHeight + 24
            radius: 14; color: Theme.card
            Words { id: line; x: 16; y: 12; width: parent.width - 32; text: s.command; size: 12; font.family: Theme.mono; wrapMode: Text.WrapAnywhere; maximumLineCount: 8; elide: Text.ElideRight }
        }
        buttons: [
            Pill { text: qsTr("Cancel"); onClicked: app.quit() },
            Pill { text: qsTr("Run"); kind: "red"; onClicked: app.go() }
        ]
    }
    property Window window: Window {
        id: window
        readonly property bool busy: s.phase === "run"
        visible: (s.phase === "run" && !s.quiet) || s.phase === "done" || s.phase === "failed"
        width: 720; height: 480
        minimumWidth: 460; minimumHeight: 300
        title: s.name
        color: Theme.bg
        onClosing: app.leave()
        Shortcut { sequences: [StandardKey.Close, "Escape"]; onActivated: window.close() }

        Picture { id: logo; x: 26; y: 24; size: 48; source: s.picture; glyph: "terminal" }
        Column {
            anchors { left: logo.right; leftMargin: 18; right: spin.left; rightMargin: 14; verticalCenter: logo.verticalCenter }
            spacing: 6
            Body { width: parent.width; text: s.name; size: 18; font.weight: Font.DemiBold }
            Caps {
                width: parent.width
                text: [window.busy ? s.status : s.ended, s.place ? qsTr("in %1").arg(s.place) : "", s.amount].filter(t => t).join(" · ")
                color: window.busy ? Theme.dim : s.code ? Theme.redHi : Theme.good
            }
        }
        Spinner { id: spin; anchors { right: parent.right; rightMargin: 28; verticalCenter: logo.verticalCenter } size: 30; running: visible; visible: window.busy }

        Rectangle {
            anchors { left: parent.left; right: parent.right; top: logo.bottom; bottom: foot.top; margins: 20; topMargin: 22 }
            radius: Theme.radius; color: Theme.panel
            border.width: 1; border.color: Theme.line
            Flickable {
                id: flick
                property bool follow: true
                anchors { fill: parent; margins: 16 }
                contentHeight: text.height; contentWidth: width
                clip: true
                boundsBehavior: Flickable.StopAtBounds
                onContentHeightChanged: if (follow) contentY = Math.max(0, contentHeight - height)
                onMovementEnded: follow = contentY >= contentHeight - height - 20
                TextEdit {
                    id: text
                    width: flick.width
                    readOnly: true; selectByMouse: true
                    text: s.output
                    textFormat: TextEdit.PlainText
                    wrapMode: TextEdit.WrapAnywhere
                    color: Theme.text; selectionColor: Theme.red; selectedTextColor: Theme.text
                    font.family: Theme.mono; font.pixelSize: 12
                }
            }
            Bar { target: flick; visible: flick.contentHeight > flick.height + 1 }
            Body { anchors.centerIn: parent; visible: s.output === ""; text: window.busy ? qsTr("Nothing to read yet") : qsTr("It did not say anything"); color: Theme.faint }
        }
        Row {
            id: foot
            anchors { right: parent.right; bottom: parent.bottom; margins: 20 }
            spacing: 10
            Pill { text: qsTr("Copy"); visible: s.output !== ""; onClicked: app.copy(s.output) }
            Pill { text: qsTr("Stop"); visible: window.busy; onClicked: app.stop() }
            Pill { text: qsTr("Run again"); visible: !window.busy; onClicked: app.go() }
            Pill { text: qsTr("Done"); visible: !window.busy; kind: "red"; onClicked: app.leave() }
        }
    }
}
