import QtQuick

// A glass card: a slightly raised panel with a hairline border and a faint light edge along the top.
Rectangle {
    id: card
    default property alias content: inner.data
    property int padding: 16
    implicitHeight: inner.childrenRect.height + padding * 2
    radius: 14
    color: Theme.panel
    border.color: Theme.border
    border.width: 1
    Rectangle { x: 14; y: 1; width: parent.width - 28; height: 1; color: Qt.rgba(1, 1, 1, 0.05) }
    Item { id: inner; x: card.padding; y: card.padding; width: card.width - card.padding * 2; height: childrenRect.height }
}
