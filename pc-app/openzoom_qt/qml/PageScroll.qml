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
    ScrollBar.vertical: ScrollBar { policy: f.showBar ? ScrollBar.AsNeeded : ScrollBar.AlwaysOff
        contentItem: Rectangle { implicitWidth: 6; radius: 3; color: Theme.btnHi; opacity: parent.active ? 1 : 0.6 } }
    Item { id: holder; width: f.width - 14 }
}
