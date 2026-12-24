import QtQuick

// Something is missing or went wrong: what, and what to do. Buttons go inside, at the right.
Item {
    id: n
    property string text: ""
    property string icon_: "warn"
    property color c: Ui.warn
    default property alias acts: r.data
    width: parent ? parent.width : 300; implicitHeight: Math.max(t.height, r.height) + 22
    Accessible.role: Accessible.AlertMessage; Accessible.name: text
    Ic { name: n.icon_; c: n.c; y: t.y + 2 }
    Tx { id: t; x: 26; width: parent.width - 26 - (r.width ? r.width + 16 : 0); anchors.verticalCenter: parent.verticalCenter; anchors.verticalCenterOffset: -4; text: n.text; wrapMode: Text.WordWrap; lineHeight: 1.1; color: n.c; Accessible.ignored: true }
    Row { id: r; anchors.right: parent.right; anchors.verticalCenter: parent.verticalCenter; anchors.verticalCenterOffset: -4; spacing: 12 }
}
