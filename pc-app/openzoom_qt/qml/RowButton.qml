import QtQuick

// The small button on a line that opens what belongs to it: a quiet pill, its arrow turns while the line is open.
Rectangle {
    id: b
    property string text: ""
    property string label: text
    property bool open: false
    signal clicked()
    implicitWidth: c.width + 24
    implicitHeight: 28
    radius: height / 2
    scale: ma.pressed ? 0.96 : 1
    Behavior on scale { NumberAnimation { duration: Theme.d(90) } }
    color: open ? Theme.wash : ma.pressed ? Theme.trough : ma.containsMouse ? Theme.soft : Theme.panel
    border.width: activeFocus ? 2 : 1
    border.color: activeFocus ? Theme.accent : open ? Qt.rgba(Theme.accent.r, Theme.accent.g, Theme.accent.b, 0.55) : ma.containsMouse ? Theme.dim : Theme.border
    Behavior on color { ColorAnimation { duration: Theme.d(120) } }
    activeFocusOnTab: true
    Accessible.role: Accessible.Button
    Accessible.name: label + (open ? ", open" : "")
    Accessible.onPressAction: clicked()
    Keys.onReturnPressed: clicked()
    Keys.onSpacePressed: clicked()
    Row { id: c; anchors.centerIn: parent; spacing: 8
        Txt { anchors.verticalCenter: parent.verticalCenter; text: b.text; font.pixelSize: Theme.fs(12); color: b.open || ma.containsMouse ? Theme.fg : Theme.dim }
        // the arrow is drawn, so that it turns around its real middle
        Item { anchors.verticalCenter: parent.verticalCenter; width: 9; height: 9; rotation: b.open ? 180 : 0
            Behavior on rotation { NumberAnimation { duration: Theme.d(150); easing.type: Easing.OutCubic } }
            Repeater { model: 2
                Rectangle { width: 6.2; height: 1.5; radius: 0.75; antialiasing: true; x: index ? 3.3 : -0.5; y: 3.75; rotation: index ? -45 : 45; color: b.open ? Theme.accent : Theme.dim } } } }
    MouseArea { id: ma; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: b.clicked() }
}
