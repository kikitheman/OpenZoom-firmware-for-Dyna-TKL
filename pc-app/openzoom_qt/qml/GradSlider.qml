import QtQuick

// A slider with a gradient fill and a round knob. While dragged it shows the dragged value (`shown`) and reports it (moved);
// `value` itself is only set by the owner, so it keeps following the owner's value after the drag.
Item {
    id: s
    property real from: 0
    property real to: 100
    property real value: 50
    signal moved(real value)
    implicitWidth: 240
    implicitHeight: 26
    property real dragValue: 0
    readonly property bool dragging: drag.pressed
    readonly property real shown: dragging ? dragValue : value
    readonly property real pos: Math.max(0, Math.min(1, (shown - from) / (to - from)))
    Rectangle { id: track; anchors.verticalCenter: parent.verticalCenter; width: parent.width; height: 6; radius: 3; color: Theme.trough }
    Rectangle { anchors.verticalCenter: parent.verticalCenter; width: Math.max(6, (parent.width - 18) * s.pos + 9); height: 6; radius: 3
        color: Theme.accent }
    Rectangle { id: knob; x: (parent.width - width) * s.pos; anchors.verticalCenter: parent.verticalCenter; width: 18; height: 18; radius: 9
        scale: drag.pressed ? 1.18 : drag.containsMouse ? 1.08 : 1
        Behavior on scale { NumberAnimation { duration: Theme.d(120) } }
        color: Theme.fg }
    MouseArea { id: drag; anchors.fill: parent; hoverEnabled: true
        function setFrom(x) { var p = Math.max(0, Math.min(1, (x - 9) / (width - 18))); s.dragValue = s.from + p * (s.to - s.from); s.moved(s.dragValue) }
        onPressed: (m) => setFrom(m.x)
        onPositionChanged: (m) => { if (pressed) setFrom(m.x) } }
}
