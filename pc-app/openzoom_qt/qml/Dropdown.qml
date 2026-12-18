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
    signal picked(string value)
    implicitWidth: 200
    activeFocusOnTab: true
    Accessible.role: Accessible.ComboBox
    Accessible.name: current
    Keys.onSpacePressed: pop.opened ? pop.close() : pop.open()
    Keys.onReturnPressed: pop.opened ? pop.close() : pop.open()
    Rectangle { anchors.fill: parent; anchors.margins: -2; radius: 11; color: "transparent"; border.width: 2; border.color: Theme.accent; visible: d.activeFocus }
    implicitHeight: 36
    Rectangle { anchors.fill: parent; radius: 10; color: area.containsMouse || pop.opened ? Theme.btnFillHi : Theme.btnFill; border.width: 1; border.color: area.containsMouse || pop.opened ? Theme.btnEdgeHi : Theme.btnEdge
        Behavior on color { ColorAnimation { duration: Theme.d(120) } } }
    Loader { x: 12; width: parent.width - 48; height: parent.height; active: d.fontNames && d.current !== ""; sourceComponent: Image {
        source: d.inFont(d.current, Theme.fg); sourceSize: Qt.size(Math.round(width * Screen.devicePixelRatio), Math.round(height * Screen.devicePixelRatio)) } }
    Text { visible: !d.fontNames; x: 12; width: parent.width - 36; anchors.verticalCenter: parent.verticalCenter; text: d.current; elide: Text.ElideRight
        color: Theme.fg; font.family: Theme.family; font.pixelSize: Theme.fs(14) }
    Text { anchors.right: parent.right; anchors.rightMargin: 12; anchors.verticalCenter: parent.verticalCenter; text: "▾"; color: Theme.dim; font.pixelSize: Theme.fs(14)
        rotation: pop.opened ? 180 : 0; Behavior on rotation { NumberAnimation { duration: Theme.d(160) } } }
    MouseArea { id: area; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: pop.opened ? pop.close() : pop.open() }
    Popup {
        id: pop
        y: d.height + 4; width: Math.max(d.width, 180); height: Math.min(d.popupHeight, list.contentHeight + 12); padding: 6
        background: Rectangle { radius: 10; color: Theme.panel; border.color: Theme.border }
        enter: Transition { NumberAnimation { property: "opacity"; from: 0; to: 1; duration: Theme.d(120) } }
        contentItem: ListView {
            id: list; clip: true; model: d.model; currentIndex: -1
            ScrollBar.vertical: ScrollBar { }
            delegate: Rectangle {
                Accessible.role: Accessible.ListItem; Accessible.name: modelData
                width: list.width; height: d.fontNames ? 38 : 32; radius: 7
                color: ma.containsMouse ? Theme.soft : "transparent"
                Loader { x: 10; width: parent.width - 26; height: parent.height; active: d.fontNames; sourceComponent: Image {
                    source: d.inFont(modelData, modelData === d.current ? Theme.accent : Theme.fg)
                    sourceSize: Qt.size(Math.round(width * Screen.devicePixelRatio), Math.round(height * Screen.devicePixelRatio)) } }
                Text { visible: !d.fontNames; x: 10; anchors.verticalCenter: parent.verticalCenter; text: modelData; color: modelData === d.current ? Theme.accent : Theme.fg
                    font.family: Theme.family; font.pixelSize: Theme.fs(14); font.bold: modelData === d.current }
                MouseArea { id: ma; anchors.fill: parent; hoverEnabled: true; onClicked: { d.picked(modelData); pop.close() } }
            }
        }
    }
}
