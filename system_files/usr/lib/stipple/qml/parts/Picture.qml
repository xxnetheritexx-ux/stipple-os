import QtQuick
import os.stipple.kit

// An app's own icon, or a dot glyph on a dark tile when it has none.
Item {
    id: picture
    property string source                      // a file path or an address
    property string glyph: "package"
    property real size: 64
    implicitWidth: size
    implicitHeight: size
    Image {
        id: image
        anchors.fill: parent
        source: picture.source === "" ? "" : picture.source.startsWith("/") ? "file://" + encodeURI(picture.source).replace(/#/g, "%23").replace(/\?/g, "%3F") : picture.source
        sourceSize: Qt.size(picture.size * 2, picture.size * 2)
        fillMode: Image.PreserveAspectFit
        asynchronous: true
        cache: false
        visible: status === Image.Ready
    }
    Rectangle {
        anchors.fill: parent
        visible: !image.visible
        radius: width * 0.26
        color: Theme.card
        border.width: 1
        border.color: Theme.line
        DotMatrix { anchors.centerIn: parent; glyph: picture.glyph; pitch: Math.max(1.5, picture.size / 19) }
    }
}
