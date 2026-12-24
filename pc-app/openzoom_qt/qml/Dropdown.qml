import QtQuick
import QtQuick.Controls

// A dropdown list: a soft field with a chevron; the popup lists the choices.
Item {
    id: d
    property var model: []
    property string current: ""
    property int popupHeight: 260
    property bool fontNames: false          // the choices are fonts: each name is drawn in its own font
    function inFont(name, colour) { return "image://fontname/" + String(colour).slice(-6) + "/" + encodeURIComponent(name) }
    readonly property bool listOpen: pop.opened
    signal picked(string value)
    implicitWidth: 200
    opacity: enabled ? 1 : 0.5
    activeFocusOnTab: true
    Accessible.role: Accessible.ComboBox
    Accessible.name: current
    onVisibleChanged: if (!visible) pop.close()
    Keys.onSpacePressed: pop.opened ? pop.close() : pop.open()
    Keys.onReturnPressed: pop.opened ? pop.close() : pop.open()
    Rectangle { anchors.fill: parent; anchors.margins: -3; radius: Theme.r + 2; color: "transparent"; border.width: 2; border.color: Theme.accent; visible: d.activeFocus }
    implicitHeight: 34
    Rectangle { anchors.fill: parent; radius: Theme.r; color: Theme.panel; border.width: 1; border.color: area.containsMouse || pop.opened ? Theme.dim : Theme.border }
    Loader { x: 12; width: parent.width - 48; height: parent.height; active: d.fontNames && d.current !== ""; sourceComponent: Image {
        source: d.inFont(d.current, Theme.fg); sourceSize: Qt.size(Math.round(width * Screen.devicePixelRatio), Math.round(height * Screen.devicePixelRatio)) } }
    Text { visible: !d.fontNames; x: 12; width: parent.width - 36; anchors.verticalCenter: parent.verticalCenter; text: d.current; elide: Text.ElideRight
        color: Theme.fg; font.family: Theme.family; font.pixelSize: Theme.fs(14) }
    Text { anchors.right: parent.right; anchors.rightMargin: 12; anchors.verticalCenter: parent.verticalCenter; text: "▾"; color: Theme.dim; font.pixelSize: Theme.fs(14)
        rotation: pop.opened ? 180 : 0; Behavior on rotation { NumberAnimation { duration: Theme.d(150) } } }
    MouseArea { id: area; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: pop.opened ? pop.close() : pop.open() }
    Popup {
        id: pop
        closePolicy: Popup.CloseOnEscape | Popup.CloseOnPressOutsideParent      // a click on the field closes it by itself
        y: d.height + 4; width: Math.max(d.width, 180); height: Math.min(d.popupHeight, list.contentHeight + 12); padding: 6
        background: Raised { radius: Theme.r + 2 }
        transformOrigin: Popup.Top
        enter: Transition { ParallelAnimation {
            NumberAnimation { property: "opacity"; from: 0; to: 1; duration: Theme.d(120) }
            NumberAnimation { property: "scale"; from: 0.96; to: 1; duration: Theme.d(160); easing.type: Easing.OutCubic } } }
        exit: Transition { NumberAnimation { property: "opacity"; from: 1; to: 0; duration: Theme.d(80) } }
        contentItem: ListView {
            id: list; clip: true; model: d.model; currentIndex: -1
            ScrollBar.vertical: ScrollBar { }
            spacing: 2                               // the row under the mouse and the chosen one do not touch
            delegate: Rectangle {
                Accessible.role: Accessible.ListItem; Accessible.name: modelData
                width: list.width; height: d.fontNames ? 38 : 32; radius: Theme.r - 1
                color: modelData === d.current ? Theme.wash : ma.containsMouse ? Theme.soft : "transparent"
                Loader { x: 10; width: parent.width - 26; height: parent.height; active: d.fontNames; sourceComponent: Image {
                    source: d.inFont(modelData, Theme.fg)
                    sourceSize: Qt.size(Math.round(width * Screen.devicePixelRatio), Math.round(height * Screen.devicePixelRatio)) } }
                Text { visible: !d.fontNames; x: 10; anchors.verticalCenter: parent.verticalCenter; text: modelData; color: Theme.fg; width: parent.width - 20; elide: Text.ElideRight
                    font.family: Theme.family; font.pixelSize: Theme.fs(14) }
                MouseArea { id: ma; anchors.fill: parent; hoverEnabled: true; onClicked: { d.picked(modelData); pop.close() } }
            }
        }
    }
}
