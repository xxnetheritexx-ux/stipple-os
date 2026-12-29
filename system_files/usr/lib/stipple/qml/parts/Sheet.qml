import QtQuick
import os.stipple.kit

// A small window that asks one thing. Its height follows what is in it.
Window {
    id: sheet
    property string label                       // small line above the title
    property string heading
    property string note
    property string picture
    property string glyph: "package"
    property bool cancel: true                  // Escape closes it
    property alias buttons: foot.data
    default property alias content: body.data
    signal dismissed()

    readonly property int tall: Math.max(160, Math.min(Math.ceil(all.height) + 56, Screen.desktopAvailableHeight > 300 ? Screen.desktopAvailableHeight - 80 : 900))
    width: 500; minimumWidth: 500; maximumWidth: 500
    height: tall; minimumHeight: tall; maximumHeight: tall
    color: Theme.bg
    onClosing: dismissed()

    Shortcut { sequence: "Escape"; enabled: sheet.cancel; onActivated: sheet.close() }

    Flickable {
        id: flick
        anchors.fill: parent
        contentHeight: all.height + 56
        interactive: contentHeight > height + 1
        boundsBehavior: Flickable.StopAtBounds
        Column {
            id: all
            x: 30; y: 28
            width: sheet.width - 60
            spacing: 22

            Item {
                width: parent.width
                height: Math.max(logo.height, words.height)
                Picture { id: logo; source: sheet.picture; glyph: sheet.glyph; size: 68 }
                Column {
                    id: words
                    anchors { left: logo.right; leftMargin: 20; right: parent.right; verticalCenter: parent.verticalCenter }
                    spacing: 7
                    Caps { width: parent.width; visible: text !== ""; text: sheet.label; color: Theme.redHi }
                    Words { width: parent.width; text: sheet.heading; size: 21; lineHeight: 1.1; font.weight: Font.DemiBold; maximumLineCount: 3; elide: Text.ElideRight }
                    Caps { width: parent.width; visible: text !== ""; text: sheet.note }
                }
            }
            Column { id: body; width: parent.width; spacing: 14 }
            Item {
                width: parent.width
                height: foot.height
                Row { id: foot; anchors.right: parent.right; spacing: 10 }
            }
        }
    }
    Bar { target: flick }
}
