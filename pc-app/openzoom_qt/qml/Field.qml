import QtQuick

// A single-line text field: soft fill, accent outline while focused, optional placeholder.
Item {
    id: f
    property alias text: input.text
    property string placeholder: ""
    signal accepted()
    function focusIt() { input.forceActiveFocus(); input.selectAll() }
    implicitWidth: 260
    implicitHeight: 34
    activeFocusOnTab: false
    opacity: enabled ? 1 : 0.5
    Rectangle { anchors.fill: parent; radius: Theme.r; color: Theme.panel; border.width: 1; border.color: input.activeFocus ? Theme.accent : Theme.border }
    Text { x: 12; anchors.verticalCenter: parent.verticalCenter; visible: input.text === "" && !input.activeFocus; text: f.placeholder; color: Theme.dim; font.pixelSize: Theme.fs(14) }
    TextInput { id: input; activeFocusOnTab: true; x: 12; width: parent.width - 24; anchors.verticalCenter: parent.verticalCenter; color: Theme.fg; font.family: Theme.family; font.pixelSize: Theme.fs(14)
        selectionColor: Theme.accent; clip: true; onAccepted: f.accepted() }
}
