import QtQuick
import os.stipple.kit
import "parts"

// Windows and Stipple side by side: change over, set up the start menu, see who has how much room.
Window {
    id: window
    width: 820; height: 760
    minimumWidth: 680; minimumHeight: 480
    visible: true
    title: qsTr("Dual Boot")
    color: Theme.bg
    readonly property bool busy: s.busy !== ""
    readonly property var inks: ({ stipple: Theme.paper, windows: "#77767c", other: "#45444a", start: "#45444a", free: Theme.off })
    Shortcut { sequences: [StandardKey.Close, "Escape"]; onActivated: window.close() }

    component Choice: Item {
        id: choice
        property string title
        property var options: []            // [value, text]
        property var value
        signal picked(var value)
        width: parent.width; height: 44
        Body { anchors.verticalCenter: parent.verticalCenter; text: choice.title; font.weight: Font.Medium }
        Row {
            anchors { right: parent.right; verticalCenter: parent.verticalCenter }
            spacing: 8
            Repeater { model: choice.options; Pill { required property var modelData; size: 12; text: modelData[1]; kind: modelData[0] === choice.value ? "paper" : "plain"; onClicked: choice.picked(modelData[0]) } }
        }
    }

    DotMatrix { id: head; x: 40; y: 38; text: "DUAL BOOT"; pitch: 5 }
    Row {
        anchors { right: parent.right; rightMargin: 40; verticalCenter: head.verticalCenter }
        spacing: 12
        visible: window.busy
        Spinner { size: 18; running: visible }
        Body { anchors.verticalCenter: parent.verticalCenter; text: s.busy; color: Theme.dim }
    }
    Spinner { anchors.centerIn: parent; size: 48; visible: s.loading }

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

            Notice { width: parent.width; visible: s.wrong !== ""; tone: "warn"; text: s.wrong }
            Notice {
                width: parent.width; visible: s.moved
                tone: "warn"; title: qsTr("Windows has put itself in front")
                text: qsTr("The computer goes straight to Windows, without the start menu. Big Windows updates do that sometimes.")
                action: qsTr("Put Stipple back in front"); onActed: app.to_front()
            }
            Notice { width: parent.width; visible: s.next; title: qsTr("The next start goes to Windows"); text: qsTr("After that it is back to normal."); action: qsTr("Stay with Stipple"); onActed: app.stay() }

            // the two systems
            Row {
                width: parent.width; spacing: 16
                Rectangle {
                    width: (parent.width - 16) / 2; height: 190
                    radius: Theme.radius; color: Theme.paper
                    DotMatrix { x: 24; y: 24; glyph: "logo"; pitch: 4; color: Theme.ink; accent: Theme.red }
                    Rectangle { anchors { right: parent.right; top: parent.top; margins: 24 } width: 8; height: 8; radius: 4; color: Theme.red }
                    Column {
                        anchors { left: parent.left; leftMargin: 24; bottom: parent.bottom; bottomMargin: 24 }
                        spacing: 8
                        DotMatrix { text: "STIPPLE"; pitch: 3; color: Theme.ink }
                        Caps { text: qsTr("Running now"); color: Theme.inkDim }
                    }
                }
                Rectangle {
                    width: (parent.width - 16) / 2; height: 190
                    radius: Theme.radius; color: Theme.card
                    DotMatrix { x: 24; y: 24; glyph: "windows"; pitch: 4; color: s.windows ? Theme.text : Theme.faint }
                    Column {
                        visible: s.windows
                        anchors { left: parent.left; leftMargin: 24; right: parent.right; rightMargin: 24; bottom: parent.bottom; bottomMargin: 20 }
                        spacing: 16
                        DotMatrix { text: "WINDOWS"; pitch: 3 }
                        Pill { text: qsTr("Restart into Windows"); glyph: "restart"; kind: "red"; enabled: !window.busy; opacity: enabled ? 1 : 0.5; onClicked: app.windows() }
                    }
                    Column {
                        visible: !s.windows
                        anchors { left: parent.left; leftMargin: 24; right: parent.right; rightMargin: 24; bottom: parent.bottom; bottomMargin: 20 }
                        spacing: 8
                        Body { text: qsTr("No Windows here"); font.weight: Font.DemiBold }
                        Words { width: parent.width; size: 12; color: Theme.dim; text: s.uefi ? qsTr("If you add it later, it shows up here and in the start menu by itself.") : qsTr("This computer starts in the old BIOS way (CSM). Changing over only works with UEFI.") }
                    }
                }
            }

            Group {
                visible: s.windows
                label: qsTr("When the computer starts")
                Option {
                    width: parent.width
                    title: qsTr("Ask which system to start"); checked: s.menu
                    note: s.menu ? "" : qsTr("Stipple starts at once. You change over with the button above.")
                    onToggled: c => app.choose("menu", c)
                }
                Choice { visible: s.menu; title: qsTr("If you choose nothing"); value: s["default"]; options: [["stipple", qsTr("Stipple")], ["windows", qsTr("Windows")]]; onPicked: v => app.choose("default", v) }
                Choice { visible: s.menu; title: qsTr("Wait for"); value: s.wait; options: [[3, "3 s"], [5, "5 s"], [10, "10 s"], [30, "30 s"]]; onPicked: v => app.choose("wait", v) }
                Item {
                    visible: s.changed
                    width: parent.width; height: 42
                    Pill { anchors.right: parent.right; text: qsTr("Save"); glyph: "check"; kind: "red"; enabled: !window.busy; onClicked: app.save() }
                    Body { anchors.verticalCenter: parent.verticalCenter; text: qsTr("Your password is needed for this."); size: 12; color: Theme.dim }
                }
            }

            Group {
                visible: s.disks.length > 0
                label: qsTr("Who has how much room")
                Repeater {
                    model: s.disks
                    Column {
                        id: disk
                        required property var modelData
                        width: parent.width
                        spacing: 12
                        Item {
                            width: parent.width; height: 18
                            Body { anchors { left: parent.left; right: total.left; rightMargin: 12 } text: disk.modelData.name; font.weight: Font.Medium }
                            Caps { id: total; anchors { right: parent.right; verticalCenter: parent.verticalCenter } text: disk.modelData.size }
                        }
                        Item {
                            id: dots
                            // one column of dots for every bit of the disk, in the colour of whoever owns it
                            readonly property int columns: Math.floor(width / 9)
                            readonly property var owners: {
                                const all = []; let end = 0;
                                for (const p of disk.modelData.parts) { end += p.share; const to = Math.min(columns, Math.max(all.length + 1, Math.round(end * columns))); while (all.length < to) all.push(p.role); }
                                while (all.length < columns && all.length) all.push("free");
                                return all;
                            }
                            width: parent.width; height: 4 * 9 - 3
                            Repeater {
                                model: dots.owners.length * 4
                                Rectangle {
                                    required property int index
                                    x: Math.floor(index / 4) * 9; y: index % 4 * 9
                                    width: 6; height: 6; radius: 3
                                    color: window.inks[dots.owners[Math.floor(index / 4)]] || Theme.off
                                }
                            }
                        }
                        Flow {
                            width: parent.width; spacing: 20
                            Repeater {
                                model: disk.modelData.legend
                                Row {
                                    required property var modelData
                                    spacing: 8
                                    Rectangle { anchors.verticalCenter: parent.verticalCenter; width: 8; height: 8; radius: 4; color: window.inks[parent.modelData.role] }
                                    Body { text: parent.modelData.name; size: 12 }
                                    Body { text: parent.modelData.size; size: 12; color: Theme.dim }
                                }
                            }
                        }
                    }
                }
            }

            Group {
                visible: !!s.fromwin.title
                label: qsTr("Your games")
                Item {
                    width: parent.width; height: Math.max(42, theirs.height)
                    DotMatrix { id: theirMark; anchors.verticalCenter: parent.verticalCenter; glyph: "gamepad"; pitch: 2.5; color: Theme.dim }
                    Column {
                        id: theirs
                        anchors { left: theirMark.right; leftMargin: 18; right: theirGo.left; rightMargin: 14; verticalCenter: parent.verticalCenter }
                        spacing: 3
                        Body { width: parent.width; text: s.fromwin.title || ""; font.weight: Font.Medium }
                        Words { width: parent.width; size: 12; color: Theme.dim; text: s.fromwin.note || "" }
                    }
                    Pill { id: theirGo; anchors { right: parent.right; verticalCenter: parent.verticalCenter } text: s.fromwin.action || ""; onClicked: app.games() }
                }
            }

            Group {
                visible: s.drives.length > 0
                label: qsTr("Your Windows files")
                Repeater {
                    model: s.drives
                    Item {
                        id: drive
                        required property var modelData
                        width: parent.width; height: Math.max(42, facts.height)
                        DotMatrix { id: mark; anchors.verticalCenter: parent.verticalCenter; glyph: drive.modelData.locked ? "lock" : "folder"; pitch: 2.5; color: Theme.dim }
                        Column {
                            id: facts
                            anchors { left: mark.right; leftMargin: 18; right: go.visible ? go.left : parent.right; rightMargin: 14; verticalCenter: parent.verticalCenter }
                            spacing: 3
                            Body { width: parent.width; text: drive.modelData.name; font.weight: Font.Medium }
                            Words { width: parent.width; size: 12; color: Theme.dim; text: drive.modelData.locked ? qsTr("%1, locked by BitLocker. Its recovery key opens it here too.").arg(drive.modelData.size) : drive.modelData.size }
                        }
                        Pill { id: go; anchors { right: parent.right; verticalCenter: parent.verticalCenter } text: drive.modelData.locked ? qsTr("Unlock") : qsTr("Open"); glyph: drive.modelData.locked ? "key" : "arrow-out"; enabled: !window.busy; onClicked: drive.modelData.locked ? app.games() : app.open(drive.modelData.id) }
                    }
                }
            }

            Group {
                label: qsTr("More")
                Item {
                    visible: s.installer !== ""
                    width: parent.width; height: Math.max(42, rest.height)
                    Column {
                        id: rest
                        anchors { left: parent.left; right: take.left; rightMargin: 14; verticalCenter: parent.verticalCenter }
                        spacing: 3
                        Body { width: parent.width; text: qsTr("The installer still takes %1").arg(s.installer); font.weight: Font.Medium }
                        Words { width: parent.width; size: 12; color: Theme.dim; text: qsTr("Stipple doesn't need it any more and can use the room itself.") }
                    }
                    Pill { id: take; anchors { right: parent.right; verticalCenter: parent.verticalCenter } text: qsTr("Use it"); enabled: !window.busy; opacity: enabled ? 1 : 0.5; onClicked: app.room() }
                }
                Option {
                    visible: s.windows || s.clock
                    width: parent.width
                    title: qsTr("Windows shows the wrong time"); checked: s.clock
                    note: qsTr("Turn this on if the clock in Windows is off by some hours after you used Stipple.")
                    onToggled: c => app.set_clock(c)
                }
                Item {
                    width: parent.width; height: 42
                    Body { anchors.verticalCenter: parent.verticalCenter; text: qsTr("Settings of the computer itself"); font.weight: Font.Medium }
                    Pill { anchors { right: parent.right; verticalCenter: parent.verticalCenter } text: qsTr("Restart into the BIOS"); enabled: !window.busy && s.uefi; opacity: enabled ? 1 : 0.5; onClicked: app.bios() }
                }
            }
        }
    }
    Bar { target: flick; visible: flick.visible && flick.contentHeight > flick.height + 1 }
}
