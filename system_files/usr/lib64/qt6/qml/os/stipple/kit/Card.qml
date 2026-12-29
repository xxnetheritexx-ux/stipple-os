import QtQuick

// A rounded surface. Set `clickable` to make it a button, `on` for the white version.
Rectangle {
    id: card
    property bool clickable: false
    property bool on: false
    property color base: on ? Theme.paper : Theme.card
    readonly property bool hovered: mouse.containsMouse
    readonly property alias pressed: mouse.pressed
    signal clicked(var mouse)

    radius: Theme.radius
    color: !clickable || !enabled ? base
         : on ? (mouse.pressed ? Theme.inkOff : hovered ? Theme.paperHi : base)
              : (mouse.pressed ? Theme.cardPress : hovered || activeFocus ? Theme.cardHi : base)
    border.width: activeFocus && clickable ? 1 : 0
    border.color: Theme.red
    opacity: enabled ? 1 : 0.45
    activeFocusOnTab: clickable
    Behavior on color { ColorAnimation { duration: Theme.quick } }
    Keys.onReturnPressed: if (clickable) clicked(null)
    Keys.onEnterPressed: if (clickable) clicked(null)
    Keys.onSpacePressed: if (clickable) clicked(null)
    Accessible.role: clickable ? Accessible.Button : Accessible.Pane
    Accessible.onPressAction: if (clickable) clicked(null)

    MouseArea {
        id: mouse
        anchors.fill: parent
        enabled: card.clickable
        hoverEnabled: card.clickable
        cursorShape: Qt.PointingHandCursor
        acceptedButtons: Qt.LeftButton | Qt.RightButton
        onClicked: m => card.clicked(m)
    }
}
