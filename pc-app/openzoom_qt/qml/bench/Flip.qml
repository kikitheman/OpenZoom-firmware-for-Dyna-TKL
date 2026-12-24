import QtQuick
import QtQuick.Templates as C

// On or off. The slider follows a spring; the diamond in it is full when on, so the state does not hang on colour alone.
C.Switch {
    id: f
    property string show: ""
    readonly property bool hot: enabled && (hovered || show === "hover")
    implicitWidth: 42; implicitHeight: 24; hoverEnabled: true; focusPolicy: Qt.StrongFocus
    opacity: enabled ? 1 : 0.42
    HoverHandler { cursorShape: Qt.PointingHandCursor }
    background: null
    indicator: Rectangle { width: 42; height: 24; radius: 12; color: f.checked ? Ui.accent : Ui.groove
        Behavior on color { ColorAnimation { duration: Ui.quickOut } }
        Rectangle { id: k; width: 18 + (f.down || f.show === "press" ? 3 : 0); height: 18; radius: 9; y: 3; x: f.checked ? parent.width - width - 3 : 3
            color: Ui.light ? "#ffffff" : f.checked ? "#0f2a22" : "#e9ecec"; border.width: f.hot ? 1 : 0; border.color: Ui.a(Ui.ink, 0.35)
            Behavior on x { enabled: Ui.moves; SpringAnimation { spring: Ui.spring; damping: Ui.damping; epsilon: 0.2 } }
            Behavior on width { NumberAnimation { duration: Ui.press } }
            Lamp { anchors.centerIn: parent; s: 5.5; fill: f.checked ? 1 : 0; c: f.checked ? (Ui.light ? Ui.accent : Ui.accent) : "#7d8685" } } }
    contentItem: null
    Ring { on: f.visualFocus || f.show === "focus"; radius: 15 }
}
