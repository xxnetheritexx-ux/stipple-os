pragma Singleton
import QtQuick
import org.kde.plasma.plasma5support as P5Support

// Start a program from a widget. Arguments are fixed strings written in this project, never text from outside.
P5Support.DataSource {
    id: source
    engine: "executable"
    connectedSources: []
    function start(command) { connectSource(command) }
    onNewData: (name, data) => disconnectSource(name)
}
