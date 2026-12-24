import QtQuick

// Two columns; one below the other when there is no room.
Item {
    id: t
    property real share: 0.5
    property real gap: 56
    property alias a: ca.data
    property alias b: cb.data
    readonly property bool side: width >= 600
    width: parent ? parent.width : 600; implicitHeight: side ? Math.max(ca.height, cb.height) : cb.y + cb.height
    Column { id: ca; width: t.side ? Math.round((t.width - t.gap) * t.share) : t.width }
    Column { id: cb; x: t.side ? ca.width + t.gap : 0; y: t.side ? 0 : ca.height; width: t.side ? t.width - x : t.width }
}
