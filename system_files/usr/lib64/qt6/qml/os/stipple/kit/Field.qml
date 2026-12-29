import QtQuick

// One-line (or, with `lines`, several-line) text entry.
Rectangle {
    id: field
    property alias text: input.text
    property string placeholder
    property string glyph
    property real size: 14
    property int lines: 1
    property bool mono: false
    property bool secret: false
    readonly property alias input: input
    signal accepted()
    signal edited()

    implicitWidth: 260
    implicitHeight: lines > 1 ? Math.round(size * 1.5 * lines) + 28 : Math.round(size * 3.1)
    radius: lines > 1 ? 16 : height / 2
    color: Theme.card
    border.width: 1
    border.color: input.activeFocus ? Theme.red : Theme.line
    clip: true

    DotMatrix {
        id: icon
        x: 16
        anchors.verticalCenter: parent.verticalCenter
        visible: field.glyph !== ""
        glyph: field.glyph; pitch: Math.max(1.5, field.size / 8); color: Theme.dim
    }
    Flickable {
        id: flick
        anchors {
            fill: parent
            leftMargin: field.glyph ? icon.x + icon.width + 12 : 18; rightMargin: 18
            topMargin: field.lines > 1 ? 14 : 0; bottomMargin: field.lines > 1 ? 14 : 0
        }
        contentWidth: width
        contentHeight: Math.max(height, input.implicitHeight)
        interactive: field.lines > 1
        clip: true
        TextEdit {
            id: input
            width: parent.width
            height: parent.height
            verticalAlignment: field.lines > 1 ? TextEdit.AlignTop : TextEdit.AlignVCenter
            wrapMode: field.lines > 1 ? TextEdit.Wrap : TextEdit.NoWrap
            color: field.secret ? "transparent" : Theme.text
            selectionColor: Theme.red
            selectedTextColor: Theme.text
            selectByMouse: !field.secret
            // with a password, the letters are invisible and dots stand in for them: the cursor goes with the dots
            cursorDelegate: Rectangle {
                width: 1.5
                color: Theme.text
                visible: input.cursorVisible
                transform: Translate { x: field.secret ? input.cursorPosition * hidden.pitch - input.cursorRectangle.x : 0 }
                SequentialAnimation on opacity {
                    id: blink
                    running: input.cursorVisible; loops: Animation.Infinite
                    PropertyAction { value: 1 } PauseAnimation { duration: 550 } PropertyAction { value: 0 } PauseAnimation { duration: 450 }
                }
                Connections { target: input; function onCursorPositionChanged() { blink.restart() } }
            }
            textFormat: TextEdit.PlainText
            font.family: field.mono ? Theme.mono : Theme.sans
            font.pixelSize: field.size
            activeFocusOnTab: true
            Accessible.name: field.placeholder
            Accessible.passwordEdit: field.secret
            Keys.onReturnPressed: e => { if (field.lines > 1 && (e.modifiers & Qt.ShiftModifier)) e.accepted = false; else field.accepted() }
            Keys.onEnterPressed: field.accepted()
            Keys.onTabPressed: nextItemInFocusChain(true)?.forceActiveFocus()
            onTextChanged: field.edited()
            onCursorRectangleChanged: {
                if (cursorRectangle.y < flick.contentY) flick.contentY = cursorRectangle.y
                else if (cursorRectangle.y + cursorRectangle.height > flick.contentY + flick.height)
                    flick.contentY = cursorRectangle.y + cursorRectangle.height - flick.height
            }
        }
        DotBar {
            id: hidden
            visible: field.secret
            anchors.verticalCenter: parent.verticalCenter
            width: Math.max(1, input.text.length) * pitch
            pitch: 12; dot: 7; value: input.text.length ? 1 : 0; unlit: "transparent"
        }
        Body {
            anchors.verticalCenter: field.lines > 1 ? undefined : parent.verticalCenter
            width: parent.width
            visible: input.text === ""
            text: field.placeholder; size: field.size; color: Theme.faint
            font.family: input.font.family
        }
    }
    MouseArea { anchors.fill: parent; z: -1; cursorShape: Qt.IBeamCursor; onClicked: input.forceActiveFocus() }
}
