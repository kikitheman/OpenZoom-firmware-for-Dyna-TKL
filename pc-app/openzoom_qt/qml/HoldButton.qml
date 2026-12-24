import QtQuick

// Hold to confirm: a fill runs across while the button is held; let go early and it drains back, nothing happens.
Item {
    id: h
    property string text: "Reset"
    property string hint: "Keep holding..."
    property bool primary: false            // the main action of the page (an update); else something that throws away
    property int holdMs: 1100
    signal confirmed()
    implicitWidth: Math.max(measure.implicitWidth, hintMeasure.implicitWidth) + 30
    implicitHeight: 34
    activeFocusOnTab: true
    Accessible.role: Accessible.Button
    Accessible.name: text + " (hold to confirm)"
    Accessible.onPressAction: confirmed()
    property real frac: 0
    Txt { id: measure; visible: false; text: h.text; font.weight: h.primary ? Font.DemiBold : Font.Normal }
    Txt { id: hintMeasure; visible: false; text: h.hint }
    NumberAnimation { id: fill; target: h; property: "frac"; to: 1; duration: h.holdMs * (1 - h.frac) + 1
        onFinished: { if (h.frac >= 1) { h.confirmed(); drain.restart() } } }
    NumberAnimation { id: drain; target: h; property: "frac"; to: 0; duration: Theme.d(200) }
    Rectangle { anchors.fill: parent; anchors.margins: -3; radius: Theme.r + 2; color: "transparent"; border.width: 2; border.color: Theme.accent; visible: h.activeFocus }
    Rectangle {
        anchors.fill: parent; radius: Theme.r; clip: true; opacity: h.enabled ? 1 : 0.45
        color: h.primary ? Theme.accent : Theme.panel; border.width: h.primary ? 0 : 1; border.color: ma.containsMouse && h.enabled ? Theme.bad : Theme.border
        Rectangle { width: parent.width * h.frac; height: parent.height; radius: Theme.r; color: h.primary ? Theme.accentFg : Theme.bad; opacity: h.primary ? 0.3 : 0.35 }
        Txt { anchors.centerIn: parent; text: h.frac > 0.01 ? h.hint : h.text; font.weight: h.primary ? Font.DemiBold : Font.Normal; color: h.primary ? Theme.accentFg : h.frac > 0.01 ? Theme.fg : Theme.bad }
    }
    MouseArea { id: ma; anchors.fill: parent; hoverEnabled: true; enabled: h.enabled; cursorShape: Qt.PointingHandCursor
        onPressed: { drain.stop(); fill.restart() }
        onReleased: { fill.stop(); if (h.frac < 1) drain.restart() }
        onCanceled: { fill.stop(); drain.restart() } }
}
