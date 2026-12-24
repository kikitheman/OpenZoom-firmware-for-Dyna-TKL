import QtQuick
import QtQuick.Templates as C

// A short list of places that are needed rarely; it grows out of the word that opens it.
C.Popup {
    id: p
    property int section: 4
    readonly property var pages: nav.sections[section].pages
    width: 220; height: pages.length * 34 + 12; padding: 6; focus: true; transformOrigin: C.Popup.TopRight      // (a Popup of the templates has no height of its own)
    enter: Transition { NumberAnimation { property: "opacity"; from: 0; to: 1; duration: Ui.d(110) } NumberAnimation { property: "scale"; from: 0.94; to: 1; duration: Ui.quick; easing.type: Ui.easeIn } }
    exit: Transition { NumberAnimation { property: "opacity"; to: 0; duration: Ui.d(90) } NumberAnimation { property: "scale"; to: 0.97; duration: Ui.d(90) } }
    background: Slab {}
    onOpened: { list.currentIndex = -1; list.forceActiveFocus() }
    contentItem: ListView { id: list; implicitHeight: count * 34; model: p.pages; interactive: false; highlightMoveDuration: Ui.d(80)
        highlight: Rectangle { radius: Ui.r - 2; color: Ui.hover }
        Keys.onReturnPressed: if (currentIndex >= 0) { nav.go(p.pages[currentIndex].key); p.close() }
        delegate: Item { width: ListView.view.width; height: 34; readonly property bool here: nav.page === modelData.key
            Accessible.role: Accessible.MenuItem; Accessible.name: modelData.name
            Lamp { x: 9; anchors.verticalCenter: parent.verticalCenter; s: 5.5; visible: parent.here }
            Tx { x: 26; anchors.verticalCenter: parent.verticalCenter; text: modelData.name; font.weight: parent.here ? Font.DemiBold : Font.Normal; Accessible.ignored: true }
            MouseArea { anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onEntered: list.currentIndex = index; onClicked: { nav.go(modelData.key); p.close() } } } }
}
