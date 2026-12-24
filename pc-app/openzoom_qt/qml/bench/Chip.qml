import QtQuick

// One job in the picker: a small key.
Item {
    id: k
    property string text: ""
    property bool on: false
    property bool can: true
    property string show: ""
    signal clicked()
    readonly property bool hot: can && (ma.containsMouse || show === "hover")
    readonly property bool low: can && (ma.pressed || show === "press")
    readonly property color face: on ? Ui.accent : Ui.glass ? (Ui.light ? (hot ? "#f2ffffff" : "#b8ffffff") : hot ? "#38ffffff" : "#1fffffff") : Ui.light ? (hot ? "#ffffff" : Ui.cap) : hot ? "#4a5255" : "#3a4144"
    width: Math.max(38, t.implicitWidth + 22); height: 33
    opacity: can ? 1 : 0.42
    Accessible.role: Accessible.Button; Accessible.name: text; Accessible.checked: on; Accessible.onPressAction: if (can) clicked()
    Rectangle { visible: !Ui.glass || k.on; anchors.fill: parent; radius: 6; color: k.on ? Qt.darker(Ui.accent, 1.35) : Ui.light ? "#bdc3c1" : "#1b1d1f" }
    Rectangle { width: parent.width; height: parent.height - (Ui.glass && !k.on ? 0 : 3); y: k.low ? 2 : 0; radius: 6; color: k.face; border.width: Ui.glass && !k.on ? 1 : 0; border.color: Ui.hair
        Behavior on y { NumberAnimation { duration: Ui.press } }
        Behavior on color { ColorAnimation { duration: Ui.press } }
        Tx { id: t; anchors.centerIn: parent; text: k.text; font.pixelSize: Ui.small; font.weight: k.on ? Font.DemiBold : Font.Medium; color: k.on ? Ui.accentInk : Ui.light ? Ui.capInk : "#e8ecec"; Accessible.ignored: true } }
    MouseArea { id: ma; anchors.fill: parent; enabled: k.can; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: k.clicked() }
    Ring { on: k.show === "focus"; gap: 2 }
}
