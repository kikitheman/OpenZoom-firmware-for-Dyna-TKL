import QtQuick

// One setting: its name, a hint under it when needed, its control at the right.
Item {
    id: l
    property string text: ""
    property string sub: ""
    property bool rule: true                    // the thin line above it
    property bool strong: false
    default property alias control: r.data
    readonly property alias room: r
    width: parent ? parent.width : 300
    implicitHeight: Math.max(42, words.height + 15, r.height + 8)
    Rectangle { visible: l.rule; width: parent.width; height: 1; color: Ui.hair }
    Column { id: words; width: parent.width - r.width - (r.width ? 14 : 0); anchors.verticalCenter: parent.verticalCenter; spacing: 1; opacity: l.enabled ? 1 : 0.5
        Tx { width: parent.width; text: l.text; wrapMode: Text.WordWrap; font.weight: l.strong ? Font.DemiBold : Font.Normal }
        Note { visible: text !== ""; text: l.sub } }
    Row { id: r; anchors.right: parent.right; anchors.verticalCenter: parent.verticalCenter; spacing: 10 }
}
