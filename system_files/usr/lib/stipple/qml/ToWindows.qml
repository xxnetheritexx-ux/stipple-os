import QtQuick
import os.stipple.kit
import "parts"

// "Restart into Windows?", for the Start menu and other apps
Sheet {
    id: sheet
    visible: true
    title: qsTr("Restart into Windows")
    label: qsTr("Dual Boot")
    heading: qsTr("Restart into Windows?")
    glyph: "windows"
    onDismissed: app.quit()
    Words { width: parent.width; color: Theme.dim; text: qsTr("Open apps ask you about unsaved work first. When you restart from Windows, you get to choose again.") }
    Notice { width: parent.width; visible: s.wrong !== ""; tone: "warn"; text: s.wrong }
    buttons: [
        Row { visible: s.busy !== ""; height: 38; spacing: 12; Spinner { anchors.verticalCenter: parent.verticalCenter; size: 18; running: parent.visible }
              Body { anchors.verticalCenter: parent.verticalCenter; text: s.busy; color: Theme.dim } },
        Pill { visible: s.busy === ""; text: qsTr("Cancel"); onClicked: sheet.close() },
        Pill { visible: s.busy === ""; text: qsTr("Restart"); glyph: "restart"; kind: "red"; focus: true; onClicked: app.windows() }
    ]
}
