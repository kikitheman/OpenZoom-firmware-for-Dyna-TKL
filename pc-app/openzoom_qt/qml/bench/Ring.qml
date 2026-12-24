import QtQuick

// Where the keyboard focus is. Shown only when it got there by keyboard.
Rectangle {
    property bool on: false
    property real gap: 3
    anchors.fill: parent; anchors.margins: -gap
    radius: Ui.r + gap; color: "transparent"; border.width: 2; border.color: Ui.accentText
    visible: opacity > 0; opacity: on ? 1 : 0
    Behavior on opacity { NumberAnimation { duration: Ui.press } }
}
