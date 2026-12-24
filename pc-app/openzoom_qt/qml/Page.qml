import QtQuick
import QtQuick.Controls

// One page: title, one sentence, a line about a missing cable when needed, then the content. It scrolls when taller than the window.
Flickable {
    id: f
    property string title: ""
    property string lead: ""
    property string need: ""                    // a name from uxbridge.WORKS: says what to do when that does not work now
    readonly property string why: need !== "" ? reach.why[need] : ""
    readonly property bool narrow: body.width < 720
    readonly property real start: content.y + body.y       // where the content starts, for things that stay in view
    default property alias rows: content.data
    property alias actions: act.data
    contentWidth: width
    contentHeight: body.y + body.height + 32 + Theme.under
    clip: true
    boundsBehavior: Flickable.StopAtBounds
    interactive: false          // dragging inside the page never scrolls it (it must select, drag sliders, draw boxes); only the wheel and the scroll bar do
    onHeightChanged: contentY = Math.max(0, Math.min(contentY, contentHeight - height))
    WheelHandler { acceptedDevices: PointerDevice.Mouse | PointerDevice.TouchPad
        onWheel: (e) => f.contentY = Math.max(0, Math.min(Math.max(0, f.contentHeight - f.height), f.contentY - (e.angleDelta.y !== 0 ? e.angleDelta.y : e.pixelDelta.y) * 0.8)) }
    ScrollBar.vertical: ScrollBar { policy: ScrollBar.AsNeeded
        contentItem: Rectangle { implicitWidth: 6; radius: 3; color: Theme.trough; opacity: parent.active ? 1 : 0.6 } }
    // scrolls so that the item is at the top of the view
    function show(item) { f.contentY = Math.max(0, Math.min(f.contentHeight - f.height, item.mapToItem(body, 0, 0).y + body.y - 16)) }
    Column {
        id: body
        x: 36; y: 28; width: Math.min(f.width - 72, 1168); spacing: 0
        Item { width: parent.width; height: Math.max(heads.height, act.height) + 20
            Column { id: heads; width: parent.width - act.width - 16; spacing: 3
                Txt { width: parent.width; text: f.title; font.pixelSize: Theme.fs(24); font.weight: Font.DemiBold; elide: Text.ElideRight }
                Say { text: f.lead; font.pixelSize: Theme.fs(14); width: Math.min(parent.width, 640) } }
            Row { id: act; anchors.right: parent.right; y: Math.max(0, heads.height - height); spacing: 8 } }
        Item { width: parent.width; height: visible ? nb.height + 16 : 0; visible: f.why !== ""
            Bar { id: nb; width: parent.width; text: f.why } }
        Column { id: content; width: parent.width }
    }
}
