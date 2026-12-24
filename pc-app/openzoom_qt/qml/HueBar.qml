import QtQuick

// A strip of all hues (0 to 255).
Rectangle {
    id: h
    property real value: 0
    signal moved(int v)
    implicitWidth: 220; implicitHeight: 14; radius: 7
    opacity: enabled ? 1 : 0.5
    activeFocusOnTab: true
    Accessible.role: Accessible.Slider; Accessible.name: "Hue"
    Keys.onLeftPressed: moved(Math.max(0, value - 4))
    Keys.onRightPressed: moved(Math.min(255, value + 4))
    // the colours themselves, not decoration
    gradient: Gradient { orientation: Gradient.Horizontal
        GradientStop { position: 0.00; color: "#d64545" } GradientStop { position: 0.17; color: "#d6c945" } GradientStop { position: 0.33; color: "#45c945" }
        GradientStop { position: 0.50; color: "#45c9c9" } GradientStop { position: 0.67; color: "#4556d6" } GradientStop { position: 0.83; color: "#c945c9" } GradientStop { position: 1.00; color: "#d64545" } }
    Rectangle { anchors.fill: parent; anchors.margins: -5; radius: 10; color: "transparent"; border.width: 2; border.color: Theme.accent; visible: h.activeFocus }
    Rectangle { x: (parent.width - 8) * h.value / 255; y: -4; width: 8; height: 22; radius: 4; color: Theme.fg; border.color: Theme.bg }
    MouseArea { anchors.fill: parent; anchors.topMargin: -6; anchors.bottomMargin: -6
        function at(x) { return Math.round(255 * Math.max(0, Math.min(1, x / width))) }
        onPressed: (m) => h.moved(at(m.x))
        onPositionChanged: (m) => { if (pressed) h.moved(at(m.x)) } }
}
