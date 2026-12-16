import QtQuick

// The side menu: a filled pill glides to the chosen row (the edge in the direction of travel moves first).
Item {
    id: m
    property var pages: []
    property int current: 0
    signal picked(int index)
    readonly property int rowH: 46
    readonly property int gap: 6
    property real edgeTop: 0
    property real edgeBottom: rowH
    property bool goingDown: true
    Behavior on edgeTop { NumberAnimation { duration: Theme.d(m.goingDown ? 320 : 200); easing.type: Easing.OutCubic } }
    Behavior on edgeBottom { NumberAnimation { duration: Theme.d(m.goingDown ? 200 : 320); easing.type: Easing.OutCubic } }
    implicitHeight: pages.length * (rowH + gap)
    onCurrentChanged: { var t = current * (rowH + gap); edgeTop = t; edgeBottom = t + rowH }
    Component.onCompleted: { var t = current * (rowH + gap); edgeTop = t; edgeBottom = t + rowH }
    Rectangle { x: 0; y: m.edgeTop; width: parent.width; height: m.edgeBottom - m.edgeTop; radius: 12
        color: Theme.light ? Theme.btnHi : "#262a33"; border.width: 1; border.color: Theme.btnEdgeHi
        Rectangle { x: 0; width: 3; height: Math.min(parent.height - 18, 22); anchors.verticalCenter: parent.verticalCenter; radius: 2; color: Theme.accent } }
    Repeater {
        model: m.pages
        Item {
            y: index * (m.rowH + m.gap); width: m.width; height: m.rowH
            readonly property bool covered: (y + height / 2) >= m.edgeTop - 1 && (y + height / 2) <= m.edgeBottom + 1
            Rectangle { anchors.fill: parent; radius: 12; color: Theme.btnFillHi; border.width: 1; border.color: Theme.btnEdge; opacity: area.containsMouse && !parent.covered ? 1 : 0
                Behavior on opacity { NumberAnimation { duration: Theme.d(120) } } }
            Text { x: 22; anchors.verticalCenter: parent.verticalCenter; text: modelData.icon; font.pixelSize: Theme.fs(17)
                color: parent.covered ? Theme.accent : Theme.dim; Behavior on color { ColorAnimation { duration: Theme.d(140) } } }
            Text { x: 52; anchors.verticalCenter: parent.verticalCenter; text: modelData.name
                color: parent.covered || area.containsMouse ? Theme.fg : Theme.dim
                font.family: Theme.family; font.pixelSize: Theme.fs(15); font.bold: true
                Behavior on color { ColorAnimation { duration: Theme.d(140) } } }
            MouseArea { id: area; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor
                onClicked: { m.goingDown = index > m.current; m.current = index; m.picked(index) } }
        }
    }
}
