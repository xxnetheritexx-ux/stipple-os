pragma Singleton
import QtQuick

// Every colour, font and radius used by the desktop and the apps.
QtObject {
    readonly property color bg: "#000000"
    readonly property color panel: "#0c0c0e"
    readonly property color card: "#161618"
    readonly property color cardHi: "#212124"
    readonly property color cardPress: "#2b2b2f"
    readonly property color line: "#28282c"
    readonly property color text: "#f2f1ee"
    readonly property color dim: "#96959a"
    readonly property color faint: "#57565c"
    readonly property color off: "#2c2c30"          // a dot that is not lit
    readonly property color red: "#e01b24"
    readonly property color redHi: "#f23a42"
    readonly property color paper: "#eceae5"        // a tile that is switched on
    readonly property color paperHi: "#ffffff"
    readonly property color ink: "#0b0b0c"
    readonly property color inkDim: "#6a6863"
    readonly property color inkOff: "#c4c1ba"
    readonly property color good: "#8fd19e"
    readonly property color warn: "#f2b84b"

    readonly property string sans: "Inter"
    readonly property string mono: "Space Mono"

    readonly property int radius: 20
    readonly property int radiusSmall: 12
    readonly property int quick: 120
    readonly property int slow: 260
}
