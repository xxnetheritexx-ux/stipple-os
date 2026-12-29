pragma Singleton
import QtQuick
import org.kde.plasma.private.mpris as Mpris

// Whatever is playing right now, from any app.
QtObject {
    id: media
    readonly property var player: model.currentPlayer
    readonly property bool active: !!player && (player.track || "") !== ""
    readonly property bool playing: active && player.playbackStatus === Mpris.PlaybackStatus.Playing
    readonly property string title: player?.track ?? ""
    readonly property string artist: player?.artist ?? ""
    readonly property string app: player?.identity ?? ""
    readonly property url cover: player?.artUrl ?? ""
    readonly property real length: player?.length ?? 0
    readonly property bool canNext: player?.canGoNext ?? false
    readonly property bool canPrevious: player?.canGoPrevious ?? false
    property real position: 0

    function toggle() { player?.PlayPause() }
    function next() { player?.Next() }
    function previous() { player?.Previous() }
    function seek(share) { if (player?.canSeek && length > 0) { player.position = share * length; position = share * length } }

    readonly property var model: Mpris.Mpris2Model {}
    readonly property Timer ticker: Timer {
        interval: 1000; repeat: true; triggeredOnStart: true; running: media.playing
        onTriggered: { media.player.updatePosition(); media.position = media.player.position }
    }
    readonly property Connections follow: Connections {
        target: media.player
        ignoreUnknownSignals: true
        function onPositionChanged() { media.position = media.player.position }
        function onTrackChanged() { media.position = 0 }
    }
}
