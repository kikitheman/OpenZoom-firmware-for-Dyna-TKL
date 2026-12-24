import QtQuick

// Three diamonds that fill one after the other: something is under way. Stands still when nothing may move.
Row {
    id: r
    property bool on: true
    property color c: Ui.accentText
    property real s: 5.5
    property int step: 0
    spacing: 1
    Timer { running: r.on && r.visible; repeat: true; interval: 260; onTriggered: r.step = (r.step + 1) % 4 }
    Repeater { model: 3; Lamp { s: r.s; c: r.c; fill: !Ui.moves ? (index < 2 ? 1 : 0) : index < r.step ? 1 : 0 } }
}
