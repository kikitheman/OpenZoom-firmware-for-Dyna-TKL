import QtQuick

// A segmented tab strip with a gliding highlight (the leading edge moves first). A click only asks (picked): the owner sets
// `current`, so the strip keeps following it when it changes elsewhere (another page opening a tab, a reset).
Item {
    id: s
    property var model: []
    property int current: 0
    signal picked(int index)
    implicitHeight: 44
    implicitWidth: row.width + 8
    property real edgeL: 4
    property real edgeR: 4
    property bool toRight: true
    Behavior on edgeL { NumberAnimation { duration: Theme.d(s.toRight ? 300 : 190); easing.type: Easing.OutCubic } }
    Behavior on edgeR { NumberAnimation { duration: Theme.d(s.toRight ? 190 : 300); easing.type: Easing.OutCubic } }
    function place() {
        var it = rep.itemAt(current)
        if (!it) return
        edgeL = it.x + 4; edgeR = it.x + 4 + it.width
    }
    function tabRect(i) { var it = rep.itemAt(i); return it ? { x: it.x + 4, w: it.width } : { x: 0, w: 0 } }
    onCurrentChanged: place()
    Rectangle { anchors.fill: parent; radius: 12; color: Theme.btnFill; border.width: 1; border.color: Theme.btnEdge }
    Rectangle { x: s.edgeL; y: 4; width: s.edgeR - s.edgeL; height: s.height - 8; radius: 9; color: Theme.light ? Theme.btnHi : "#2a2e37"; border.width: 1; border.color: Theme.btnEdgeHi }
    Row {
        id: row
        x: 4; y: 0; height: parent.height
        Repeater {
            id: rep
            model: s.model
            Item {
                height: s.height; width: label.implicitWidth + 30
                onWidthChanged: if (index === s.current) s.place()
                Text {
                    id: label; anchors.centerIn: parent; text: modelData
                    color: index === s.current ? Theme.fg : Theme.dim
                    font.family: Theme.family; font.pixelSize: Theme.fs(14); font.bold: true
                    Behavior on color { ColorAnimation { duration: Theme.d(160) } }
                }
                MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor
                    onClicked: { s.toRight = index > s.current; s.picked(index) } }
            }
        }
    }
    Component.onCompleted: place()
}
