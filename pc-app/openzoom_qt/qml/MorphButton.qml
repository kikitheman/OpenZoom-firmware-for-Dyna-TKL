import QtQuick

// A button that becomes its own progress bar: press it, it narrows to a bar and fills, then turns back into a button that
// says how it went.
Item {
    id: b
    property string text: "Go"
    property real progress: 0
    property string resultText: ""
    property bool resultOk: true
    property bool primary: false            // true = solid accent fill for the one main action; default = dark button with a thin edge
    property string mode: "idle"            // idle | busy | result
    signal clicked()
    implicitWidth: 300
    activeFocusOnTab: true
    Accessible.role: Accessible.Button
    Accessible.name: text
    Accessible.onPressAction: if (enabled && mode === "idle") clicked()
    Keys.onSpacePressed: if (enabled && mode === "idle") clicked()
    Keys.onReturnPressed: if (enabled && mode === "idle") clicked()
    Rectangle { anchors.fill: parent; anchors.margins: -3; radius: 13; color: "transparent"; border.width: 2; border.color: Theme.fg; visible: b.activeFocus }
    implicitHeight: 46
    function begin() { mode = "busy"; resultText = "" }
    function finish(t, ok) { resultText = t; resultOk = ok; mode = "result"; hold.restart() }
    Timer { id: hold; interval: 2200; onTriggered: if (b.mode === "result") b.mode = "idle" }

    readonly property bool bar: mode === "busy"
    property real k: bar ? 1 : 0
    Behavior on k { NumberAnimation { duration: Theme.d(300); easing.type: Easing.InOutCubic } }

    Rectangle {
        id: shape
        anchors.verticalCenter: parent.verticalCenter
        anchors.horizontalCenter: parent.horizontalCenter
        width: b.width * (1 - 0.06 * b.k)
        height: b.height + (10 - b.height) * b.k
        radius: Math.min(11 + (height / 2 - 11) * b.k, height / 2)
        // dark button, thin grey edge, light text; hover lifts the fill and brightens the edge, press sinks it
        readonly property color base: b.k > 0.5 ? Theme.trough : b.mode === "result" ? (b.resultOk ? Theme.good : Theme.bad)
            : b.primary ? (!b.enabled ? Qt.tint(Theme.panel, Qt.rgba(Theme.accent.r, Theme.accent.g, Theme.accent.b, 0.28))
                : mouse.pressed ? Qt.darker(Theme.accent, 1.15) : mouse.containsMouse ? Qt.lighter(Theme.accent, 1.10) : Theme.accent)
            : mouse.pressed ? Qt.darker(Theme.btnFill, 1.4) : mouse.containsMouse && b.enabled ? Theme.btnFillHi : Theme.btnFill
        color: shape.base
        border.width: b.k > 0.5 || b.primary || b.mode === "result" ? 0 : 1
        border.color: !b.enabled ? Qt.rgba(Theme.btnEdge.r, Theme.btnEdge.g, Theme.btnEdge.b, 0.5) : mouse.containsMouse ? Theme.btnEdgeHi : Theme.btnEdge
        Behavior on color { ColorAnimation { duration: Theme.d(110) } }
        Rectangle {
            visible: b.k > 0.05
            height: parent.height; radius: height / 2; color: Theme.accent
            width: Math.max(height, parent.width * b.progress)
            Behavior on width { NumberAnimation { duration: Theme.d(180) } }
        }
        Text {
            anchors.centerIn: parent
            opacity: b.k < 0.4 ? 1 - b.k * 2.5 : 0
            text: b.mode === "result" ? b.resultText : b.text
            color: b.mode === "result" ? "#10131a" : b.primary ? (b.enabled ? Theme.accentFg : Theme.dim) : b.enabled ? Theme.fg : Theme.dim
            font.family: Theme.family; font.pixelSize: Theme.fs(14); font.weight: Font.DemiBold; font.letterSpacing: 0.2
        }
    }
    MouseArea { id: mouse; anchors.fill: parent; hoverEnabled: true; enabled: b.enabled && b.mode === "idle"
        cursorShape: Qt.PointingHandCursor; onClicked: b.clicked() }
}
