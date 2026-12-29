import QtQuick
import QtQuick.Layouts
import org.kde.plasma.plasmoid
import org.kde.plasma.core as PlasmaCore
import org.kde.plasma.private.kicker as Kicker
import os.stipple.kit

PlasmoidItem {
    id: root
    property string query: ""
    property bool allApps: false

    preferredRepresentation: compactRepresentation
    hideOnWindowDeactivate: true
    toolTipMainText: "Start"
    toolTipSubText: ""
    Plasmoid.icon: "start-here"
    onExpandedChanged: if (!root.expanded) { root.query = ""; root.allApps = false }

    readonly property var pinned: apps.favoritesModel
    property var everything: null
    readonly property var results: search.count > 0 ? search.modelForRow(0) : null

    Kicker.RootModel {
        id: apps
        autoPopulate: true
        appletInterface: root
        appNameFormat: 0
        flat: true
        sorted: true
        showSeparators: false
        showTopLevelItems: true
        showAllApps: true
        showAllAppsCategorized: false
        showRecentApps: false
        showRecentDocs: false
        showPowerSession: false
        showFavoritesPlaceholder: false
        onCountChanged: root.findAll()
        Component.onCompleted: {
            favoritesModel.initForClient("os.stipple.launcher.pinned")
            if (!Plasmoid.configuration.pinnedOnce) {
                if (favoritesModel.count < 1) favoritesModel.portOldFavorites(Plasmoid.configuration.pinned)
                Plasmoid.configuration.pinnedOnce = true
            }
            root.findAll()
        }
    }
    function findAll() {
        for (let i = 0; i < apps.count; i++) {
            const m = apps.modelForRow(i)
            if (m && m.description === "KICKER_ALL_MODEL") { everything = m; return }
        }
    }
    Kicker.RunnerModel {
        id: search
        query: root.query
        appletInterface: root
        mergeResults: true
        favoritesModel: apps.favoritesModel
        onRequestUpdateQuery: q => root.query = q
    }
    Kicker.RecentUsageModel { id: recent; favoritesModel: apps.favoritesModel; shownItems: Kicker.RecentUsageModel.AppsAndDocs }
    readonly property alias recent: recent

    function launch(model, index, action, argument) {
        if (model.trigger(index, action || "", argument ?? null) !== false) expanded = false
    }

    compactRepresentation: MouseArea {
        id: button
        hoverEnabled: true
        cursorShape: Qt.PointingHandCursor
        Layout.minimumWidth: height
        Layout.preferredWidth: height
        Accessible.role: Accessible.Button
        Accessible.name: "Start"
        property bool was: false
        onPressed: was = root.expanded
        onClicked: root.expanded = !was
        Rectangle { anchors { fill: parent; margins: 1 } radius: 12; color: root.expanded ? "#2d2d31" : button.containsMouse ? "#313136" : "transparent" }
        DotMatrix { anchors.centerIn: parent; glyph: "apps"; pitch: button.height / 14; color: root.expanded ? Theme.redHi : Theme.text }
    }
    fullRepresentation: Menu { focus: true }
}
