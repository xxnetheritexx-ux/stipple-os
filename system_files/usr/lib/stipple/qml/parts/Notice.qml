import QtQuick
import os.stipple.kit

// Something worth reading before going on. tone: info, warn, bad
Rectangle {
    id: notice
    property string tone: "info"
    property string title
    property string text
    property string action
    signal acted()
    readonly property color ink: tone === "bad" ? Theme.redHi : tone === "warn" ? Theme.warn : Theme.text
    implicitWidth: 300
    implicitHeight: words.height + 28
    radius: 16
    color: tone === "bad" ? "#26090b" : Theme.card
    border.width: tone === "bad" ? 1 : 0
    border.color: Theme.red

    DotMatrix {
        x: 16; y: 16
        pitch: 2
        glyph: notice.tone === "info" ? "info" : "warning"
        color: notice.ink
    }
    Column {
        id: words
        x: 48; y: 14
        width: parent.width - x - 16
        spacing: 6
        Body { width: parent.width; visible: text !== ""; text: notice.title; font.weight: Font.DemiBold }
        Words { width: parent.width; visible: text !== ""; text: notice.text; size: 12; color: Theme.dim }
        Item { width: 1; height: 2; visible: notice.action !== "" }
        Pill { visible: notice.action !== ""; size: 12; text: notice.action; onClicked: notice.acted() }
    }
}
