import QtQuick
import os.stipple.kit
import "parts"

// The Steam games that are installed in Windows.
Window {
    id: window
    width: 820; height: 760
    minimumWidth: 680; minimumHeight: 460
    visible: true
    title: qsTr("Games from Windows")
    color: Theme.bg
    readonly property bool busy: s.busy !== ""
    Shortcut { sequences: [StandardKey.Close, "Escape"]; onActivated: window.close() }

    DotMatrix { id: head; x: 40; y: 38; text: qsTr("From Windows"); pitch: 5 }
    Column {
        anchors.centerIn: parent
        visible: s.loading; spacing: 22
        Spinner { anchors.horizontalCenter: parent.horizontalCenter; size: 48 }
        Body { text: qsTr("Looking on your Windows drives"); color: Theme.dim }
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

            Rectangle {
                id: answer
                readonly property bool good: s.on && s.count > 0 && !window.busy
                readonly property color ink: good ? Theme.ink : Theme.text
                width: parent.width; height: 150
                radius: Theme.radius; color: good ? Theme.paper : Theme.card
                DotMatrix { id: badge; x: 30; anchors.verticalCenter: parent.verticalCenter; glyph: s.on ? "gamepad" : "windows"; pitch: 6; color: answer.ink; accent: Theme.red }
                Column {
                    anchors { left: badge.right; leftMargin: 32; right: go.visible ? go.left : parent.right; rightMargin: 24; verticalCenter: parent.verticalCenter }
                    spacing: 14
                    DotMatrix { text: window.busy ? qsTr("One moment") : !s.on ? qsTr("Off") : s.count === 1 ? qsTr("1 game") : s.count > 1 ? qsTr("%1 games").arg(s.count) : s.waiting && s.seen > 0 ? qsTr("Found some") : qsTr("No games yet"); pitch: 4; color: answer.ink }
                    Row {
                        visible: window.busy; spacing: 12
                        Spinner { size: 18; running: visible }
                        Body { anchors.verticalCenter: parent.verticalCenter; text: s.busy; color: Theme.dim }
                    }
                    Words {
                        width: parent.width; visible: !window.busy; color: answer.good ? Theme.inkDim : Theme.dim
                        text: !s.on ? qsTr("Steam here only shows what you installed here.") : s.count > 0 ? qsTr("Installed in Windows, ready in Steam here. That is %1 you don't have to download again.").arg(s.saves)
                            : s.waiting && s.seen > 0 ? qsTr("There are games in Windows. They appear here once Steam has restarted.") : s.locked.length > 0 ? qsTr("Your Windows drive is locked. Unlock it below.") : s.drives === 0 ? qsTr("This computer has no Windows drive.") : qsTr("Nothing is installed in Steam on your Windows drives.")
                    }
                }
                Pill { id: go; visible: answer.good && !s.waiting; anchors { right: parent.right; rightMargin: 26; verticalCenter: parent.verticalCenter } text: qsTr("Open Steam"); kind: "red"; onClicked: app.steam() }
            }
            Notice { width: parent.width; visible: s.wrong !== ""; tone: "warn"; text: s.wrong }
            Notice { width: parent.width; visible: s.waiting && !window.busy; tone: "info"; title: qsTr("Steam has to restart once"); text: qsTr("It is running right now, and only looks for new games when it starts."); action: qsTr("Restart Steam"); onActed: app.restart() }
            Repeater { model: s.other; Notice { required property string modelData; width: page.width; tone: "warn"; title: qsTr("“%1” could not be opened").arg(modelData); text: qsTr("If it is open in Files, eject it there first. Then look again."); action: qsTr("Look again"); onActed: app.look() } }

            Repeater {
                model: s.locked
                Group {
                    id: lock
                    required property var modelData
                    width: page.width
                    label: qsTr("Locked drive")
                    Body { width: parent.width; text: qsTr("“%1” is locked by BitLocker").arg(lock.modelData.name); size: 16; font.weight: Font.DemiBold }
                    Words { width: parent.width; color: Theme.dim; text: qsTr("Type its recovery key once. You find the 48 numbers at aka.ms/myrecoverykey, for example on your phone, with the account you use in Windows.") }
                    Item {
                        width: parent.width; height: key.height
                        Field { id: key; anchors { left: parent.left; right: open.left; rightMargin: 12 } mono: true; size: 13; placeholder: "000000-000000-000000-000000-000000-000000-000000-000000"; onAccepted: if (open.enabled) open.clicked() }
                        Pill { id: open; anchors { right: parent.right; verticalCenter: parent.verticalCenter } text: qsTr("Unlock"); glyph: "key"; kind: "red"; enabled: !window.busy && key.text.trim().length > 5; opacity: enabled ? 1 : 0.5; onClicked: app.unlock(lock.modelData.part, key.text) }
                    }
                    Check { width: parent.width; visible: s.wrongkey === lock.modelData.part; mark: "bad"; title: qsTr("This key does not fit"); note: qsTr("A computer can have several keys. Compare the date and the name of the drive next to the key.") }
                    Words { width: parent.width; size: 12; color: Theme.faint; text: qsTr("The key goes into your password safe. It only opens when you sign in.") }
                }
            }

            Group {
                visible: s.on && (s.games.length > 0 || s.gone.length > 0)
                spacing: 6
                Repeater {
                    model: s.games.concat(s.gone)
                    Item {
                        id: row
                        required property var modelData
                        readonly property bool gone: modelData.state === "removed"
                        width: parent.width; height: 62
                        opacity: gone ? 0.75 : 1
                        Rectangle {
                            id: cover
                            anchors.verticalCenter: parent.verticalCenter
                            width: 36; height: 54; radius: 8; color: Theme.cardHi; clip: true
                            DotMatrix { anchors.centerIn: parent; visible: art.status !== Image.Ready; glyph: "gamepad"; pitch: 1.5; color: Theme.dim }
                            Image { id: art; anchors.fill: parent; source: row.modelData.cover ? "file://" + encodeURI(row.modelData.cover) : ""; fillMode: Image.PreserveAspectCrop; sourceSize.width: 144; asynchronous: true }
                        }
                        Column {
                            anchors { left: cover.right; leftMargin: 18; right: back.visible ? back.left : room.left; rightMargin: 14; verticalCenter: parent.verticalCenter }
                            spacing: 4
                            Body { width: parent.width; text: row.modelData.name; font.weight: Font.DemiBold }
                            Caps { width: parent.width; text: row.modelData.note !== "" ? row.modelData.note : row.modelData.drive }
                        }
                        Body { id: room; anchors { right: parent.right; verticalCenter: parent.verticalCenter } visible: !row.gone; width: visible ? implicitWidth : 0; text: row.modelData.size; color: Theme.dim }
                        Pill { id: back; visible: row.gone; anchors { right: parent.right; verticalCenter: parent.verticalCenter } size: 12; text: qsTr("Bring it back"); glyph: "undo"; enabled: !window.busy; onClicked: app.bring(row.modelData.appid) }
                    }
                }
            }

            Group {
                Option { width: parent.width; enabled: !window.busy; title: qsTr("Show Windows' Steam games here"); note: qsTr("Windows keeps its own copy, and nothing on its drive is ever changed. Updates and saves from here stay on this side, and Steam Cloud brings your saves across. While this is on, the Windows drive opens in Files for reading only."); checked: s.on; onToggled: c => app.set_on(c) }
                Words { width: parent.width; visible: s.used !== ""; size: 12; color: Theme.dim; text: qsTr("Updates and saves on this side take %1.").arg(s.used) }
            }
            Away { width: parent.width; visible: !s.on && s.used !== ""; text: qsTr("Delete their data here"); warning: qsTr("Deletes %1, with saves that are not in Steam Cloud.").arg(s.used); yes: qsTr("Delete"); no: qsTr("Keep it"); enabled: !window.busy; onConfirmed: app.forget() }
        }
    }
    Bar { target: flick; visible: flick.visible && flick.contentHeight > flick.height + 1 }
}
