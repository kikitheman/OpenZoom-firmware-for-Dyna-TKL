import QtQuick

// A single-line text field: soft fill, accent outline while focused, optional placeholder.
Item {
    id: f
    property alias text: input.text
    property string placeholder: ""
    signal accepted()
    implicitWidth: 260
    implicitHeight: 36
    Rectangle { anchors.fill: parent; radius: 10; color: Theme.btnFill; border.width: 1; border.color: input.activeFocus ? Theme.accent : Theme.btnEdge }
    Text { x: 12; anchors.verticalCenter: parent.verticalCenter; visible: input.text === "" && !input.activeFocus; text: f.placeholder; color: Theme.dim; font.pixelSize: Theme.fs(14) }
    TextInput { id: input; x: 12; width: parent.width - 24; anchors.verticalCenter: parent.verticalCenter; color: Theme.fg; font.family: Theme.family; font.pixelSize: Theme.fs(14)
        selectionColor: Theme.accent; clip: true; onAccepted: f.accepted() }
}
