pragma Singleton
import QtQuick

// One clock for everything on screen. Changes once a minute, and catches up within a second after sleep.
QtObject {
    id: now
    property date date: new Date()
    readonly property bool h24: Qt.locale().timeFormat(Locale.ShortFormat).toLowerCase().indexOf("a") < 0
    readonly property string time: Qt.formatTime(date, h24 ? "HH:mm" : "h:mm AP").split(" ")[0]
    readonly property string day: Qt.locale().toString(date, "ddd d MMM")
    readonly property Timer ticker: Timer {
        interval: 1000; repeat: true; running: true
        onTriggered: {
            const d = new Date()
            if (d.getMinutes() !== now.date.getMinutes() || Math.abs(d - now.date) > 60000) now.date = d
        }
    }
}
