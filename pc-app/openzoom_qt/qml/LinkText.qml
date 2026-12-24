import QtQuick

// A button that looks like a link.
Txt {
    id: l
    signal clicked()
    color: enabled ? Theme.link : Theme.dim
    font.underline: true
    activeFocusOnTab: true
    Accessible.role: Accessible.Button
    Accessible.name: text
    Accessible.onPressAction: clicked()
    Keys.onReturnPressed: clicked()
    Keys.onSpacePressed: clicked()
    Rectangle { anchors.fill: parent; anchors.margins: -3; radius: 4; color: "transparent"; border.width: 2; border.color: Theme.accent; visible: l.activeFocus }
    MouseArea { anchors.fill: parent; anchors.margins: -4; cursorShape: Qt.PointingHandCursor; onClicked: l.clicked() }
}
