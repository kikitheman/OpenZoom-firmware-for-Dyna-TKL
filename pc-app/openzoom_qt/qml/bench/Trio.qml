import QtQuick

// The three lamps tell what goes on between the app and the keyboard. Connecting: one light runs to and fro. Saving: from the middle
// outwards. All three flash when it is done. At rest they are on (connected) or off. a, b, c: 0..1 for each; flash: 0..1 on top.
Item {
    id: t
    property bool connecting: false
    property bool saving: false
    property bool on: false
    readonly property bool moves: { backend.animations; return !board.still }
    property bool seen: true                    // nothing moves when nobody looks
    readonly property bool playing: search || save.running
    property bool search: false                 // the light runs; it always ends at a side, even when connecting took no time
    property real p: 0                          // where the running light is: 0..2
    property real mid: 1
    property real out: 1
    property real flash: 0
    readonly property real rest: on ? 1 : 0
    function lamp(i) {
        if (search || connecting) return t.moves ? 0.1 + 0.9 * Math.max(0, 1 - Math.abs(i - p) / 0.95) : i < 2 ? 1 : 0
        return save.running ? (i === 1 ? mid : out) : rest }
    readonly property real a: lamp(0)
    readonly property real b: lamp(1)
    readonly property real c: lamp(2)
    onSavingChanged: if (saving && !search && seen && t.moves && !save.running) save.start()
    onConnectingChanged: look()
    Component.onCompleted: look()
    function look() { if (!connecting || search || !seen || !t.moves) return; save.stop(); done.stop(); flash = 0; p = 0; search = true; run.start() }
    NumberAnimation { id: run; target: t; property: "p"; from: 0; to: 2; duration: 480; easing.type: Easing.InOutSine
        onFinished: { if (t.connecting && t.seen && t.moves) { to = 2 - to; from = 2 - to; start(); return } from = 0; to = 2; t.search = false; if (t.on) done.start() } }
    // a save often takes only a few milliseconds: it is always shown once in full, and again as long as it lasts
    SequentialAnimation { id: save
        ParallelAnimation { NumberAnimation { target: t; property: "mid"; from: 1; to: 0.1; duration: 120 } NumberAnimation { target: t; property: "out"; from: 1; to: 0.1; duration: 120 } }
        NumberAnimation { target: t; property: "mid"; to: 1; duration: 200; easing.type: Easing.OutCubic }
        NumberAnimation { target: t; property: "out"; to: 1; duration: 220; easing.type: Easing.OutCubic }
        PauseAnimation { duration: 60 }
        onFinished: if (t.saving && t.seen) save.start(); else done.start() }
    SequentialAnimation { id: done
        NumberAnimation { target: t; property: "flash"; to: 1; duration: 110; easing.type: Easing.OutCubic }
        NumberAnimation { target: t; property: "flash"; to: 0; duration: 420; easing.type: Easing.InOutSine } }
}
