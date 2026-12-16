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
        gradient: Gradient {
            GradientStop { position: 0; color: b.k > 0.5 ? Theme.trough : b.mode === "result" ? (b.resultOk ? Theme.good : Theme.bad) : !b.enabled ? Qt.darker(Theme.accent, 2.2) : mouse.pressed ? Theme.accentLo : mouse.containsMouse ? Qt.lighter(Theme.accentHi, 1.1) : Theme.accentHi }
            GradientStop { position: 1; color: b.k > 0.5 ? Theme.trough : b.mode === "result" ? (b.resultOk ? Theme.good : Theme.bad) : !b.enabled ? Qt.darker(Theme.accent, 2.4) : mouse.pressed ? Qt.darker(Theme.accentLo, 1.12) : Theme.accentLo }
        }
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
            color: b.enabled || b.mode === "result" ? Theme.accentFg : Theme.dim
            font.family: Theme.family; font.pixelSize: Theme.fs(15); font.bold: true
        }
    }
    MouseArea { id: mouse; anchors.fill: parent; hoverEnabled: true; enabled: b.enabled && b.mode === "idle"
        cursorShape: Qt.PointingHandCursor; onClicked: b.clicked() }
}
