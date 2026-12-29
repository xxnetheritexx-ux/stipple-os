import QtQuick

Text {
    property real size: 13
    color: Theme.text
    font.family: Theme.sans
    font.pixelSize: Math.max(1, Math.round(size))
    textFormat: Text.PlainText
    elide: Text.ElideRight
}
