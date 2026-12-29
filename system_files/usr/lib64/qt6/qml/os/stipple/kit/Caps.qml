import QtQuick

// Small spaced capitals, used for labels.
Text {
    property real size: 10
    color: Theme.dim
    font.family: Theme.mono
    font.pixelSize: Math.max(1, Math.round(size))
    font.letterSpacing: size * 0.09
    font.capitalization: Font.AllUppercase
    textFormat: Text.PlainText
    elide: Text.ElideRight
}
