import QtQuick
import os.stipple.kit
import "parts"

// Step by step to Fortnite. Only the step that is next is open.
Window {
    id: window
    width: 760; height: 700
    minimumWidth: 620; minimumHeight: 480
    visible: true
    title: qsTr("Fortnite Setup")
    color: Theme.bg
    readonly property int at: s.steps.findIndex(x => x.state === "now")
    readonly property bool busy: s.busy !== ""
    Shortcut { sequences: [StandardKey.Close, "Escape"]; onActivated: window.close() }

    component Line: Row {
        property string number
        property string text
        spacing: 14
        DotMatrix { anchors.verticalCenter: parent.verticalCenter; text: parent.number; pitch: 2; color: Theme.redHi }
        Body { anchors.verticalCenter: parent.verticalCenter; text: parent.text }
    }

    DotMatrix { id: head; x: 40; y: 38; text: "FORTNITE"; pitch: 5 }
    Caps {
        anchors { right: parent.right; rightMargin: 40; verticalCenter: head.verticalCenter }
        text: s.loading || s.danger || s.fits !== "" ? "" : window.at < 0 ? qsTr("Ready") : qsTr("Step %1 of %2").arg(window.at + 1).arg(s.steps.length)
        color: window.at < 0 ? Theme.good : Theme.dim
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
            spacing: 18

            // this computer cannot do it
            Column {
                width: parent.width; spacing: 16
                visible: s.fits !== ""
                Notice { width: parent.width; tone: "warn"; title: qsTr("Not on this computer"); text: s.fits }
                Words { width: parent.width; text: qsTr("You can still play it as a stream from the cloud. That needs no anti-cheat here."); color: Theme.dim }
                Row {
                    spacing: 10
                    Pill { text: qsTr("Play in the cloud"); glyph: "cloud"; kind: "red"; onClicked: app.cloud() }
                    Pill { visible: s.windows; text: qsTr("Play in Windows"); glyph: "windows"; onClicked: app.in_windows() }
                }
            }
            Column {
                width: parent.width; spacing: 14
                visible: s.danger
                Notice { width: parent.width; tone: "bad"; title: qsTr("Secure Boot is off"); text: qsTr("With the protection set up, your graphics driver only loads while Secure Boot is on. Turn it on again, or take the protection back.") }
                Row {
                    spacing: 10
                    Pill { text: qsTr("Restart into the BIOS"); glyph: "restart"; kind: "red"; enabled: !window.busy; onClicked: app.restart(true) }
                    Pill { text: qsTr("Take it back"); glyph: "undo"; enabled: !window.busy; onClicked: app.take_back() }
                }
            }

            // the steps
            Column {
                width: parent.width
                visible: s.fits === "" && !s.danger
                Repeater {
                    model: s.steps
                    Item {
                        id: step
                        required property var modelData
                        required property int index
                        readonly property bool now: modelData.state === "now"
                        readonly property bool done: modelData.state === "done"
                        width: parent.width
                        height: Math.max(50, body.height + (now ? 26 : 12))

                        Column {                                                          // the line of dots down to the next step
                            x: 14; y: 36; spacing: 5
                            visible: step.index < s.steps.length - 1
                            Repeater { model: Math.max(0, Math.floor((step.height - 34) / 8)); Rectangle { width: 3; height: 3; radius: 1.5; color: step.done ? Theme.dim : Theme.off } }
                        }
                        Rectangle {
                            width: 31; height: 31; radius: 15.5
                            color: step.now ? Theme.red : step.done ? Theme.paper : Theme.card
                            DotMatrix { anchors.centerIn: parent; pitch: 2; glyph: step.done ? "check" : ""; text: step.done ? "" : String(step.index + 1); color: step.done ? Theme.ink : step.now ? Theme.text : Theme.faint }
                        }
                        Column {
                            id: body
                            x: 54; width: parent.width - x
                            spacing: 14
                            Item { width: parent.width; height: 31; Body { anchors.verticalCenter: parent.verticalCenter; text: step.modelData.title; size: step.now ? 18 : 14; font.weight: step.now ? Font.DemiBold : Font.Medium; color: step.now ? Theme.text : step.done ? Theme.dim : Theme.faint } }

                            // 1: the key
                            Column {
                                width: parent.width; spacing: 14
                                visible: step.now && step.modelData.id === "key"
                                Words { width: parent.width; color: Theme.dim; text: s.key === "pending" ? qsTr("The computer asks you once more while it starts, on a blue screen. Take a photo of these steps with your phone, then restart.") : qsTr("Secure Boot only starts systems whose key it knows. This adds the key that your system is signed with.") }
                                Rectangle {
                                    visible: s.key === "pending"
                                    width: parent.width; height: guide.height + 36
                                    radius: 16; color: Theme.card
                                    Column {
                                        id: guide
                                        x: 20; y: 18; spacing: 11
                                        Line { number: "1"; text: qsTr("On the blue screen, choose “Enroll MOK”, then “Continue”, then “Yes”") }
                                        Row {
                                            spacing: 14
                                            DotMatrix { anchors.verticalCenter: parent.verticalCenter; text: "2"; pitch: 2; color: Theme.redHi }
                                            Body { anchors.verticalCenter: parent.verticalCenter; text: qsTr("Type this password and press Enter:") }
                                            Rectangle { width: word.implicitWidth + 22; height: 28; radius: 8; color: Theme.paper; Body { id: word; anchors.centerIn: parent; text: "universalblue"; font.family: Theme.mono; color: Theme.ink } }
                                        }
                                        Line { number: "3"; text: qsTr("Choose “Reboot”. This window comes back by itself") }
                                    }
                                }
                                Row {
                                    spacing: 10
                                    Pill { visible: s.key !== "pending"; text: qsTr("Add the key"); glyph: "key"; kind: "red"; enabled: !window.busy; onClicked: app.add_key() }
                                    Pill { visible: s.key === "pending"; text: qsTr("Restart now"); glyph: "restart"; kind: "red"; onClicked: app.restart(false) }
                                }
                            }
                            // 2: the BIOS
                            Column {
                                width: parent.width; spacing: 14
                                visible: step.now && step.modelData.id === "bios"
                                Words { width: parent.width; color: Theme.dim; text: s.board ? qsTr("These are in the BIOS of your computer. On %1 they are usually here:").arg(s.board) : qsTr("These are in the BIOS of your computer. They are usually here:") }
                                Column {
                                    width: parent.width
                                    Repeater { model: s.switches; Check { required property var modelData; width: parent.width; mark: modelData.on ? "good" : "bad"; title: modelData.name; note: modelData.on ? "" : modelData.where } }
                                }
                                Notice { width: parent.width; visible: s.windows; title: qsTr("Windows may ask for its recovery key afterwards"); text: qsTr("Have it at hand before you go on. You find it at aka.ms/myrecoverykey.") }
                                Words { width: parent.width; color: Theme.dim; size: 12; text: qsTr("Save the changes there with F10. Tip: take a photo of this list first.") }
                                Row {
                                    spacing: 10
                                    Pill { text: qsTr("Restart into the BIOS"); glyph: "restart"; kind: "red"; onClicked: app.restart(true) }
                                    Pill { text: qsTr("Look again"); glyph: "update"; onClicked: app.refresh() }
                                }
                            }
                            // 3: kernel options
                            Column {
                                width: parent.width; spacing: 14
                                visible: step.now && step.modelData.id === "lock"
                                Words { width: parent.width; color: Theme.dim; text: s.options === "pending" ? qsTr("It is set up and starts to work with the next restart.") : qsTr("This locks the core of the system, so that cheats cannot hide in it. Hibernation stops working, and so do some tools for undervolting and fan control. Sleep still works.") }
                                Row {
                                    spacing: 10
                                    Pill { visible: s.options !== "pending"; text: qsTr("Set it up"); glyph: "shield"; kind: "red"; enabled: !window.busy; onClicked: app.set_up() }
                                    Pill { visible: s.options === "pending"; text: qsTr("Restart now"); glyph: "restart"; kind: "red"; onClicked: app.restart(false) }
                                }
                            }
                            // 4: Bazzite's own check
                            Column {
                                width: parent.width; spacing: 14
                                visible: step.now && step.modelData.id === "check"
                                Words { width: parent.width; color: Theme.dim; text: s.results.length ? qsTr("Something is still missing:") : qsTr("One last look at everything the anti-cheat will ask for.") }
                                Column {
                                    width: parent.width
                                    Repeater { model: s.results; Check { required property var modelData; width: parent.width; mark: ({ pass: "good", fail: "bad", skip: "none" })[modelData.state]; title: modelData.title; note: modelData.hint } }
                                }
                                Pill { text: s.results.length ? qsTr("Check again") : qsTr("Check now"); glyph: "shield-check"; kind: "red"; enabled: !window.busy; onClicked: app.check() }
                            }
                            // 5: Epic
                            Column {
                                width: parent.width; spacing: 14
                                visible: step.now && step.modelData.id === "epic"
                                Words { width: parent.width; color: Theme.dim; text: s.file !== "" ? qsTr("The download is here. Install it, and it shows up in your Start menu.") : qsTr("Get the version for Linux from Epic, the one called AppImage. This window notices when it has arrived.") }
                                Row {
                                    spacing: 10
                                    Pill { visible: s.file !== ""; text: qsTr("Install"); glyph: "download"; kind: "red"; onClicked: app.install() }
                                    Pill { visible: s.file === ""; text: qsTr("Open the download page"); glyph: "globe"; kind: "red"; onClicked: app.download() }
                                }
                            }
                            Row {
                                spacing: 12
                                visible: step.now && window.busy
                                Spinner { size: 18; running: visible }
                                Body { anchors.verticalCenter: parent.verticalCenter; text: s.busy; color: Theme.dim }
                            }
                            Notice { width: parent.width; visible: step.now && s.wrong !== ""; tone: "warn"; text: s.wrong }
                        }
                    }
                }
            }

            // all done
            Column {
                width: parent.width; spacing: 16
                visible: s.fits === "" && !s.danger && window.at < 0 && s.steps.length > 0
                Rectangle {
                    width: parent.width; height: end.height + 44
                    radius: Theme.radius; color: Theme.card
                    Column {
                        id: end
                        x: 24; y: 22; width: parent.width - 48; spacing: 14
                        Body { text: qsTr("Your computer is ready"); size: 18; font.weight: Font.DemiBold }
                        Words { width: parent.width; color: Theme.dim; text: qsTr("Install Fortnite in the Epic Games Launcher. When it starts for the first time it asks to install its anti-cheat service. Say yes to that. Tournaments are not open to Linux yet.") }
                        Pill { text: qsTr("Open the Epic Games Launcher"); glyph: "play"; kind: "red"; onClicked: app.play() }
                    }
                }
            }
            Away {
                width: parent.width
                visible: s.undo && s.fits === "" && !s.danger && !window.busy
                text: qsTr("Take the protection back"); glyph: "undo"; yes: qsTr("Take it back"); warning: qsTr("Fortnite stops working until you set it up again.")
                onConfirmed: app.take_back()
            }
        }
    }
    Bar { target: flick; visible: flick.visible && flick.contentHeight > flick.height + 1 }
}
