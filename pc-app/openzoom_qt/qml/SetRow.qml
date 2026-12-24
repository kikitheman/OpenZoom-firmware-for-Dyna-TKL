import QtQuick

// One row: what it is at the left (with a quiet line below it), its control at the right.
Item {
    id: r
    property string text: ""
    property string sub: ""
    property bool strong: false
    property bool line: y > 1                    // no line above the first row
    default property alias control: box.data
    readonly property bool stacked: box.width > 0 && box.width > width - 150        // no room beside each other
    width: parent ? parent.width : 300
    implicitHeight: stacked ? lab.height + box.height + 22 : Math.max(44, lab.height + 14, box.height + 12)
    Rectangle { visible: r.line; width: parent.width; height: 1; color: Theme.border }
    Column { id: lab; y: r.stacked ? 8 : (r.height - height) / 2; width: r.stacked ? r.width : r.width - box.width - 16
        Txt { width: parent.width; text: r.text; wrapMode: Text.WordWrap; font.weight: r.strong ? Font.DemiBold : Font.Normal; opacity: r.enabled ? 1 : 0.5 }
        Say { visible: r.sub !== ""; text: r.sub; opacity: r.enabled ? 1 : 0.6 } }
    Row { id: box; x: r.stacked ? 0 : r.width - width; y: r.stacked ? lab.y + lab.height + 6 : (r.height - height) / 2; spacing: 8; opacity: r.enabled ? 1 : 0.45 }
}
