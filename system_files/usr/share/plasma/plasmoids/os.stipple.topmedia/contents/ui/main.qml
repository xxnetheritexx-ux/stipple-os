import QtQuick
import QtQuick.Layouts
import org.kde.plasma.plasmoid
import org.kde.taskmanager as TaskManager
import os.stipple.kit
import os.stipple.shell

PlasmoidItem {
    id: root
    preferredRepresentation: fullRepresentation
    readonly property string appName: {
        const i = tasks.activeTask
        return i && i.valid ? (tasks.data(i, TaskManager.AbstractTasksModel.AppName) || "") : ""
    }
    TaskManager.TasksModel {
        id: tasks
        groupMode: TaskManager.TasksModel.GroupDisabled
        sortMode: TaskManager.TasksModel.SortDisabled
        onActiveTaskChanged: root.appNameChanged()
    }
    fullRepresentation: Item {
        implicitWidth: Math.min(420, row.implicitWidth + 20)
        Layout.preferredWidth: implicitWidth
        Layout.minimumWidth: implicitWidth
        Row {
            id: row
            anchors { left: parent.left; leftMargin: 10; verticalCenter: parent.verticalCenter }
            spacing: 10
            DotMatrix { anchors.verticalCenter: parent.verticalCenter; glyph: "logo"; pitch: 2 }
            Caps { anchors.verticalCenter: parent.verticalCenter; text: root.appName || "Desktop"; size: 11; color: Theme.text; width: Math.min(implicitWidth, 170) }
            Rectangle { anchors.verticalCenter: parent.verticalCenter; visible: Media.active; width: 6; height: 6; radius: 3; color: Media.playing ? Theme.red : Theme.faint }
            Caps { anchors.verticalCenter: parent.verticalCenter; visible: Media.active; text: Media.title; size: 11; width: Math.min(implicitWidth, 180) }
        }
        MouseArea { anchors.fill: parent; enabled: Media.active; onClicked: Media.toggle() }
    }
}
