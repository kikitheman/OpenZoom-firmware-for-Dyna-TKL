import QtQuick
import QtQuick.Controls

// A page that scrolls when its content is taller than the window; content goes in as children.
Flickable {
    id: f
    default property alias content: holder.data
    contentWidth: width
    contentHeight: holder.childrenRect.height + 24
    clip: true
    property bool showBar: true
    boundsBehavior: Flickable.StopAtBounds
    interactive: false          // dragging inside the page never scrolls it (it must select, drag sliders, draw boxes); only the wheel and the scroll bar do
    WheelHandler { acceptedDevices: PointerDevice.Mouse | PointerDevice.TouchPad
        onWheel: (e) => f.contentY = Math.max(0, Math.min(Math.max(0, f.contentHeight - f.height), f.contentY - (e.angleDelta.y !== 0 ? e.angleDelta.y : e.pixelDelta.y) * 0.8)) }
    ScrollBar.vertical: ScrollBar { policy: f.showBar ? ScrollBar.AsNeeded : ScrollBar.AlwaysOff
        contentItem: Rectangle { implicitWidth: 6; radius: 3; color: Theme.btnHi; opacity: parent.active ? 1 : 0.6 } }
    Item { id: holder; width: f.width - 14 }
}
