import QtQuick
import os.stipple.kit

// The frame around every detail page: back arrow, dot title, optional switch, scrolling content.
Item {
    id: page
    property string title
    property bool switchable: false
    property bool checked: false
    property string settingsModule               // a System Settings page to link to
    default property alias content: column.data
    signal toggled(bool checked)

    implicitHeight: 660
    RoundButton { id: back; width: 38; height: 38; glyph: "chevron-left"; label: "Back"; focus: true; onClicked: root.page = "" }
    DotMatrix { anchors { left: back.right; leftMargin: 16; verticalCenter: back.verticalCenter } text: page.title; pitch: 3 }
    Toggle { anchors { right: parent.right; rightMargin: 4; verticalCenter: back.verticalCenter } visible: page.switchable; checked: page.checked; label: page.title; onToggled: c => page.toggled(c) }
    Flickable {
        id: flick
        anchors { left: parent.left; right: parent.right; top: back.bottom; topMargin: 16; bottom: more.visible ? more.top : parent.bottom; bottomMargin: more.visible ? 12 : 0 }
        contentHeight: column.height
        clip: true
        boundsBehavior: Flickable.StopAtBounds
        Column { id: column; width: flick.width - (bar.visible ? 14 : 0); spacing: 4 }
        Bar { id: bar; target: flick; parent: flick }
    }
    Pill {
        id: more
        anchors { left: parent.left; right: parent.right; bottom: parent.bottom }
        visible: page.settingsModule !== ""
        text: "More settings"
        onClicked: { root.expanded = false; page.openSettings() }
    }
    function openSettings() { settingsRunner.item.start("systemsettings " + settingsModule) }
    Loader { id: settingsRunner; source: "Launch.qml" }
}
