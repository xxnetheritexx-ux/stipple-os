import QtQuick
import org.kde.plasma.plasmoid
import org.kde.plasma.core as PlasmaCore
import os.stipple.kit

PlasmoidItem {
    id: root
    Plasmoid.backgroundHints: PlasmaCore.Types.NoBackground
    preferredRepresentation: fullRepresentation
    fullRepresentation: Card {
        id: card
        readonly property real u: Math.min(width / 432, height / 210)
        readonly property string digits: Now.time.padStart(5, " ")
        implicitWidth: 432; implicitHeight: 210
        radius: 26 * u

        Row {
            id: face
            anchors { horizontalCenter: parent.horizontalCenter; top: parent.top; topMargin: 28 * card.u }
            readonly property real pitch: 14.6 * card.u
            spacing: pitch * 0.62
            Repeater {
                model: 5
                Loader {
                    id: slot
                    required property int index
                    readonly property string c: card.digits[index]
                    sourceComponent: index === 2 ? colon : digit
                    Component { id: digit; DotMatrix { text: slot.c === " " ? "" : slot.c; rows: slot.c === " " ? Array(7).fill(".....") : spell(text); pitch: face.pitch; unlit: Theme.off; fill: 0.78 } }
                    Component { id: colon; DotMatrix { rows: [".", ".", "r", ".", "r", ".", "."]; pitch: face.pitch; fill: 0.78 } }
                }
            }
        }
        Caps {
            anchors { left: face.left; baseline: week.baseline }
            text: Now.day.replace(".", "")
            size: 15 * card.u; color: Theme.text
        }
        Row {
            id: week
            anchors { right: face.right; bottom: parent.bottom; bottomMargin: 26 * card.u }
            readonly property int first: Qt.locale().firstDayOfWeek
            baselineOffset: 17 * card.u
            Repeater {
                model: 7
                Rectangle {
                    required property int index
                    readonly property int weekday: (week.first + index) % 7
                    readonly property bool today: weekday === Now.date.getDay()
                    width: 24 * card.u; height: width; radius: width / 2
                    color: today ? Theme.red : "transparent"
                    Caps {
                        anchors.centerIn: parent
                        text: Qt.locale().dayName(parent.weekday, Locale.ShortFormat).charAt(0)
                        size: 12 * card.u; color: Theme.text; font.letterSpacing: 0
                    }
                }
            }
        }
    }
}
