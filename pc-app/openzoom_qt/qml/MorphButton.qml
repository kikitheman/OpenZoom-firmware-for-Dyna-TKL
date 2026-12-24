import QtQuick

// A button. begin() turns it into its own progress bar, finish() shows for a moment how it went.
Item {
    id: b
    property string text: "Go"
    property real progress: 0
    property string resultText: ""
    property bool resultOk: true
    property bool primary: false            // filled: the one main action of a page
    property string mode: "idle"            // idle | busy | result
    signal clicked()
    implicitWidth: Math.max(label.implicitWidth, measure.implicitWidth) + 30
    implicitHeight: 34
    scale: mouse.pressed ? 0.97 : 1
    Behavior on scale { NumberAnimation { duration: Theme.d(90) } }
    activeFocusOnTab: true
    Accessible.role: Accessible.Button
    Accessible.name: text
    Accessible.onPressAction: if (enabled && mode === "idle") clicked()
    Keys.onSpacePressed: if (enabled && mode === "idle") clicked()
    Keys.onReturnPressed: if (enabled && mode === "idle") clicked()
    function begin() { mode = "busy"; resultText = "" }
    function finish(t, ok) { resultText = t; resultOk = ok; mode = "result"; hold.restart() }
    Timer { id: hold; interval: 2200; onTriggered: if (b.mode === "result") b.mode = "idle" }
    Txt { id: measure; visible: false; text: b.text; font.weight: b.primary ? Font.DemiBold : Font.Normal }
    Rectangle { anchors.fill: parent; anchors.margins: -3; radius: Theme.r + 2; color: "transparent"; border.width: 2; border.color: Theme.accent; visible: b.activeFocus }
    Rectangle {
        anchors.fill: parent; radius: Theme.r; clip: true
        opacity: b.enabled || b.mode !== "idle" ? 1 : 0.45
        color: b.mode === "busy" ? Theme.soft : b.primary && b.mode === "idle" ? (mouse.pressed ? Qt.darker(Theme.accent, 1.1) : Theme.accent) : mouse.pressed ? Theme.soft : Theme.panel
        border.width: b.primary && b.mode === "idle" ? 0 : 1
        border.color: b.mode === "result" ? (b.resultOk ? Theme.good : Theme.bad) : mouse.containsMouse && b.enabled ? Theme.dim : Theme.border
        Rectangle { visible: b.mode === "busy"; height: parent.height; radius: Theme.r; color: Theme.accent; opacity: 0.45; width: Math.max(12, parent.width * b.progress)
            Behavior on width { NumberAnimation { duration: Theme.d(150) } } }
        Txt { id: label; anchors.centerIn: parent; text: b.mode === "result" ? b.resultText : b.text; font.weight: b.primary ? Font.DemiBold : Font.Normal
            color: b.mode === "result" ? (b.resultOk ? Theme.good : Theme.bad) : b.primary && b.mode === "idle" ? Theme.accentFg : Theme.fg }
    }
    MouseArea { id: mouse; anchors.fill: parent; hoverEnabled: true; enabled: b.enabled && b.mode === "idle"; cursorShape: Qt.PointingHandCursor; onClicked: b.clicked() }
}
