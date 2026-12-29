import QtQuick
import os.stipple.kit

// One result: a lamp, what was looked at, and what came out. mark: wait, good, warn, bad, none
Item {
    id: check
    property string mark: "wait"
    property string title
    property string note
    implicitWidth: 300
    implicitHeight: Math.max(36, words.height + 14)

    Item {
        width: 22; height: 22
        y: 7
        Spinner { anchors.centerIn: parent; size: 20; visible: check.mark === "wait" }
        DotMatrix {
            anchors.centerIn: parent
            visible: check.mark !== "wait"
            pitch: 2
            glyph: ({ good: "check", bad: "cross", warn: "warning", none: "minus" })[check.mark] || ""
            color: ({ good: Theme.good, bad: Theme.redHi, warn: Theme.warn, none: Theme.faint })[check.mark] || Theme.text
        }
    }
    Column {
        id: words
        x: 36; y: 7
        width: parent.width - x
        spacing: 4
        Body { width: parent.width; text: check.title; font.weight: Font.Medium }
        Words { width: parent.width; visible: check.note !== ""; text: check.note; size: 12; color: Theme.dim }
    }
}
