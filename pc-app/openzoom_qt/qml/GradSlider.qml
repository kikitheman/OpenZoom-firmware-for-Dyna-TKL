import QtQuick

// A slider with a gradient fill and a round knob. While dragged it shows the dragged value (`shown`) and reports it (moved);
// `value` itself is only set by the owner, so it keeps following the owner's value after the drag.
Item {
    id: s
    property real from: 0
    property real to: 100
    property real value: 50
    property string label: ""
    activeFocusOnTab: true
    Accessible.role: Accessible.Slider
    Accessible.name: label
    Keys.onLeftPressed: moved(Math.max(from, value - Math.max(1, (to - from) / 50)))
    Keys.onRightPressed: moved(Math.min(to, value + Math.max(1, (to - from) / 50)))
    Rectangle { anchors.fill: parent; anchors.margins: -2; radius: Theme.r; color: "transparent"; border.width: 2; border.color: Theme.accent; visible: s.activeFocus }
    signal moved(real value)
    implicitWidth: 240
    implicitHeight: 26
    property real dragValue: 0
    readonly property bool dragging: drag.pressed
    readonly property real shown: dragging ? dragValue : value
    readonly property real pos: Math.max(0, Math.min(1, (shown - from) / (to - from)))
    Rectangle { id: track; anchors.verticalCenter: parent.verticalCenter; width: parent.width; height: 4; radius: 2; color: Theme.trough }
    Rectangle { anchors.verticalCenter: parent.verticalCenter; width: Math.max(6, (parent.width - 16) * s.pos + 8); height: 4; radius: 2
        color: Theme.accent }
    Rectangle { id: knob; x: (parent.width - width) * s.pos; anchors.verticalCenter: parent.verticalCenter; width: 16; height: 16; radius: Theme.r + 2
        color: Theme.accent; border.width: drag.containsMouse || drag.pressed ? 2 : 0; border.color: Theme.fg }
    MouseArea { id: drag; anchors.fill: parent; hoverEnabled: true
        function setFrom(x) { var p = Math.max(0, Math.min(1, (x - 8) / (width - 16))); s.dragValue = s.from + p * (s.to - s.from); s.moved(s.dragValue) }
        onPressed: (m) => setFrom(m.x)
        onPositionChanged: (m) => { if (pressed) setFrom(m.x) } }
}
