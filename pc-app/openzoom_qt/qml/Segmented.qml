import QtQuick

// A few choices beside each other; the chosen one is filled. A click only asks (picked): the owner changes `current`, so the
// strip keeps following it when it changes elsewhere.
Rectangle {
    id: s
    property var model: []
    property int current: 0
    signal picked(int index)
    implicitHeight: 34
    implicitWidth: row.width + 2
    radius: Theme.r; color: Theme.panel; border.width: 1; border.color: Theme.border
    opacity: enabled ? 1 : 0.5
    activeFocusOnTab: true
    Accessible.role: Accessible.PageTabList
    Keys.onLeftPressed: if (current > 0) picked(current - 1)
    Keys.onRightPressed: if (current < model.length - 1) picked(current + 1)
    // the fill glides to the chosen one
    property Item chosen: null
    onCurrentChanged: chosen = rep.itemAt(current)
    Rectangle { id: fill; visible: s.chosen !== null; x: 1 + (s.chosen ? s.chosen.x : 0); y: 1; width: s.chosen ? s.chosen.width : 0; height: row.height; radius: Theme.r - 1; color: Theme.wash
        property bool still: true
        Behavior on x { enabled: !fill.still; NumberAnimation { duration: Theme.d(170); easing.type: Easing.OutCubic } }
        Behavior on width { enabled: !fill.still; NumberAnimation { duration: Theme.d(170); easing.type: Easing.OutCubic } } }
    Component.onCompleted: Qt.callLater(() => { if (fill) fill.still = false })
    Row {
        id: row
        x: 1; y: 1; height: parent.height - 2
        Repeater { id: rep; model: s.model
            onItemAdded: (i, it) => { if (i === s.current) s.chosen = it }
            onItemRemoved: (i, it) => { if (it === s.chosen) s.chosen = null }
            Item { height: row.height; width: label.implicitWidth + 26
                Accessible.role: Accessible.PageTab; Accessible.name: modelData
                Rectangle { visible: index > 0; opacity: index === s.current || index === s.current + 1 ? 0 : 1; Behavior on opacity { NumberAnimation { duration: Theme.d(120) } } x: 0; width: 1; height: parent.height; color: Theme.border }
                Txt { id: label; anchors.centerIn: parent; text: modelData; color: index === s.current || sm.containsMouse ? Theme.fg : Theme.dim; Behavior on color { ColorAnimation { duration: Theme.d(110) } } }
                MouseArea { id: sm; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: s.picked(index) } } }
    }
    Rectangle { anchors.fill: parent; anchors.margins: -3; radius: Theme.r + 2; color: "transparent"; border.width: 2; border.color: Theme.accent; visible: s.activeFocus }
}
