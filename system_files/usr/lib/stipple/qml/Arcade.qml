import QtQuick
import os.stipple.kit
import "parts"

// The full-screen game library.
Window {
    id: arcade
    readonly property real u: Math.max(0.5, Math.min(width / 1920, height / 1080))       // everything grows with the screen
    readonly property var now: s.games.length && grid.currentIndex >= 0 ? s.games[Math.min(grid.currentIndex, s.games.length - 1)] : null
    property bool menu: false
    width: 1280; height: 720
    visible: true
    visibility: s.full ? Window.FullScreen : Window.Windowed
    title: qsTr("Arcade")
    color: "#000000"

    // the wide picture of the chosen game, seen through a grid of dots
    Item {
        id: back
        anchors.right: parent.right
        width: parent.width * 0.68; height: 640 * arcade.u
        clip: true
        property string next: arcade.now ? arcade.now.hero || arcade.now.cover : ""
        property bool first: true
        onNextChanged: wait.restart()
        Timer { id: wait; interval: 180; onTriggered: { (back.first ? two : one).source = back.next; back.first = !back.first } }
        component Wide: Image {
            anchors.fill: parent
            fillMode: Image.PreserveAspectCrop
            asynchronous: true
            sourceSize.width: 1600
            Behavior on opacity { NumberAnimation { duration: 500 } }
        }
        Wide { id: one; opacity: back.first && source != "" ? 0.85 : 0 }
        Wide { id: two; opacity: !back.first && source != "" ? 0.85 : 0 }
        Image { anchors.fill: parent; source: "parts/halftone.png"; fillMode: Image.Tile; smooth: false }
        Rectangle { anchors.fill: parent; gradient: Gradient { orientation: Gradient.Horizontal; GradientStop { position: 0; color: "#ff000000" } GradientStop { position: 0.55; color: "#66000000" } GradientStop { position: 1; color: "#11000000" } } }
        Rectangle { anchors.fill: parent; gradient: Gradient { GradientStop { position: 0; color: "#aa000000" } GradientStop { position: 0.3; color: "#00000000" } GradientStop { position: 1; color: "#ff000000" } } }
    }

    // top line
    Item {
        id: top
        x: 72 * arcade.u; y: 44 * arcade.u
        width: parent.width - 2 * x; height: 44 * arcade.u
        Row {
            anchors.verticalCenter: parent.verticalCenter
            spacing: 22 * arcade.u
            DotMatrix { anchors.verticalCenter: parent.verticalCenter; glyph: "logo"; pitch: 4 * arcade.u }
            DotMatrix { anchors.verticalCenter: parent.verticalCenter; text: "ARCADE"; pitch: 4 * arcade.u }
            Item { width: 14 * arcade.u; height: 1 }
            Hint { visible: s.tabs.length > 1 && s.brand !== ""; key: "L" }
            Repeater {
                model: s.tabs.length > 1 ? s.tabs : []
                Pill { required property string modelData; anchors.verticalCenter: parent?.verticalCenter; size: 17 * arcade.u; text: modelData; kind: s.tab === modelData ? "paper" : "plain"; activeFocusOnTab: false; onClicked: { app.choose(modelData); grid.forceActiveFocus() } }
            }
            Hint { visible: s.tabs.length > 1 && s.brand !== ""; key: "R" }
            Body { anchors.verticalCenter: parent.verticalCenter; visible: s.query !== ""; text: "“" + s.query + "”"; size: 20 * arcade.u; color: Theme.redHi }
        }
        DotMatrix { id: clock; anchors { right: parent.right; verticalCenter: parent.verticalCenter } text: Now.time; pitch: 4 * arcade.u; accented: ":" }
        Body { anchors { right: clock.left; rightMargin: 30 * arcade.u; verticalCenter: parent.verticalCenter } text: s.total === 1 ? qsTr("1 game") : qsTr("%1 games").arg(s.total); visible: s.total > 0; size: 17 * arcade.u; color: Theme.dim }
    }

    // the chosen game
    Column {
        id: about
        visible: arcade.now !== null
        x: 72 * arcade.u; y: 168 * arcade.u
        width: parent.width * 0.62
        spacing: 26 * arcade.u
        readonly property string name: arcade.now ? arcade.now.name : ""
        readonly property bool dots: /^[ -~]+$/.test(name) && name.length <= 26
        Caps { text: arcade.now ? arcade.now.source : ""; size: 17 * arcade.u; color: Theme.redHi }
        DotMatrix { visible: about.dots; text: about.name; pitch: Math.min(11, about.width / arcade.u / Math.max(1, about.name.length * 6)) * arcade.u }
        Words { visible: !about.dots; width: parent.width; text: about.name; size: 60 * arcade.u; lineHeight: 1.05; font.weight: Font.DemiBold; maximumLineCount: 2; elide: Text.ElideRight }
        Caps { text: arcade.now ? arcade.now.facts.join("  ·  ") : ""; size: 17 * arcade.u }
        Item { width: 1; height: 2 * arcade.u }
        Row {
            spacing: 16 * arcade.u
            Pill { size: 22 * arcade.u; glyph: "play"; text: qsTr("Play"); kind: "red"; activeFocusOnTab: false; onClicked: app.play(arcade.now.ident) }
            Pill { size: 22 * arcade.u; glyph: "list"; text: qsTr("Menu"); activeFocusOnTab: false; onClicked: arcade.menu = true }
        }
    }

    // all of them
    GridView {
        id: grid
        x: 56 * arcade.u
        y: 566 * arcade.u
        width: parent.width - 2 * x; height: parent.height - y
        clip: true
        focus: !arcade.menu
        topMargin: 22 * arcade.u; bottomMargin: 90 * arcade.u
        readonly property int across: Math.max(3, Math.floor(width / (222 * arcade.u)))
        cellWidth: Math.floor(width / across); cellHeight: Math.round((cellWidth - 32 * arcade.u) * 1.5 + 32 * arcade.u)
        model: s.games
        keyNavigationWraps: false
        highlightMoveDuration: 160
        preferredHighlightBegin: 0; preferredHighlightEnd: cellHeight + 30 * arcade.u
        highlightRangeMode: GridView.ApplyRange
        boundsBehavior: Flickable.StopAtBounds
        property string held                                        // stay on the same game when the list is sorted anew
        onCurrentIndexChanged: if (arcade.now) held = arcade.now.ident
        onModelChanged: { const i = s.games.findIndex(g => g.ident === held); currentIndex = s.games.length ? Math.max(0, i) : -1 }
        delegate: Item {
            id: cell
            required property var modelData
            required property int index
            readonly property bool on: GridView.isCurrentItem
            width: grid.cellWidth; height: grid.cellHeight
            z: on ? 2 : 0
            Rectangle {
                id: card
                anchors { fill: parent; margins: 16 * arcade.u }
                radius: 18 * arcade.u
                color: Theme.card
                scale: cell.on ? 1.07 : 1
                Behavior on scale { NumberAnimation { duration: 140; easing.type: Easing.OutCubic } }
                Image {
                    id: art
                    anchors.fill: parent
                    source: cell.modelData.cover
                    sourceSize: Qt.size(400, 600)
                    asynchronous: true
                    fillMode: Image.PreserveAspectCrop
                    visible: status === Image.Ready
                }
                Column {
                    visible: !art.visible
                    anchors { fill: parent; margins: 18 * arcade.u }
                    Item {
                        width: parent.width; height: parent.height * 0.62
                        Picture { visible: cell.modelData.icon.startsWith("/"); anchors.centerIn: parent; size: 84 * arcade.u; source: cell.modelData.icon; glyph: "gamepad" }
                        DotMatrix { visible: !cell.modelData.icon.startsWith("/"); anchors.centerIn: parent; glyph: "gamepad"; pitch: 8 * arcade.u; color: Theme.faint }
                    }
                    Words { width: parent.width; height: parent.height * 0.38; text: cell.modelData.name; size: 18 * arcade.u; font.weight: Font.DemiBold; verticalAlignment: Text.AlignBottom; maximumLineCount: 3; elide: Text.ElideRight }
                }
                // rounded corners without an effect: a frame in the colour of the background
                Canvas {
                    id: corners
                    anchors.fill: parent
                    visible: art.visible
                    onWidthChanged: requestPaint()
                    onPaint: {
                        const c = getContext("2d"), r = card.radius
                        c.reset(); c.fillStyle = "#000000"; c.fillRect(0, 0, width, height)
                        c.globalCompositeOperation = "destination-out"; c.beginPath(); c.roundedRect(0, 0, width, height, r, r); c.fill()
                    }
                }
                Rectangle { anchors { fill: parent; margins: -5 * arcade.u } radius: card.radius + 5 * arcade.u; color: "transparent"; border.width: Math.max(2, 3 * arcade.u); border.color: Theme.paper; visible: cell.on }
                Rectangle { visible: cell.on; anchors { horizontalCenter: parent.horizontalCenter; bottom: parent.top; bottomMargin: 10 * arcade.u } width: 7 * arcade.u; height: width; radius: width / 2; color: Theme.red }
            }
            MouseArea {
                anchors.fill: card
                hoverEnabled: true
                cursorShape: Qt.PointingHandCursor
                Accessible.role: Accessible.Button
                Accessible.name: cell.modelData.name
                onClicked: { if (cell.on) app.play(cell.modelData.ident); else grid.currentIndex = cell.index }
            }
        }
        Keys.onPressed: e => {
            if (e.key === Qt.Key_Return || e.key === Qt.Key_Enter) { if (arcade.now) app.play(arcade.now.ident) }
            else if (e.key === Qt.Key_Escape) { if (s.query) app.search(""); else arcade.menu = true }
            else if (e.key === Qt.Key_Menu || e.key === Qt.Key_F1) arcade.menu = true
            else if (e.key === Qt.Key_PageDown || e.key === Qt.Key_Tab) app.turn(1)
            else if (e.key === Qt.Key_PageUp || e.key === Qt.Key_Backtab) app.turn(-1)
            else if (e.key === Qt.Key_F5) app.refresh()
            else if (e.key === Qt.Key_Backspace) app.search(s.query.slice(0, -1))
            else if (e.text.length === 1 && e.text >= " " && !(e.modifiers & (Qt.ControlModifier | Qt.AltModifier))) app.search(s.query + e.text)
            else return
            e.accepted = true
        }
    }
    Rectangle { anchors { left: parent.left; right: parent.right; bottom: parent.bottom } height: 120 * arcade.u; gradient: Gradient { GradientStop { position: 0; color: "#00000000" } GradientStop { position: 0.7; color: "#e6000000" } } }

    // nothing here yet
    Column {
        visible: s.games.length === 0
        anchors.centerIn: parent
        spacing: 34 * arcade.u
        width: 760 * arcade.u
        DotMatrix { anchors.horizontalCenter: parent.horizontalCenter; glyph: "gamepad"; pitch: 14 * arcade.u; color: Theme.faint; visible: !s.loading }
        Spinner { anchors.horizontalCenter: parent.horizontalCenter; size: 80 * arcade.u; visible: s.loading }
        Words { width: parent.width; horizontalAlignment: Text.AlignHCenter; size: 24 * arcade.u; color: Theme.dim; text: s.loading ? qsTr("Looking for games") : s.query !== "" ? qsTr("Nothing is called “%1”").arg(s.query) : qsTr("No games yet. Get some in Steam or the App Store, and they show up here by themselves.") }
        Row {
            visible: !s.loading && s.query === ""
            anchors.horizontalCenter: parent.horizontalCenter
            spacing: 16 * arcade.u
            Pill { size: 20 * arcade.u; text: qsTr("Open Steam"); kind: "red"; onClicked: app.menu("store") }
            Pill { size: 20 * arcade.u; text: qsTr("Open the App Store"); onClicked: app.menu("apps") }
        }
    }

    // what the buttons do
    component Hint: Row {
        id: hint
        property string key
        property string text
        readonly property var sony: ({ A: "cross", B: "", X: "", Y: "" })
        anchors.verticalCenter: parent?.verticalCenter
        spacing: 10 * arcade.u
        Rectangle {
            width: Math.max(height, cap.implicitWidth + 18 * arcade.u); height: 32 * arcade.u; radius: height / 2
            color: "transparent"; border.width: Math.max(1, 2 * arcade.u); border.color: Theme.dim
            Body { id: cap; anchors.centerIn: parent; text: hint.key; size: 15 * arcade.u; font.weight: Font.DemiBold }
        }
        Body { anchors.verticalCenter: parent.verticalCenter; visible: hint.text !== ""; text: hint.text; size: 17 * arcade.u; color: Theme.dim }
    }
    Row {
        id: hints
        readonly property bool pad: s.brand !== ""
        readonly property var names: s.brand === "sony" ? { a: "✕", b: "○", start: "OPTIONS" } : s.brand === "nintendo" ? { a: "B", b: "A", start: "+" } : s.brand ? { a: "A", b: "B", start: "MENU" } : { a: "ENTER", b: "ESC", start: "F1" }
        anchors { right: parent.right; rightMargin: 72 * arcade.u; bottom: parent.bottom; bottomMargin: 30 * arcade.u }
        spacing: 34 * arcade.u
        Hint { key: hints.names.a; text: arcade.menu ? qsTr("Choose") : qsTr("Play") }
        Hint { key: hints.names.b; text: qsTr("Back"); visible: arcade.menu || s.query !== "" }
        Hint { key: hints.names.start; text: qsTr("Menu"); visible: !arcade.menu }
    }

    // the menu
    Rectangle {
        anchors.fill: parent
        color: "#b3000000"
        opacity: arcade.menu ? 1 : 0
        visible: opacity > 0
        Behavior on opacity { NumberAnimation { duration: 160 } }
        MouseArea { anchors.fill: parent; onClicked: arcade.menu = false }
        Rectangle {
            anchors { right: parent.right; top: parent.top; bottom: parent.bottom; margins: 26 * arcade.u }
            width: 520 * arcade.u
            radius: 34 * arcade.u
            color: Theme.panel; border.width: 1; border.color: Theme.line
            transform: Translate { x: arcade.menu ? 0 : 60 * arcade.u; Behavior on x { NumberAnimation { duration: 200; easing.type: Easing.OutCubic } } }
            MouseArea { anchors.fill: parent }
            DotMatrix { x: 40 * arcade.u; y: 44 * arcade.u; text: "MENU"; pitch: 5 * arcade.u }
            ListView {
                id: choices
                anchors { fill: parent; margins: 20 * arcade.u; topMargin: 120 * arcade.u; bottomMargin: 90 * arcade.u }
                focus: arcade.menu
                clip: true
                keyNavigationWraps: true
                boundsBehavior: Flickable.StopAtBounds
                model: [
                    { id: "steam", glyph: "monitor", name: qsTr("Steam Big Picture") }, { id: "store", glyph: "store", name: qsTr("Get games in Steam") },
                    { id: "epic", glyph: "download", name: qsTr("Epic, GOG and Amazon games") }, { id: "fortnite", glyph: "bolt", name: qsTr("Fortnite Setup") }, { id: "apps", glyph: "bag", name: qsTr("App Store") },
                    { id: "autostart", glyph: "power", name: qsTr("Open when the computer starts"), on: s.autostart },
                    { id: "suspend", glyph: "moon", name: qsTr("Sleep") }, { id: "reboot", glyph: "restart", name: qsTr("Restart") }, { id: "poweroff", glyph: "power", name: qsTr("Turn off") }, { id: "leave", glyph: "logout", name: qsTr("Back to the desktop") }
                ]
                function go(what) { if (what === "leave") app.quit(); else { app.menu(what); if (what !== "autostart") arcade.menu = false } }
                delegate: Rectangle {
                    id: choice
                    required property var modelData
                    required property int index
                    readonly property bool on: ListView.isCurrentItem
                    width: ListView.view.width; height: 72 * arcade.u; radius: 22 * arcade.u
                    color: on ? Theme.paper : "transparent"
                    Item { width: 78 * arcade.u; height: parent.height; DotMatrix { anchors.centerIn: parent; glyph: choice.modelData.glyph; pitch: 3 * arcade.u; color: choice.on ? Theme.ink : Theme.text } }
                    Body { x: 80 * arcade.u; anchors.verticalCenter: parent.verticalCenter; width: parent.width - x - 60 * arcade.u; text: choice.modelData.name; size: 22 * arcade.u; color: choice.on ? Theme.ink : Theme.text; font.weight: Font.Medium }
                    Rectangle { visible: choice.modelData.on !== undefined; anchors { right: parent.right; rightMargin: 28 * arcade.u; verticalCenter: parent.verticalCenter } width: 14 * arcade.u; height: width; radius: width / 2; color: choice.modelData.on ? Theme.red : Theme.faint }
                    MouseArea { anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onEntered: choices.currentIndex = choice.index; onClicked: choices.go(choice.modelData.id); Accessible.role: Accessible.Button; Accessible.name: choice.modelData.name }
                }
                Keys.onPressed: e => {
                    if (e.key === Qt.Key_Return || e.key === Qt.Key_Enter) go(model[currentIndex].id)
                    else if (e.key === Qt.Key_Escape || e.key === Qt.Key_Menu || e.key === Qt.Key_F1) arcade.menu = false
                    else return
                    e.accepted = true
                }
            }
        }
    }
    onMenuChanged: { if (menu) { choices.currentIndex = 0; choices.forceActiveFocus() } else grid.forceActiveFocus() }

    // a game is starting
    Rectangle {
        anchors.fill: parent
        color: "#f2000000"
        opacity: s.starting !== "" ? 1 : 0
        visible: opacity > 0
        Behavior on opacity { NumberAnimation { duration: 220 } }
        MouseArea { anchors.fill: parent; hoverEnabled: true }
        Column {
            anchors.centerIn: parent
            spacing: 44 * arcade.u
            Image { anchors.horizontalCenter: parent.horizontalCenter; source: s.picture.indexOf(":") > 0 ? s.picture : ""; width: 240 * arcade.u; height: 360 * arcade.u; fillMode: Image.PreserveAspectFit; visible: status === Image.Ready }
            DotMatrix { anchors.horizontalCenter: parent.horizontalCenter; visible: /^[ -~]{1,30}$/.test(s.starting); text: s.starting; pitch: Math.min(8, 1400 / Math.max(1, s.starting.length * 6)) * arcade.u }
            Body { anchors.horizontalCenter: parent.horizontalCenter; visible: !/^[ -~]{1,30}$/.test(s.starting); text: s.starting; size: 48 * arcade.u; font.weight: Font.DemiBold }
            Row {
                id: track
                property int step: 0
                anchors.horizontalCenter: parent.horizontalCenter
                spacing: 9 * arcade.u
                Timer { interval: 45; repeat: true; running: s.starting !== ""; onTriggered: track.step = (track.step + 1) % 50 }
                Repeater { model: 40; Rectangle { required property int index; readonly property int behind: track.step - index; width: 8 * arcade.u; height: width; radius: width / 2; color: behind === 0 ? Theme.red : behind > 0 && behind < 9 ? Theme.text : Theme.off; opacity: behind > 0 && behind < 9 ? 1 - behind * 0.1 : 1 } }
            }
        }
    }

    // controller
    Connections {
        target: app
        function onPad(name) {
            if (s.starting !== "") return
            if (arcade.menu) {
                if (name === "up") choices.decrementCurrentIndex(); else if (name === "down") choices.incrementCurrentIndex()
                else if (name === "a") choices.go(choices.model[choices.currentIndex].id)
                else if (name === "b" || name === "start") arcade.menu = false
                return
            }
            if (name === "left") grid.moveCurrentIndexLeft(); else if (name === "right") grid.moveCurrentIndexRight()
            else if (name === "up") grid.moveCurrentIndexUp(); else if (name === "down") grid.moveCurrentIndexDown()
            else if (name === "a" && arcade.now) app.play(arcade.now.ident)
            else if (name === "b" && s.query) app.search("")
            else if (name === "l") app.turn(-1); else if (name === "r") app.turn(1)
            else if (name === "start" || name === "guide") arcade.menu = true
        }
    }
}
