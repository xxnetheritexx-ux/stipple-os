import QtQuick
import QtQuick.Layouts
import Qt.labs.folderlistmodel
import org.kde.coreaddons as KCoreAddons
import org.kde.kirigami as Kirigami
import org.kde.plasma.private.sessions as Sessions
import os.stipple.kit
import os.stipple.shell

FocusScope {
    id: menu
    implicitWidth: 640
    implicitHeight: Math.min(690, Screen.desktopAvailableHeight - 120)
    Layout.preferredWidth: implicitWidth; Layout.minimumWidth: implicitWidth; Layout.maximumWidth: implicitWidth
    Layout.preferredHeight: implicitHeight; Layout.minimumHeight: implicitHeight; Layout.maximumHeight: implicitHeight
    readonly property bool searching: root.query !== ""

    KCoreAddons.KUser { id: person }
    Sessions.SessionManagement { id: session }
    // this file is there when the computer also has Windows (stipple-boot.service)
    FolderListModel { id: other; folder: "file:///run/stipple"; nameFilters: ["windows"]; showDirs: false; readonly property bool here: count > 0 && folder.toString().endsWith("/run/stipple") }
    Connections { target: root; function onExpandedChanged() { if (root.expanded) { box.text = ""; box.input.forceActiveFocus() } more.shut() } }

    Field {
        id: box
        anchors { left: parent.left; right: parent.right; top: parent.top }
        glyph: "search"; placeholder: "Search apps, files and settings"
        focus: true
        implicitHeight: 48
        onEdited: { root.query = text.trim(); if (root.query !== "") hits.currentIndex = 0 }
        onAccepted: { if (menu.searching && hits.count > 0) root.launch(hits.model, Math.max(0, hits.currentIndex)) }
        input.Keys.onPressed: e => {
            if (e.key === Qt.Key_Escape) { if (text !== "") text = ""; else root.expanded = false; e.accepted = true }
            else if (menu.searching && e.key === Qt.Key_Down) { hits.incrementCurrentIndex(); e.accepted = true }
            else if (menu.searching && e.key === Qt.Key_Up) { hits.decrementCurrentIndex(); e.accepted = true }
        }
    }

    // --- pinned and recent ---
    Item {
        id: home
        anchors { left: parent.left; right: parent.right; top: box.bottom; topMargin: 18; bottom: foot.top; bottomMargin: 12 }
        visible: !menu.searching && !root.allApps
        DotMatrix { id: pinnedTitle; x: 6; y: 6; text: "Pinned"; pitch: 2.5 }
        Pill { anchors { right: parent.right; verticalCenter: pinnedTitle.verticalCenter } text: "All apps"; size: 12; glyph: "list"; onClicked: root.allApps = true }
        GridView {
            id: pinned
            anchors { left: parent.left; right: parent.right; top: pinnedTitle.bottom; topMargin: 18 }
            height: Math.min(contentHeight, cellHeight * 3)
            cellWidth: Math.floor(width / 6); cellHeight: 98
            clip: true
            interactive: contentHeight > height
            model: root.pinned
            delegate: AppTile { list: root.pinned; width: pinned.cellWidth; height: pinned.cellHeight }
        }
        Body { visible: pinned.count === 0; anchors { top: pinnedTitle.bottom; topMargin: 24 } x: 6; text: "Right-click any app to pin it here"; color: Theme.dim }
        DotMatrix { id: recentTitle; x: 6; anchors { top: pinned.bottom; topMargin: 18 } text: "Recent"; pitch: 2.5; visible: recentList.count > 0 }
        GridView {
            id: recentList
            anchors { left: parent.left; right: parent.right; top: recentTitle.bottom; topMargin: 12; bottom: parent.bottom }
            cellWidth: Math.floor(width / 2); cellHeight: 52
            clip: true
            interactive: false
            model: root.recent
            delegate: AppRow { list: root.recent; width: recentList.cellWidth - 6; height: 48; visible: y + height <= recentList.height }
        }
    }

    // --- every app, A to Z ---
    Item {
        anchors.fill: home
        visible: !menu.searching && root.allApps
        RoundButton { id: back; width: 36; height: 36; glyph: "chevron-left"; label: "Back"; onClicked: root.allApps = false }
        DotMatrix { anchors { left: back.right; leftMargin: 14; verticalCenter: back.verticalCenter } text: "All apps"; pitch: 2.5 }
        ListView {
            id: every
            anchors { left: parent.left; right: parent.right; top: back.bottom; topMargin: 12; bottom: parent.bottom }
            clip: true
            model: root.allApps ? root.everything : null
            boundsBehavior: Flickable.StopAtBounds
            section.property: "group"
            section.delegate: Item {
                required property string section
                width: every.width; height: 34
                DotMatrix { x: 14; anchors.verticalCenter: parent.verticalCenter; text: parent.section; pitch: 2; color: Theme.redHi }
            }
            delegate: AppRow { list: root.everything; width: every.width - 16; height: 46 }
            Bar { target: every; parent: every }
        }
    }

    // --- search ---
    ListView {
        id: hits
        anchors.fill: home
        visible: menu.searching
        clip: true
        model: root.results
        boundsBehavior: Flickable.StopAtBounds
        section.property: "group"
        section.delegate: Caps { required property string section; text: section; leftPadding: 14; topPadding: 10; bottomPadding: 6 }
        delegate: AppRow { list: hits.model; width: hits.width - 16; height: 50; current: ListView.isCurrentItem }
        Bar { target: hits; parent: hits }
        Body { anchors.centerIn: parent; visible: hits.count === 0 && !patience.running; text: "Nothing found for “" + root.query + "”"; color: Theme.dim }
        Timer { id: patience; interval: 700; running: false }
        Connections { target: root; function onQueryChanged() { patience.restart() } }
    }

    // --- person and power ---
    Item {
        id: foot
        anchors { left: parent.left; right: parent.right; bottom: parent.bottom }
        height: 52
        Rectangle { width: parent.width; height: 1; color: Theme.line }
        Card {
            anchors { left: parent.left; bottom: parent.bottom }
            width: who.implicitWidth + 64; height: 42; radius: 21; clickable: true; base: "transparent"
            Accessible.name: "Account settings"
            onClicked: { root.expanded = false; Run.start("systemsettings kcm_users") }
            Rectangle { x: 5; anchors.verticalCenter: parent.verticalCenter; width: 32; height: 32; radius: 16; color: Theme.cardHi; DotMatrix { anchors.centerIn: parent; glyph: "user"; pitch: 2 } }
            Body { id: who; x: 48; anchors.verticalCenter: parent.verticalCenter; text: person.fullName || person.loginName; font.weight: Font.DemiBold }
        }
        Row {
            anchors { right: parent.right; bottom: parent.bottom }
            spacing: 8
            RoundButton { width: 42; height: 42; glyph: "lock"; label: "Lock"; onClicked: { root.expanded = false; session.lock() } }
            RoundButton { width: 42; height: 42; glyph: "moon"; label: "Sleep"; visible: session.canSuspend; onClicked: { root.expanded = false; session.suspend() } }
            RoundButton { width: 42; height: 42; glyph: "windows"; label: "Restart into Windows"; visible: other.here; onClicked: { root.expanded = false; Run.start("stipple boot windows") } }
            RoundButton { width: 42; height: 42; glyph: "restart"; label: "Restart"; onClicked: { root.expanded = false; session.requestReboot() } }
            RoundButton { width: 42; height: 42; glyph: "power"; label: "Shut down"; tint: Theme.redHi; onClicked: { root.expanded = false; session.requestShutdown() } }
        }
    }

    component AppTile: Card {
        id: tile
        required property var model
        required property int index
        property var list
        clickable: true
        base: "transparent"
        color: pressed ? Theme.cardPress : hovered || activeFocus ? Theme.cardHi : "transparent"
        radius: 16
        Accessible.name: model.display || ""
        onClicked: m => { if (m && m.button === Qt.RightButton) more.open(tile, list, index, model); else root.launch(list, index) }
        Kirigami.Icon { anchors { horizontalCenter: parent.horizontalCenter; top: parent.top; topMargin: 14 } width: 42; height: 42; source: tile.model.decoration; animated: false }
        Body { anchors { left: parent.left; right: parent.right; margins: 1; bottom: parent.bottom; bottomMargin: 12 } horizontalAlignment: Text.AlignHCenter; text: tile.model.display || ""; size: 11.5; fontSizeMode: Text.HorizontalFit; minimumPixelSize: 10 }
    }
    component AppRow: Card {
        id: line
        required property var model
        required property int index
        property var list
        property bool current: false
        clickable: true
        base: "transparent"
        color: pressed ? Theme.cardPress : hovered || activeFocus || current ? Theme.cardHi : "transparent"
        radius: 12
        Accessible.name: model.display || ""
        onClicked: m => { if (m && m.button === Qt.RightButton) more.open(line, list, index, model); else root.launch(list, index) }
        Kirigami.Icon { id: picture; x: 12; anchors.verticalCenter: parent.verticalCenter; width: 28; height: 28; source: line.model.decoration; animated: false }
        Column {
            anchors { left: picture.right; leftMargin: 14; right: parent.right; rightMargin: 10; verticalCenter: parent.verticalCenter }
            spacing: 2
            Body { width: parent.width; text: line.model.display || "" }
            Body { width: parent.width; visible: text !== "" && text !== line.model.display && line.height > 47; text: line.model.description || ""; size: 11; color: Theme.dim }
        }
    }

    // --- right-click menu ---
    MouseArea { anchors.fill: parent; visible: more.visible; acceptedButtons: Qt.AllButtons; onPressed: more.shut() }
    Rectangle {
        id: more
        visible: false
        property var entries: []
        property var from: null
        property int row: -1
        width: 230; height: options.height + 16; radius: 14
        color: Theme.cardHi; border.width: 1; border.color: "#3a3a3f"
        function shut() { visible = false }
        function open(item, list, index, model) {
            const all = [], id = model.favoriteId, pins = root.pinned
            if (id && pins) all.push(pins.isFavorite(id) ? { text: "Unpin from Start", run: () => pins.removeFavorite(id) } : { text: "Pin to Start", run: () => pins.addFavorite(id) })
            if (model.hasActionList) for (const a of model.actionList || [])
                if (a.text && !a.subActions && a.type !== "title" && a.type !== "separator" && !/favorite/i.test(a.actionId || ""))
                    all.push({ text: a.text, run: () => { if (list.trigger(index, a.actionId, a.actionArgument)) root.expanded = false } })
            if (!all.length) return
            entries = all.slice(0, 9)
            const p = item.mapToItem(menu, item.width / 2, item.height / 2)
            x = Math.min(menu.width - width, Math.max(0, p.x)); y = Math.min(menu.height - (entries.length * 38 + 16), Math.max(0, p.y))
            visible = true
        }
        Column {
            id: options
            x: 8; y: 8
            Repeater {
                model: more.entries
                Card {
                    id: option
                    required property var modelData
                    width: more.width - 16; height: 38; radius: 9; clickable: true; base: Theme.cardHi
                    color: hovered ? "#3a3a40" : base
                    Accessible.name: modelData.text
                    onClicked: { more.shut(); modelData.run() }
                    Body { x: 12; width: parent.width - 20; anchors.verticalCenter: parent.verticalCenter; text: option.modelData.text; size: 12.5 }
                }
            }
        }
    }
}
