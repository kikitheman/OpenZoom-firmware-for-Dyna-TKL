import QtQuick

// The switch. The knob is a pill with a left and a right edge: the edge in the direction of travel moves first, the other
// catches up, so it stretches while it slides and lands round.
// A click only asks (toggled): the owner changes `checked`, so a binding such as checked: backend.something keeps
// following the value (a refused change, or one made elsewhere, shows as it really is).
Item {
    id: t
    property bool checked: false
    property string label: "Switch"
    signal toggled(bool value)
    implicitWidth: 38
    activeFocusOnTab: true
    Accessible.role: Accessible.CheckBox
    Accessible.checkable: true
    Accessible.checked: checked
    Accessible.name: label
    Accessible.onToggleAction: t.toggled(!t.checked)
    Keys.onSpacePressed: t.toggled(!t.checked)
    Rectangle { anchors.fill: parent; anchors.margins: -3; radius: height / 2; color: "transparent"; border.width: 2; border.color: Theme.accent; visible: t.activeFocus }
    implicitHeight: 22
    readonly property real pad: 3
    readonly property real kd: height - pad * 2
    property real a: pad                                       // left edge of the knob (set by place(); a binding here would be broken by the first assignment)
    property real b: pad + kd                                  // right edge
    Behavior on a { NumberAnimation { duration: Theme.d(t.checked ? 160 : 110); easing.type: Easing.OutCubic } }
    Behavior on b { NumberAnimation { duration: Theme.d(t.checked ? 110 : 160); easing.type: Easing.OutCubic } }
    // both edges are set explicitly from the new state; the Behaviors animate them, the leading edge faster
    function place() { a = checked ? width - pad - kd : pad; b = checked ? width - pad : pad + kd }
    onCheckedChanged: place()
    Component.onCompleted: place()

    Rectangle {
        anchors.fill: parent
        radius: height / 2
        color: t.checked ? Theme.accent : Theme.glass ? Theme.trough : "transparent"
        border.width: 1; border.color: t.checked ? Theme.accent : Theme.glass ? Theme.border : Theme.dim
        Behavior on color { ColorAnimation { duration: Theme.d(120) } }
    }
    Rectangle {
        x: t.a; y: t.pad; width: Math.max(t.kd, t.b - t.a); height: t.kd; radius: height / 2
        color: Theme.glass ? "#ffffff" : t.checked ? Theme.accentFg : Theme.dim
        Behavior on color { ColorAnimation { duration: Theme.d(120) } }
    }
    MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: t.toggled(!t.checked) }
}
