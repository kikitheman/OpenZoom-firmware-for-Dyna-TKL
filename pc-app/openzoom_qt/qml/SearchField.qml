import QtQuick

// A title with a search icon at its right end. Click the icon: it unrolls into the field and the title slides aside and fades.
Item {
    id: f
    property string title: "Key codes"
    property alias text: input.text
    property bool open: false
    implicitHeight: 38
    implicitWidth: 260
    property real k: open ? 1 : 0
    Behavior on k { NumberAnimation { duration: Theme.d(300); easing.type: Easing.InOutCubic } }
    Text { x: -60 * f.k; anchors.verticalCenter: parent.verticalCenter; text: f.title; opacity: 1 - Math.min(1, f.k * 1.6)
        color: Theme.fg; font.family: Theme.family; font.pixelSize: Theme.fs(17); font.bold: true }
    Rectangle {
        anchors.right: parent.right; height: parent.height; radius: height / 2
        width: height + (f.width - height) * f.k
        color: f.k > 0.02 ? Theme.soft : "transparent"; clip: true
        TextInput { id: input; anchors.verticalCenter: parent.verticalCenter; x: 40; width: parent.width - 52
            color: Theme.fg; font.family: Theme.family; font.pixelSize: Theme.fs(14); selectionColor: Theme.accent; clip: true
            onActiveFocusChanged: if (!activeFocus && text === "") f.open = false
            Keys.onEscapePressed: { text = ""; f.open = false }
            Text { visible: input.text === "" && f.k > 0.7; text: "Search keys..."; color: Theme.dim; font: input.font } }
    }
    Item {
        anchors.right: parent.right; width: parent.height; height: parent.height
        Rectangle { x: 11; y: 10; width: 13; height: 13; radius: 6.5; color: "transparent"; border.width: 2; border.color: f.open ? Theme.accent : Theme.dim }
        Rectangle { x: 23; y: 22; width: 7; height: 2; rotation: 45; radius: 1; color: f.open ? Theme.accent : Theme.dim }
        MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor
            onClicked: { f.open = !f.open || input.text !== ""; if (f.open) input.forceActiveFocus() } }
    }
}
