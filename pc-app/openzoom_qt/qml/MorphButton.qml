import QtQuick

// A button that becomes its own progress bar: press it, it narrows to a bar and fills, then turns back into a button that
// says how it went.
Item {
    id: b
    property string text: "Go"
    property real progress: 0
    property string resultText: ""
    property bool resultOk: true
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
        radius: Math.min(10 + (height / 2 - 10) * b.k, height / 2)
        // flat, calm fill: the accent itself with only a faint lift at the top; hover brightens, press darkens, disabled is the accent washed into the background
        readonly property color base: b.k > 0.5 ? Theme.trough : b.mode === "result" ? (b.resultOk ? Theme.good : Theme.bad)
            : !b.enabled ? Qt.tint(Theme.panel, Qt.rgba(Theme.accent.r, Theme.accent.g, Theme.accent.b, 0.28))
            : mouse.pressed ? Qt.darker(Theme.accent, 1.15) : mouse.containsMouse ? Qt.lighter(Theme.accent, 1.10) : Theme.accent
        gradient: Gradient {
            GradientStop { position: 0; color: Qt.lighter(shape.base, b.enabled ? 1.05 : 1.0) }
            GradientStop { position: 1; color: shape.base }
        }
        border.width: 1
        border.color: b.k > 0.5 || !b.enabled ? "transparent" : Qt.rgba(1, 1, 1, 0.16)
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
            color: b.mode === "result" ? Theme.accentFg : b.enabled ? Theme.accentFg : Qt.tint(Theme.dim, Qt.rgba(Theme.accent.r, Theme.accent.g, Theme.accent.b, 0.25))
            font.family: Theme.family; font.pixelSize: Theme.fs(14); font.weight: Font.DemiBold; font.letterSpacing: 0.2
        }
    }
    MouseArea { id: mouse; anchors.fill: parent; hoverEnabled: true; enabled: b.enabled && b.mode === "idle"
        cursorShape: Qt.PointingHandCursor; onClicked: b.clicked() }
}
