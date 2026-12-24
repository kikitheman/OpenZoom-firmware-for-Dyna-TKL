import QtQuick

// Rows that belong together, under a heading.
Column {
    id: g
    property string title: ""
    property string note: ""
    default property alias rows: c.data
    width: parent ? parent.width : 300; bottomPadding: 26
    Tx { visible: text !== ""; width: parent.width; text: g.title; font.weight: Font.DemiBold; bottomPadding: g.note ? 2 : 9; elide: Text.ElideRight; Accessible.role: Accessible.Heading }
    Note { visible: text !== ""; text: g.note; bottomPadding: 9 }
    Column { id: c; width: parent.width; enabled: g.enabled }
}
