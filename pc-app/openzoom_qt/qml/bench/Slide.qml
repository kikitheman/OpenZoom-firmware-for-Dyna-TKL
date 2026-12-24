import QtQuick
import QtQuick.Templates as C

// A slider. moved(v): while it is dragged (the drawing follows at once); finished(v): when it is let go.
C.Slider {
    id: s
    property string show: ""
    property var strip: null                    // a Gradient for the whole length, for colours
    property color bead: "transparent"          // with a strip: the colour in the handle
    signal finished(real v)
    readonly property bool hot: enabled && (hovered || pressed || show === "hover" || show === "press")
    implicitHeight: 28; implicitWidth: 220; hoverEnabled: true; focusPolicy: Qt.StrongFocus
    opacity: enabled ? 1 : 0.42
    onPressedChanged: if (!pressed) finished(value)
    Keys.onReleased: (e) => { if (!e.isAutoRepeat && (e.key === Qt.Key_Left || e.key === Qt.Key_Right || e.key === Qt.Key_Home || e.key === Qt.Key_End)) finished(value) }
    HoverHandler { cursorShape: Qt.PointingHandCursor }
    background: Rectangle { x: 0; y: (s.height - height) / 2; width: s.width; height: s.strip ? 12 : 4; radius: height / 2; color: Ui.groove; gradient: s.strip
        Rectangle { visible: !s.strip; width: knob.x + knob.width / 2; height: parent.height; radius: 2; color: Ui.ink } }
    handle: Rectangle { id: knob; width: 22; height: 22; radius: 11; y: (s.height - height) / 2; x: s.visualPosition * (s.width - width)
        // under the finger it is exactly there; set from elsewhere it glides
        Behavior on x { enabled: !s.pressed && Ui.moves; SpringAnimation { spring: Ui.spring; damping: Ui.damping; epsilon: 0.2 } }
        scale: s.pressed || s.show === "press" ? 1.12 : 1
        Behavior on scale { NumberAnimation { duration: Ui.press } }
        gradient: Gradient { GradientStop { position: 0; color: Ui.light ? "#ffffff" : "#7a8184" } GradientStop { position: 1; color: Ui.light ? "#e4e7e6" : "#565d60" } }
        border.width: 1; border.color: s.hot ? Ui.dim : Ui.light ? "#aab1af" : "#8a9194"
        Rectangle { anchors.centerIn: parent; width: s.strip ? 12 : 2; height: s.strip ? 12 : 8; radius: s.strip ? 6 : 1; color: s.strip ? s.bead : Ui.light ? "#7d8685" : "#1b1d1e" }
        Ring { on: s.visualFocus || s.show === "focus"; radius: 14 } }
    Accessible.role: Accessible.Slider
}
