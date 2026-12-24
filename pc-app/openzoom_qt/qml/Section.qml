import QtQuick

// A group of rows: its name (and a sentence) at the left, the rows at the right; below each other when there is little room or `wide`.
Item {
    id: s
    property string title: ""
    property string note: ""
    property bool wide: false
    property bool line: true
    default property alias rows: col.data
    readonly property int pad: Theme.glass ? 20 : 0        // Glass: the group lies on a sheet of its own, with room between the sheets
    readonly property int gap: Theme.glass ? 14 : 0
    readonly property bool beside: !wide && width >= 640
    width: parent ? parent.width : 600
    implicitHeight: Math.max(beside ? head.y + head.height : 0, col.y + col.height) + 18 + gap
    Sheet { width: parent.width; height: parent.height - s.gap }
    Rectangle { visible: s.line && !Theme.glass; width: parent.width; height: 1; color: Theme.border }
    Column { id: head; x: s.pad; y: 22; width: s.beside ? 200 : parent.width - 2 * s.pad; spacing: 3; visible: s.title !== ""
        Txt { width: parent.width; text: s.title; font.weight: Font.DemiBold; wrapMode: Text.WordWrap }
        Say { visible: s.note !== ""; text: s.note } }
    Column { id: col; x: s.pad + (s.beside ? 232 : 0); width: parent.width - x - s.pad
        y: s.beside ? 12 : s.title !== "" ? head.y + head.height + 6 : 12 }
}
