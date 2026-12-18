import QtQuick

// The switch. The knob is a pill with a left and a right edge: the edge in the direction of travel moves first, the other
// catches up, so it stretches while it slides and lands round.
// A click only asks (toggled): the owner changes `checked`, so a binding such as checked: backend.something keeps
// following the value (a refused change, or one made elsewhere, shows as it really is).
Item {
    id: t
    property bool checked: false
    signal toggled(bool value)
    implicitWidth: 50
    activeFocusOnTab: true
    Accessible.role: Accessible.CheckBox
    Accessible.checkable: true
    Accessible.checked: checked
    Accessible.name: "Switch"
    Accessible.onToggleAction: t.toggled(!t.checked)
    Keys.onSpacePressed: t.toggled(!t.checked)
    Rectangle { anchors.fill: parent; anchors.margins: -3; radius: height / 2; color: "transparent"; border.width: 2; border.color: Theme.accent; visible: t.activeFocus }
    implicitHeight: 28
    readonly property real pad: 3
    readonly property real kd: height - pad * 2
    property real a: pad                                       // left edge of the knob (set by place(); a binding here would be broken by the first assignment)
    property real b: pad + kd                                  // right edge
    Behavior on a { NumberAnimation { duration: Theme.d(t.checked ? 300 : 190); easing.type: Easing.OutCubic } }
    Behavior on b { NumberAnimation { duration: Theme.d(t.checked ? 190 : 300); easing.type: Easing.OutCubic } }
    // both edges are set explicitly from the new state; the Behaviors animate them, the leading edge faster
    function place() { a = checked ? width - pad - kd : pad; b = checked ? width - pad : pad + kd }
    onCheckedChanged: place()
    Component.onCompleted: place()

    Rectangle {
        anchors.fill: parent
        radius: height / 2
        color: t.checked ? Theme.accent : Theme.trough
        Behavior on color { ColorAnimation { duration: Theme.d(180) } }
    }
    Rectangle {
        x: t.a; y: t.pad; width: Math.max(t.kd, t.b - t.a); height: t.kd; radius: height / 2
        color: t.checked ? Theme.accentFg : Theme.knob
        Behavior on color { ColorAnimation { duration: Theme.d(180) } }
    }
    MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: t.toggled(!t.checked) }
}
