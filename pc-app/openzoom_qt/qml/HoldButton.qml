import QtQuick

// Hold to confirm: a red fill runs across while the button is held; let go early and it drains back, nothing happens.
Item {
    id: h
    property string text: "Reset"
    property string hint: "Keep holding..."
    property int holdMs: 1100
    signal confirmed()
    implicitWidth: Math.max(label.implicitWidth, hintMeasure.implicitWidth) + 44
    implicitHeight: 38
    activeFocusOnTab: true
    Accessible.role: Accessible.Button
    Accessible.name: text + " (hold to confirm)"
    Accessible.onPressAction: confirmed()
    Rectangle { anchors.fill: parent; anchors.margins: -3; radius: 12; color: "transparent"; border.width: 2; border.color: Theme.fg; visible: h.activeFocus }
    property real frac: 0
    Text { id: hintMeasure; visible: false; text: h.hint; font.family: Theme.family; font.pixelSize: Theme.fs(14); font.bold: true }
    NumberAnimation { id: fill; target: h; property: "frac"; to: 1; duration: Theme.d(h.holdMs) * (1 - h.frac) + 1
        onFinished: { if (h.frac >= 1) { h.confirmed(); drain.restart() } } }
    NumberAnimation { id: drain; target: h; property: "frac"; to: 0; duration: Theme.d(260); easing.type: Easing.OutCubic }
    Rectangle {
        anchors.fill: parent; radius: 11; color: Theme.btnFill; border.width: 1; border.color: Theme.btnEdge; clip: true
        Rectangle { width: parent.width * h.frac; height: parent.height; color: Theme.bad; radius: 10 }
        Text { id: label; anchors.centerIn: parent; text: h.frac > 0.01 ? h.hint : h.text
            color: h.frac > 0.55 ? "#10131a" : Theme.fg; font.family: Theme.family; font.pixelSize: Theme.fs(14); font.bold: true }
    }
    MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor
        onPressed: { drain.stop(); fill.restart() }
        onReleased: { fill.stop(); if (h.frac < 1) drain.restart() }
        onCanceled: { fill.stop(); drain.restart() } }
}
