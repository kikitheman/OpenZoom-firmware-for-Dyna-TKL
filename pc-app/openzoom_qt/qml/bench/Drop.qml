import QtQuick
import QtQuick.Templates as C

// A list to choose from; it grows out of its button. model: strings.
C.AbstractButton {
    id: d
    property var model: []
    property string current: ""
    property string show: ""
    property string label: ""
    property bool fontNames: false              // the choices are fonts: each name is drawn in its own
    function inFont(name) { return "image://fontname/" + String(Ui.ink).slice(-6) + "/" + encodeURIComponent(name) }
    component Face: Image { property string name; visible: d.fontNames; source: d.fontNames && name !== "" ? d.inFont(name) : ""; sourceSize: Qt.size(Math.round(width * Screen.devicePixelRatio), Math.round(height * Screen.devicePixelRatio)) }
    property bool plain: false                  // only the word, no frame
    property int high: 320
    signal picked(string v)
    readonly property bool hot: enabled && (hovered || show === "hover" || pop.visible)
    implicitHeight: Ui.ctl; implicitWidth: 160; hoverEnabled: true; focusPolicy: Qt.StrongFocus; opacity: enabled ? 1 : 0.42
    Accessible.role: Accessible.ComboBox; Accessible.name: label ? label + ", " + current : current
    HoverHandler { cursorShape: Qt.PointingHandCursor }
    onClicked: pop.visible ? pop.close() : pop.open()
    Keys.onDownPressed: pop.open()
    background: Rectangle { radius: Ui.r; color: d.plain ? (d.hot ? Ui.hover : "transparent") : Ui.field; border.width: d.plain ? 0 : pop.visible ? 2 : 1; border.color: pop.visible ? Ui.accentText : d.hot ? Ui.dim : Ui.light && !Ui.glass ? "#a9b0ae" : Ui.groove }
    contentItem: Item { Face { x: 12; width: parent.width - 40; height: parent.height; name: d.current }
        Tx { visible: !d.fontNames; x: d.plain ? 8 : 12; width: parent.width - 38; anchors.verticalCenter: parent.verticalCenter; text: d.current; elide: Text.ElideRight; Accessible.ignored: true }
        Ic { name: "fold"; s: 14; c: Ui.dim; anchors.right: parent.right; anchors.rightMargin: 10; anchors.verticalCenter: parent.verticalCenter; rotation: pop.visible ? 180 : 0
            Behavior on rotation { NumberAnimation { duration: Ui.quickOut; easing.type: Ui.easeIn } } } }
    Ring { on: d.visualFocus && !pop.visible || d.show === "focus" }
    C.Popup {
        id: pop
        y: d.height + 4; width: Math.max(d.width, 150); implicitHeight: Math.min(d.high, list.contentHeight + 12); padding: 6; margins: 8
        transformOrigin: y < 0 ? C.Popup.Bottom : C.Popup.Top; focus: true
        onOpened: { list.currentIndex = Math.max(0, d.model.indexOf(d.current)); list.positionViewAtIndex(list.currentIndex, ListView.Contain); list.forceActiveFocus() }
        enter: Transition { NumberAnimation { property: "opacity"; from: 0; to: 1; duration: Ui.d(110) } NumberAnimation { property: "scale"; from: 0.94; to: 1; duration: Ui.quick; easing.type: Ui.easeIn } }
        exit: Transition { NumberAnimation { property: "opacity"; to: 0; duration: Ui.d(90) } NumberAnimation { property: "scale"; to: 0.97; duration: Ui.d(90) } }
        background: Slab {}
        contentItem: ListView { id: list; clip: true; model: d.model; boundsBehavior: Flickable.StopAtBounds; highlightMoveDuration: Ui.d(80); reuseItems: true; spacing: 2
            Keys.onPressed: (e) => { if (!e.text.trim()) return; var q = e.text.toLowerCase(); for (var n = 1; n <= count; n++) { var i = (currentIndex + n) % count; if (String(d.model[i]).toLowerCase().indexOf(q) === 0) { currentIndex = i; e.accepted = true; return } } }
            C.ScrollBar.vertical: Bar {}
            highlight: Rectangle { radius: Ui.r - 2; color: Ui.hover }
            Keys.onReturnPressed: { d.picked(d.model[currentIndex]); pop.close() }
            Keys.onSpacePressed: { d.picked(d.model[currentIndex]); pop.close() }
            delegate: Item { width: ListView.view.width; height: d.fontNames ? 36 : 30
                Face { x: 24; width: parent.width - 34; height: parent.height; name: modelData }
                Accessible.role: Accessible.ListItem; Accessible.name: modelData; Accessible.selected: modelData === d.current
                Lamp { x: 9; anchors.verticalCenter: parent.verticalCenter; s: 5.5; visible: modelData === d.current }
                Tx { visible: !d.fontNames; x: 26; width: parent.width - 34; anchors.verticalCenter: parent.verticalCenter; text: modelData; elide: Text.ElideRight; font.weight: modelData === d.current ? Font.DemiBold : Font.Normal; Accessible.ignored: true }
                MouseArea { anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onEntered: list.currentIndex = index; onClicked: { d.picked(modelData); pop.close() } } } } }
}
