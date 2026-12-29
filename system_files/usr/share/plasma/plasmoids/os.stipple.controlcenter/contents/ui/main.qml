import QtQuick
import QtQuick.Layouts
import org.kde.plasma.plasmoid
import org.kde.plasma.core as PlasmaCore
import org.kde.notificationmanager as NM
import os.stipple.kit

PlasmoidItem {
    id: root
    property string view: "controls"            // or "news": calendar and notifications
    property string page: ""                    // a detail page, such as "Wifi"

    preferredRepresentation: compactRepresentation
    hideOnWindowDeactivate: true
    Plasmoid.icon: "preferences-system"
    toolTipMainText: Qt.locale().toString(Now.date, Locale.LongFormat)
    toolTipSubText: history.unreadNotificationsCount > 0 ? history.unreadNotificationsCount + " new" : ""

    onExpandedChanged: { if (!root.expanded) { root.page = ""; history.lastRead = undefined } }

    function show(what) {
        if (expanded && view === what && page === "") { expanded = false; return }
        view = what; page = ""; expanded = true
    }

    NM.Settings { id: settings }
    NM.Notifications {
        id: history
        showExpired: true
        showDismissed: true
        showJobs: settings.jobsInNotifications
        sortMode: NM.Notifications.SortByDate
        groupMode: NM.Notifications.GroupDisabled
        urgencies: NM.Notifications.CriticalUrgency | NM.Notifications.NormalUrgency | NM.Notifications.LowUrgency
    }
    readonly property alias history: history
    readonly property alias settings: settings
    readonly property bool quiet: !isNaN(settings.notificationsInhibitedUntil?.getTime()) && settings.notificationsInhibitedUntil.getTime() > Now.date.getTime()

    compactRepresentation: Item {
        id: bar
        implicitWidth: row.implicitWidth + 12
        Layout.preferredWidth: implicitWidth
        Layout.minimumWidth: implicitWidth
        Row {
            id: row
            anchors.centerIn: parent
            height: parent.height
            spacing: 4
            Repeater {
                model: ["controls", "clock", "news"]
                Item {
                    id: part
                    required property string modelData
                    readonly property bool lit: root.expanded && root.view === (modelData === "clock" ? "news" : modelData)
                    width: (modelData === "clock" ? face.width : 18) + 18
                    height: row.height
                    DotMatrix {
                        id: face
                        anchors.centerIn: parent
                        visible: part.modelData === "clock"
                        text: Now.time; pitch: 2; accented: ":"
                    }
                    DotMatrix {
                        anchors.centerIn: parent
                        visible: part.modelData !== "clock"
                        glyph: part.modelData === "controls" ? "sliders" : root.quiet ? "bell-off" : "bell"
                        pitch: 2
                        color: part.lit && part.modelData === "controls" ? Theme.red : area.containsMouse ? "#ffffff" : Theme.text
                    }
                    Rectangle {
                        visible: part.modelData === "news" && root.history.unreadNotificationsCount > 0 && !root.quiet
                        x: part.width - 13; y: part.height / 2 - 11
                        width: 6; height: 6; radius: 3; color: Theme.red
                    }
                    Rectangle {
                        visible: part.lit && part.modelData !== "clock"
                        anchors { bottom: parent.bottom; horizontalCenter: parent.horizontalCenter }
                        width: 26; height: 2; color: Theme.red
                    }
                    MouseArea {
                        id: area
                        anchors.fill: parent
                        hoverEnabled: true
                        cursorShape: Qt.PointingHandCursor
                        Accessible.role: Accessible.Button
                        Accessible.name: ({ controls: "Quick settings", clock: "Calendar", news: "Notifications" })[part.modelData]
                        onClicked: root.show(part.modelData === "clock" ? "news" : part.modelData)
                    }
                }
            }
        }
    }

    fullRepresentation: FocusScope {
        id: full
        implicitWidth: 560
        implicitHeight: Math.min(body.item?.implicitHeight ?? 600, Screen.desktopAvailableHeight - 90)
        Layout.preferredWidth: implicitWidth; Layout.minimumWidth: implicitWidth; Layout.maximumWidth: implicitWidth
        Layout.preferredHeight: implicitHeight; Layout.minimumHeight: implicitHeight; Layout.maximumHeight: implicitHeight
        focus: true
        Keys.onEscapePressed: { if (root.page !== "") root.page = ""; else root.expanded = false }
        Loader {
            id: body
            anchors.fill: parent
            focus: true
            source: root.page !== "" ? "pages/" + root.page + ".qml" : root.view === "news" ? "News.qml" : "Controls.qml"
        }
    }
}
