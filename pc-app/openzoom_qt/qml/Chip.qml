import QtQuick

// A small button for choosing one of many: a key code, a macro, a program.
Rectangle {
    id: c
    property string text: ""
    property bool on: false
    signal clicked()
    implicitWidth: Math.max(34, t.implicitWidth + 20); implicitHeight: 30; radius: Theme.r - 1
    color: on ? Theme.wash : Theme.panel
    border.width: on || activeFocus ? 2 : 1
    border.color: on || activeFocus || (m.containsMouse && enabled) ? Theme.accent : Theme.border
    opacity: enabled ? 1 : 0.5
    activeFocusOnTab: true
    Accessible.role: Accessible.Button
    Accessible.name: text
    Accessible.onPressAction: c.clicked()
    Keys.onSpacePressed: c.clicked()
    Keys.onReturnPressed: c.clicked()
    Txt { id: t; anchors.centerIn: parent; text: c.text; font.pixelSize: Theme.fs(13) }
    MouseArea { id: m; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: c.clicked() }
}
