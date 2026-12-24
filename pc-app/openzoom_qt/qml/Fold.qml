import QtQuick

// A part that stays closed until it is opened. What is inside is made the first time it opens.
Item {
    id: f
    property string title: ""
    property string sub: ""
    property bool open: false
    property bool line: true
    property Component body: null
    width: parent ? parent.width : 300
    property real part: open ? 1 : 0             // how far it is open
    Behavior on part { NumberAnimation { duration: Theme.d(180); easing.type: Easing.OutCubic } }
    implicitHeight: head.height + (inner.height + 12) * part
    clip: part > 0 && part < 1
    Rectangle { visible: f.line; width: parent.width; height: 1; color: Theme.border }
    Item { id: head; width: parent.width; height: Math.max(46, ht.height + 18); activeFocusOnTab: true
        Accessible.role: Accessible.Button; Accessible.name: f.title; Accessible.onPressAction: f.open = !f.open
        Keys.onSpacePressed: f.open = !f.open
        Keys.onReturnPressed: f.open = !f.open
        Rectangle { anchors.fill: parent; anchors.margins: 2; radius: Theme.r; color: "transparent"; border.width: 2; border.color: Theme.accent; visible: head.activeFocus }
        Txt { x: 4; anchors.verticalCenter: parent.verticalCenter; text: "›"; font.pixelSize: Theme.fs(18); color: hm.containsMouse ? Theme.fg : Theme.dim; rotation: f.open ? 90 : 0
            Behavior on rotation { NumberAnimation { duration: Theme.d(150) } } }
        Column { id: ht; x: 22; width: parent.width - 30; anchors.verticalCenter: parent.verticalCenter
            Txt { text: f.title; font.weight: Font.DemiBold }
            Say { visible: f.sub !== ""; text: f.sub } }
        MouseArea { id: hm; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: f.open = !f.open } }
    Loader { id: inner; x: 22; y: head.height; width: parent.width - 22; visible: f.part > 0; opacity: f.part; active: false; sourceComponent: f.body }
    onOpenChanged: if (open) inner.active = true
    Component.onCompleted: if (open) inner.active = true
}
