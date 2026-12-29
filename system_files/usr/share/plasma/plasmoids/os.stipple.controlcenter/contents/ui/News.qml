import QtQuick
import org.kde.notificationmanager as NM
import os.stipple.kit

// Calendar on top, notifications below.
Item {
    id: news
    implicitHeight: 700
    property int shift: 0                         // months away from today
    readonly property date month: new Date(Now.date.getFullYear(), Now.date.getMonth() + shift, 1)
    readonly property int lead: (month.getDay() - Qt.locale().firstDayOfWeek + 7) % 7
    readonly property int days: new Date(month.getFullYear(), month.getMonth() + 1, 0).getDate()
    readonly property int weeks: Math.ceil((lead + days) / 7)

    Connections { target: root; function onExpandedChanged() { news.shift = 0 } }

    /// "14:05" today, "28 Dec" before
    function when(date) {
        const words = Qt.locale()
        return date.toDateString() === Now.date.toDateString() ? words.toString(date, words.timeFormat(Locale.ShortFormat)) : words.toString(date, "d MMM")
    }

    Card {
        id: calendar
        width: parent.width
        height: 104 + news.weeks * 32
        DotMatrix { id: name; x: 22; y: 22; text: Qt.locale("en_US").toString(news.month, "MMMM"); pitch: 3; MouseArea { anchors.fill: parent; onClicked: news.shift = 0 } }
        Caps { anchors { left: name.right; leftMargin: 14; bottom: name.bottom; bottomMargin: -2 } text: news.month.getFullYear(); size: 12 }
        Row {
            anchors { right: parent.right; rightMargin: 16; verticalCenter: name.verticalCenter }
            spacing: 8
            RoundButton { width: 34; height: 34; glyph: "chevron-left"; label: "Previous month"; onClicked: news.shift-- }
            RoundButton { width: 34; height: 34; glyph: "chevron-right"; label: "Next month"; onClicked: news.shift++ }
        }
        Grid {
            id: grid
            anchors { left: parent.left; right: parent.right; margins: 16; top: name.bottom; topMargin: 18 }
            columns: 7
            readonly property real cell: width / 7
            Repeater {
                model: 7
                Caps { required property int index; width: grid.cell; height: 26; horizontalAlignment: Text.AlignHCenter; text: Qt.locale().dayName((Qt.locale().firstDayOfWeek + index) % 7, Locale.ShortFormat).slice(0, 2) }
            }
            Repeater {
                model: 42
                Item {
                    id: day
                    required property int index
                    readonly property int number: index - news.lead + 1
                    readonly property bool inside: number >= 1 && number <= news.days
                    readonly property bool today: inside && news.shift === 0 && number === Now.date.getDate()
                    width: grid.cell; height: 32
                    visible: index < news.weeks * 7
                    Rectangle { anchors.centerIn: parent; width: 29; height: 29; radius: 15; color: Theme.red; visible: day.today }
                    Body { anchors.centerIn: parent; visible: day.inside; text: day.number; size: 12; font.weight: day.today ? Font.Bold : Font.Medium; color: day.today ? "#ffffff" : Theme.text }
                }
            }
        }
    }

    Item {
        id: head
        anchors { left: parent.left; right: parent.right; top: calendar.bottom; topMargin: 14 }
        height: 40
        DotMatrix { x: 6; anchors.verticalCenter: parent.verticalCenter; text: "Notifications"; pitch: 2.5 }
        Row {
            anchors { right: parent.right; verticalCenter: parent.verticalCenter }
            spacing: 8
            Pill {
                text: "Do not disturb"; size: 12; glyph: root.quiet ? "bell-off" : "bell"; kind: root.quiet ? "paper" : "plain"
                onClicked: {
                    if (root.quiet) { root.settings.notificationsInhibitedUntil = undefined; root.settings.revokeApplicationInhibitions() }
                    else { const d = new Date(); d.setFullYear(d.getFullYear() + 1); root.settings.notificationsInhibitedUntil = d }
                    root.settings.save()
                }
            }
            Pill { text: "Clear"; size: 12; visible: list.count > 0; onClicked: root.history.clear(NM.Notifications.ClearExpired) }
        }
    }
    ListView {
        id: list
        anchors { left: parent.left; right: parent.right; top: head.bottom; topMargin: 8; bottom: parent.bottom }
        clip: true
        spacing: 8
        boundsBehavior: Flickable.StopAtBounds
        model: root.expanded ? root.history : null
        delegate: Card {
            id: note
            required property var model
            required property int index
            width: list.width - (scroll.visible ? 14 : 0)
            height: words.height + 30
            radius: 18
            clickable: true
            Accessible.name: model.summary
            onClicked: { if (model.hasDefaultAction) root.history.invokeDefaultAction(root.history.index(index, 0), NM.Notifications.Close) }
            Column {
                id: words
                anchors { left: parent.left; leftMargin: 18; right: shut.left; rightMargin: 8; verticalCenter: parent.verticalCenter }
                spacing: 5
                Row {
                    spacing: 8
                    Rectangle { anchors.verticalCenter: parent.verticalCenter; width: 6; height: 6; radius: 3; color: note.model.read || note.model.expired ? Theme.faint : Theme.red }
                    Caps { text: (note.model.applicationName || "System") + "   " + news.when(note.model.created) }
                }
                Body { width: parent.width; text: note.model.summary || ""; font.weight: Font.DemiBold }
                Body { width: parent.width; visible: text !== ""; text: (note.model.body || "").replace(/<[^>]*>/g, ""); size: 12; color: Theme.dim; wrapMode: Text.Wrap; maximumLineCount: 3 }
                DotBar { width: parent.width; visible: note.model.type === NM.Notifications.JobType && note.model.jobState !== NM.Notifications.JobStateStopped; value: (note.model.percentage || 0) / 100; height: 12; head: Theme.red }
            }
            RoundButton { id: shut; anchors { right: parent.right; rightMargin: 12; verticalCenter: parent.verticalCenter } width: 30; height: 30; pitch: 1.5; glyph: "cross"; label: "Dismiss"; visible: note.model.closable; onClicked: root.history.close(root.history.index(note.index, 0)) }
        }
        Bar { id: scroll; target: list; parent: list }
        Column {
            anchors.centerIn: parent
            visible: list.count === 0
            spacing: 14
            DotMatrix { anchors.horizontalCenter: parent.horizontalCenter; glyph: "check"; pitch: 5; color: Theme.faint }
            Body { text: "All caught up"; color: Theme.dim }
        }
    }
}
