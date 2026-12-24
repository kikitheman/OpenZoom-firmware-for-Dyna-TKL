import QtQuick

// Hue from left to right, saturation from top (full) to bottom (white), as the keyboard counts them: 0 to 255 each.
Item {
    id: c
    property int hue: 0
    property int sat: 255
    property string show: ""
    signal moved(int hue, int sat)
    signal finished()
    readonly property color now: Qt.hsva(hue / 256, sat / 255, 1, 1)
    implicitWidth: 320; implicitHeight: 132
    activeFocusOnTab: true; opacity: enabled ? 1 : 0.42
    Accessible.role: Accessible.ColorChooser; Accessible.name: "Colour, hue " + hue + ", saturation " + sat
    function go(h, s) { h = Math.max(0, Math.min(255, Math.round(h))); s = Math.max(0, Math.min(255, Math.round(s))); if (h !== hue || s !== sat) moved(h, s) }
    Keys.onPressed: (e) => { var n = e.modifiers & Qt.ShiftModifier ? 16 : 3, k = e.key
        if (k === Qt.Key_Left) go(hue - n, sat); else if (k === Qt.Key_Right) go(hue + n, sat); else if (k === Qt.Key_Up) go(hue, sat + n); else if (k === Qt.Key_Down) go(hue, sat - n); else return
        e.accepted = true }
    Keys.onReleased: (e) => { if (!e.isAutoRepeat) finished() }
    Rectangle { id: area; anchors.fill: parent; radius: Ui.r
        gradient: Gradient { orientation: Gradient.Horizontal
            GradientStop { position: 0; color: "#ff0000" } GradientStop { position: 1 / 6; color: "#ffff00" } GradientStop { position: 2 / 6; color: "#00ff00" } GradientStop { position: 3 / 6; color: "#00ffff" }
            GradientStop { position: 4 / 6; color: "#0000ff" } GradientStop { position: 5 / 6; color: "#ff00ff" } GradientStop { position: 1; color: "#ff0000" } }
        Rectangle { anchors.fill: parent; radius: parent.radius; gradient: Gradient { GradientStop { position: 0; color: "#00ffffff" } GradientStop { position: 1; color: "#ffffffff" } } }
        Rectangle { anchors.fill: parent; radius: parent.radius; color: "transparent"; border.width: 1; border.color: "#30000000" } }
    Rectangle { id: dot; width: 24; height: 24; radius: 12; color: c.now; border.width: 3; border.color: "#ffffff"
        x: c.hue / 255 * c.width - 12; y: (1 - c.sat / 255) * c.height - 12; scale: ma.pressed || c.show === "press" ? 1.15 : 1
        Behavior on scale { NumberAnimation { duration: Ui.press } }
        Behavior on x { enabled: !ma.pressed && Ui.moves; SpringAnimation { spring: Ui.spring; damping: Ui.damping; epsilon: 0.2 } }
        Behavior on y { enabled: !ma.pressed && Ui.moves; SpringAnimation { spring: Ui.spring; damping: Ui.damping; epsilon: 0.2 } }
        Rectangle { anchors.fill: parent; anchors.margins: -1; radius: 13; color: "transparent"; border.width: 1; border.color: "#60000000" } }
    MouseArea { id: ma; anchors.fill: parent; preventStealing: true; cursorShape: Qt.CrossCursor
        function to(e) { c.go(e.x / width * 255, (1 - e.y / height) * 255) }
        onPressed: (e) => { c.forceActiveFocus(); to(e) }; onPositionChanged: (e) => to(e); onReleased: c.finished() }
    Ring { on: c.activeFocus && !ma.pressed || c.show === "focus" }
}
