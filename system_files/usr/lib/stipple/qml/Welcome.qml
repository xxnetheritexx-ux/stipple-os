import QtQuick
import os.stipple.kit
import "parts"

// Five short pages. Every one of them can be skipped.
Window {
    id: window
    width: 1000; height: 700
    minimumWidth: 880; minimumHeight: 620
    visible: true
    title: qsTr("Welcome")
    color: Theme.bg
    property int at: 0
    readonly property int last: pages.children.length - 1
    onClosing: app.closed()
    Shortcut { sequence: "Escape"; onActivated: window.close() }
    Shortcut { sequences: ["Right", "PgDown"]; onActivated: window.at = Math.min(window.last, window.at + 1) }
    Shortcut { sequences: ["Left", "PgUp"]; onActivated: window.at = Math.max(0, window.at - 1) }

    component Page: Item {
        id: page
        property string heading
        property string note
        readonly property int index: { for (let i = 0; i < pages.children.length; i++) if (pages.children[i] === page) return i; return 0 }
        default property alias content: room.data
        width: pages.width; height: pages.height
        visible: opacity > 0
        opacity: window.at === index ? 1 : 0
        x: (index - window.at) * 60
        Behavior on opacity { NumberAnimation { duration: Theme.slow } }
        Behavior on x { NumberAnimation { duration: Theme.slow; easing.type: Easing.OutCubic } }
        DotMatrix { id: big; x: 56; y: 48; visible: page.heading !== ""; text: page.heading; pitch: 6 }
        Words { x: 56; y: 48 + big.height + 20; width: parent.width - 112; visible: page.note !== ""; text: page.note; size: 14; color: Theme.dim }
        Item { id: room; anchors { fill: parent; leftMargin: 56; rightMargin: 56; topMargin: page.heading !== "" ? 156 : 0 } }
    }
    component Shop: Rectangle {
        id: shop
        property string glyph
        property string title
        property string text
        property string action
        property bool strong: false
        signal clicked()
        height: 250; radius: Theme.radius; color: strong ? Theme.paper : Theme.card
        DotMatrix { x: 24; y: 24; glyph: shop.glyph; pitch: 4; color: shop.strong ? Theme.ink : Theme.text; accent: Theme.red }
        Column {
            anchors { left: parent.left; right: parent.right; bottom: button.top; leftMargin: 24; rightMargin: 24; bottomMargin: 18 }
            spacing: 8
            Body { width: parent.width; text: shop.title; size: 17; font.weight: Font.DemiBold; color: shop.strong ? Theme.ink : Theme.text }
            Words { width: parent.width; text: shop.text; size: 12; color: shop.strong ? Theme.inkDim : Theme.dim }
        }
        Pill { id: button; anchors { left: parent.left; bottom: parent.bottom; margins: 22 } text: shop.action; kind: shop.strong ? "red" : "plain"; onClicked: shop.clicked() }
    }
    component Tip: Item {
        id: tip
        property string glyph
        property string title
        property string text
        property var keys: []
        height: 74
        Rectangle { id: badge; width: 46; height: 46; radius: 14; color: Theme.card; DotMatrix { anchors.centerIn: parent; glyph: tip.glyph; pitch: 2.5 } }
        Column {
            anchors { left: badge.right; leftMargin: 18; right: parent.right }
            spacing: 4
            Row {
                spacing: 6
                Body { text: tip.title; font.weight: Font.DemiBold; rightPadding: 6 }
                Repeater { model: tip.keys; Rectangle { required property string modelData; width: Math.max(24, cap.implicitWidth + 14); height: 20; radius: 6; color: Theme.cardHi; Body { id: cap; anchors.centerIn: parent; text: parent.modelData; size: 11 } } }
            }
            Words { width: parent.width; text: tip.text; size: 12; color: Theme.dim }
        }
    }

    Item {
        id: pages
        anchors { left: parent.left; right: parent.right; top: parent.top; bottom: foot.top }
        clip: true

        Page {
            Image { anchors { right: parent.right; rightMargin: -150; verticalCenter: parent.verticalCenter } width: 560; height: 560; source: "file:///usr/share/stipple/grub/1.5/planet.png"; smooth: true; asynchronous: true }
            Column {
                anchors.verticalCenter: parent.verticalCenter
                spacing: 26
                DotMatrix { glyph: "logo"; pitch: 7; accent: Theme.red }
                DotMatrix { text: qsTr("Hello"); pitch: 13 }
                Words { width: 430; size: 16; color: Theme.dim; text: qsTr("This is Stipple. Let's set up the few things that are yours to decide. It takes two minutes.") }
                Notice { width: 430; visible: !s.online; tone: "warn"; title: qsTr("You are not online yet"); text: qsTr("Connect to your Wi-Fi first, so that your apps can be downloaded."); action: qsTr("Choose a network"); onActed: app.go("network") }
            }
        }

        Page {
            heading: qsTr("Your look"); note: qsTr("Pick a background. You can change it any time with a right-click on the desktop.")
            Grid {
                id: papers
                columns: 2; spacing: 18
                readonly property real wide: Math.min((parent.width - 18) / 2, (parent.height - 18 - 20) / 2 * 16 / 9)
                Repeater {
                    model: s.wallpapers
                    Card {
                        id: paper
                        required property var modelData
                        readonly property bool chosen: modelData.id === s.wallpaper
                        width: papers.wide; height: width * 9 / 16; radius: 18; clickable: true; base: Theme.card
                        Accessible.name: modelData.name
                        onClicked: app.paper(modelData.id)
                        Image { anchors { fill: parent; margins: 3 } source: "file://" + paper.modelData.picture; fillMode: Image.PreserveAspectCrop; sourceSize.width: 700; asynchronous: true }
                        Rectangle { anchors { fill: parent; margins: -8 } radius: 26; color: "transparent"; border { width: 11; color: Theme.bg } }      // rounds the picture's corners
                        Rectangle { anchors.fill: parent; radius: 18; color: "transparent"; border.width: paper.chosen ? 3 : 1; border.color: paper.chosen ? Theme.red : Theme.line }
                        Rectangle { x: 16; anchors { bottom: parent.bottom; bottomMargin: 16 } width: tag.implicitWidth + 24; height: 28; radius: 14; color: "#d9000000"; Body { id: tag; anchors.centerIn: parent; text: paper.modelData.name; size: 12; font.weight: Font.DemiBold } }
                    }
                }
            }
        }

        Page {
            heading: qsTr("Your apps"); note: qsTr("Pick what you use. They download while you read on, and update by themselves. Thousands more are in the App Store.")
            Flickable {
                id: shelf
                anchors { fill: parent; bottomMargin: 6 }
                contentHeight: groups.height; clip: true; boundsBehavior: Flickable.StopAtBounds
                Column {
                    id: groups
                    width: parent.width - 14; spacing: 22
                    Repeater {
                        model: s.groups
                        Column {
                            id: group
                            required property var modelData
                            width: parent.width; spacing: 10
                            Caps { text: group.modelData.name }
                            Grid {
                                columns: 4; spacing: 10
                                Repeater {
                                    model: group.modelData.apps
                                    Card {
                                        id: tile
                                        required property var modelData
                                        readonly property string state_: s.states[modelData.id] || (modelData.have ? "done" : "")
                                        readonly property bool chosen: s.picked.includes(modelData.id)
                                        width: (group.width - 30) / 4; height: 58; radius: 16
                                        clickable: state_ === "" || state_ === "failed"
                                        base: chosen ? Theme.paper : Theme.card
                                        Accessible.name: modelData.name
                                        onClicked: app.pick(modelData.id)
                                        Rectangle { x: 12; anchors.verticalCenter: parent.verticalCenter; width: 34; height: 34; radius: 10; color: tile.chosen ? Theme.ink : Theme.cardHi
                                            Image { anchors { fill: parent; margins: 5 } source: tile.modelData.icon ? "file://" + tile.modelData.icon : ""; sourceSize: Qt.size(48, 48); asynchronous: true } }
                                        Body { anchors { left: parent.left; leftMargin: 58; right: end.left; rightMargin: 6; verticalCenter: parent.verticalCenter } text: tile.modelData.name; font.weight: Font.Medium; color: tile.chosen ? Theme.ink : tile.state_ === "done" ? Theme.dim : Theme.text }
                                        Item {
                                            id: end
                                            anchors { right: parent.right; rightMargin: 12; verticalCenter: parent.verticalCenter }
                                            width: 18; height: 18
                                            Spinner { anchors.centerIn: parent; size: 16; visible: tile.state_ === "working"; running: visible }
                                            DotMatrix { anchors.centerIn: parent; pitch: 2; visible: tile.state_ !== "working"; glyph: ({ done: "check", failed: "warning", waiting: "clock" })[tile.state_] || (tile.chosen ? "check" : "plus"); color: tile.state_ === "failed" ? Theme.warn : tile.state_ === "done" ? Theme.good : tile.chosen ? Theme.red : Theme.faint }
                                        }
                                    }
                                }
                            }
                        }
                    }
                }
            }
            Bar { target: shelf; anchors.rightMargin: -10 }
        }

        Page {
            heading: qsTr("Your games"); note: qsTr("Sign in once. Everything you own shows up together in Arcade, the game library.")
            Row {
                id: shops
                width: parent.width; spacing: 16
                Shop { width: (shops.width - 32) / 3; glyph: "gamepad"; strong: true; title: qsTr("Steam"); text: qsTr("Already installed. Games made for Windows run right away."); action: qsTr("Sign in"); onClicked: app.go("steam") }
                Shop { width: (shops.width - 32) / 3; glyph: "star"; title: qsTr("Fortnite"); text: qsTr("Needs a few settings for its anti-cheat. You are taken through them step by step."); action: qsTr("Set it up"); onClicked: app.go("fortnite") }
                Shop { readonly property string state_: s.states["com.heroicgameslauncher.hgl"] || (s.groups.some(g => g.apps.some(a => a.id === "com.heroicgameslauncher.hgl" && a.have)) ? "done" : "")
                    width: (shops.width - 32) / 3; glyph: "bag"; title: qsTr("Epic, GOG and Amazon"); text: qsTr("Heroic brings the games from these shops here.")
                    action: state_ === "done" ? qsTr("Sign in") : state_ === "waiting" || state_ === "working" ? qsTr("On its way") : qsTr("Get Heroic")
                    onClicked: { if (state_ === "done") app.go("heroic"); else if (state_ === "" || state_ === "failed") { if (!s.picked.includes("com.heroicgameslauncher.hgl")) app.pick("com.heroicgameslauncher.hgl"); app.install() } } }
            }
            Rectangle {
                id: theirs
                visible: !!s.fromwin.title
                anchors { left: parent.left; right: parent.right; top: shops.bottom; topMargin: 12 }
                height: visible ? 76 : 0; radius: Theme.radius; color: Theme.card
                DotMatrix { id: theirMark; x: 24; anchors.verticalCenter: parent.verticalCenter; glyph: "windows"; pitch: 3; color: Theme.text }
                Column {
                    anchors { left: theirMark.right; leftMargin: 20; right: theirGo.left; rightMargin: 16; verticalCenter: parent.verticalCenter }
                    spacing: 3
                    Body { width: parent.width; text: s.fromwin.title || ""; font.weight: Font.DemiBold }
                    Words { width: parent.width; size: 12; color: Theme.dim; text: s.fromwin.note || "" }
                }
                Pill { id: theirGo; anchors { right: parent.right; rightMargin: 24; verticalCenter: parent.verticalCenter } text: s.fromwin.action || ""; onClicked: app.go("fromwin") }
            }
            Rectangle {
                anchors { left: parent.left; right: parent.right; top: theirs.visible ? theirs.bottom : shops.bottom; topMargin: 12 }
                height: 76; radius: Theme.radius; color: Theme.card
                Option { x: 24; width: parent.width - 48; anchors.verticalCenter: parent.verticalCenter; title: qsTr("Start like a console"); note: qsTr("The computer opens the game library first. A controller is all you need. The desktop is one button away."); checked: s.console; onToggled: c => app.set_console(c) }
            }
        }

        Page {
            heading: qsTr("Good to know"); note: qsTr("What is different from Windows, and what is not.")
            Grid {
                id: tips
                columns: 2; columnSpacing: 36; rowSpacing: 10
                readonly property real wide: (parent.width - 36) / 2
                Tip { width: tips.wide; glyph: "windows"; title: qsTr("Windows programs"); text: qsTr("Double-click an .exe or .msi like always. It gets checked, then runs in its own safe place.") }
                Tip { width: tips.wide; glyph: "package"; title: qsTr("Linux programs"); text: qsTr("AppImage, .deb, .rpm: double-click installs them. No terminal needed.") }
                Tip { width: tips.wide; glyph: "terminal"; title: qsTr("A command from the internet?"); text: qsTr("Put it into “Command to App”. It tells you what it does and turns it into an icon.") }
                Tip { width: tips.wide; glyph: "store"; title: qsTr("App Store"); text: qsTr("The safest way to get apps. They update by themselves.") }
                Tip { width: tips.wide; glyph: "search"; title: qsTr("Find anything"); keys: ["Win"]; text: qsTr("Press it and just type: apps, files, settings, sums.") }
                Tip { width: tips.wide; glyph: "screenshot"; title: qsTr("Same keys as before"); keys: ["Win", "V"]; text: qsTr("Also Win+E, Win+L, Win+Shift+S and Ctrl+Shift+Esc do what you expect.") }
                Tip { width: tips.wide; glyph: "shield-check"; title: qsTr("Shield"); text: qsTr("Shows if everything is safe and up to date. If an update goes wrong, it takes you back.") }
                Tip { width: tips.wide; visible: s.windows; glyph: "swap"; title: qsTr("Back to Windows"); text: qsTr("With the Windows button in the Start menu, or in the menu when the computer starts.") }
            }
        }
    }

    Item {
        id: foot
        anchors { left: parent.left; right: parent.right; bottom: parent.bottom }
        height: 88
        Rectangle { width: parent.width; height: 1; color: Theme.line }
        Row {
            anchors { left: parent.left; leftMargin: 56; verticalCenter: parent.verticalCenter }
            spacing: 9
            Repeater { model: window.last + 1; Rectangle { required property int index; width: 8; height: 8; radius: 4; color: index === window.at ? Theme.red : index < window.at ? Theme.dim : Theme.off } }
        }
        Row {
            anchors { left: parent.left; leftMargin: 180; verticalCenter: parent.verticalCenter }
            spacing: 12; visible: s.left > 0
            Spinner { size: 16; running: visible }
            Body { anchors.verticalCenter: parent.verticalCenter; size: 12; color: Theme.dim; text: s.left === 1 ? qsTr("1 app is on its way") : qsTr("%1 apps are on their way").arg(s.left) }
        }
        Row {
            anchors { right: parent.right; rightMargin: 56; verticalCenter: parent.verticalCenter }
            spacing: 10
            Pill { visible: window.at > 0; text: qsTr("Back"); onClicked: window.at-- }
            Pill { visible: window.at === 2 && s.picked.length > 0; text: s.picked.length === 1 ? qsTr("Get 1 app") : qsTr("Get %1 apps").arg(s.picked.length); glyph: "download"; kind: "red"; onClicked: { app.install(); window.at++ } }
            Pill { visible: !(window.at === 2 && s.picked.length > 0); text: window.at === 0 ? qsTr("Let's go") : window.at === window.last ? qsTr("Start using it") : qsTr("Next"); glyph: window.at === window.last ? "check" : "arrow-right"; kind: "red"; focus: true; onClicked: { if (window.at === window.last) window.close(); else window.at++ } }
        }
    }
}
