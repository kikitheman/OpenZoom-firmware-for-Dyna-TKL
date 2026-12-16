import QtQuick

// A short line that appears after a keyboard action and fades after a few seconds.
Text {
    id: n
    property bool ok: true
    function show(t, good) { text = t; ok = good; opacity = 1; hide.restart() }
    opacity: 0
    color: ok ? Theme.good : Theme.bad
    font.pixelSize: Theme.fs(13)
    wrapMode: Text.WordWrap
    Behavior on opacity { NumberAnimation { duration: Theme.d(300) } }
    Timer { id: hide; interval: 4000; onTriggered: n.opacity = 0 }
}
