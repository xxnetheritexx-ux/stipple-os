import QtQuick
import QtQuick.Window
import "Glyphs.js" as G

// Draws dots on a grid: text in the dot font, one named glyph, or any list of equally long strings.
Item {
    id: root

    property string text: ""
    property string glyph: ""
    property var rows: glyph ? (G.glyphs[glyph] || []) : spell(text)
    property bool small: false              // 3x5 digits instead of 5x7 letters
    property real pitch: 3                  // distance from dot to dot
    property real fill: 0.8                 // dot size as a share of the pitch
    property int gap: 1                     // empty columns between letters
    property color color: Theme.text
    property color accent: Theme.red
    property color unlit: "transparent"     // set a colour to show the dots that are off
    property string accented: ""            // characters drawn in the accent colour

    readonly property int columns: rows.length ? rows[0].length : 0
    readonly property real ratio: Screen.devicePixelRatio || 1
    readonly property real step: Math.max(1, Math.round(pitch * ratio)) / ratio
    readonly property real dot: step * fill
    readonly property bool full: unlit.a > 0
    readonly property var cells: {
        const out = []
        for (let y = 0; y < rows.length; y++)
            for (let x = 0; x < rows[y].length; x++)
                if (full || rows[y][x] !== ".") out.push([x, y, rows[y][x]])
        return out
    }

    function spell(t) {
        const font = small ? G.small : G.font, height = small ? 5 : 7, out = Array(height).fill("")
        const letters = t.toUpperCase()
        for (let i = 0; i < letters.length; i++) {
            const c = letters[i]
            const shape = c === " " ? Array(height).fill("...") : (font[c] || font["?"] || Array(height).fill("..."))
            for (let r = 0; r < height; r++)
                out[r] += (i ? ".".repeat(gap) : "") + (accented.indexOf(c) >= 0 ? shape[r].replace(/#/g, "r") : shape[r])
        }
        return out
    }

    implicitWidth: Math.max(0, columns * step - (step - dot))
    implicitHeight: Math.max(0, rows.length * step - (step - dot))
    Accessible.role: Accessible.StaticText
    Accessible.name: text

    Repeater {
        model: root.cells.length
        Rectangle {
            required property int index
            readonly property var cell: root.cells[index] || [0, 0, "."]
            x: cell[0] * root.step
            y: cell[1] * root.step
            width: root.dot
            height: width
            radius: width * root.ratio < 2 ? 0 : width / 2
            color: cell[2] === "#" ? root.color : cell[2] === "r" ? root.accent
                 : cell[2] === "o" ? Qt.rgba(root.color.r, root.color.g, root.color.b, root.color.a * 0.45) : root.unlit
        }
    }
}
