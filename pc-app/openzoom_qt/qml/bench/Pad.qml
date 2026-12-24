import QtQuick
import QtQuick.Controls.Basic as C
import QtQuick.Window

// What lies on the bench for one page. It also tells the window how the keyboard takes part.
Item {
    id: p
    property string need: ""                    // a name from uxbridge.WORKS: says what to do when that does not work now
    readonly property string why: need !== "" ? reach.why[need] : ""
    property var side: []                       // the parts of a long page, as a list at the left
    property int at: 0
    property bool small: false                  // the keyboard makes room: smaller, at the left, with `aside` beside it
    property string titled: ""                  // small: said beside the keyboard
    property string lead: ""
    property Component aside: null
    // the keyboard: see Board
    property var over: null
    property var tint: ({})
    property bool multi: false
    property var many: ({})
    property int sel: -1
    property bool pick: false
    property int lay: 0                       // whose legends the keyboard shows
    signal chosen(var ids, bool add)
    signal picked(int i)
    property Component corner: null             // at the right end of the words above
    property int under: 0                       // room the save bar takes
    default property alias rows: col.data
    readonly property alias view: fl
    function show(item) { fl.to(item.mapToItem(col, 0, 0).y - 8) }

    // beside the small keyboard: what the page is about
    Item { visible: p.small; x: Ui.besideX; width: p.width - x; y: -84 - Ui.besideH; height: Ui.besideH
        Column { id: words; width: parent.width; spacing: 5; visible: p.titled !== ""
            Tx { width: parent.width; text: p.titled; font.pixelSize: Ui.title; font.weight: Font.DemiBold; elide: Text.ElideRight; lineHeight: 0.95; Accessible.role: Accessible.Heading }
            Tx { visible: text !== ""; width: parent.width; text: p.lead; color: Ui.dim; wrapMode: Text.WordWrap; lineHeight: 1.1 } }
        Loader { y: words.visible ? words.height + 14 : 0; width: parent.width; height: parent.height - y; sourceComponent: p.aside } }

    Tabs { id: list; visible: p.side.length > 0; label: "Parts"; column: true; width: 138; rowH: Math.min(28, (p.height - p.under - 8) / Math.max(1, p.side.length)); model: p.side; current: p.at; onPicked: (i) => { p.at = i; fl.contentY = 0 } }
    Flickable { id: fl; x: (list.visible ? 168 : 0) - 6; width: p.width - x + 20; height: p.height; contentHeight: col.height + 14 + p.under; clip: true; boundsBehavior: Flickable.StopAtBounds; interactive: false
        function to(y) { glide.stop(); glide.to = Math.max(0, Math.min(y, contentHeight - height)); if (Ui.moves) glide.start(); else contentY = glide.to }
        onContentHeightChanged: contentY = Math.max(0, Math.min(contentY, contentHeight - height))
        onHeightChanged: contentY = Math.max(0, Math.min(contentY, contentHeight - height))
        NumberAnimation { id: glide; target: fl; property: "contentY"; duration: Ui.quick; easing.type: Easing.OutCubic }
        WheelHandler { acceptedDevices: PointerDevice.Mouse | PointerDevice.TouchPad
            onWheel: (e) => { glide.stop(); fl.contentY = Math.max(0, Math.min(Math.max(0, fl.contentHeight - fl.height), fl.contentY - (e.pixelDelta.y || e.angleDelta.y * 0.7))) } }
        C.ScrollBar.vertical: Bar {}
        // what gets the focus by keyboard comes into view
        readonly property Item focused: Window.window ? Window.window.activeFocusItem : null
        onFocusedChanged: { if (!focused || !p.visible) return; for (var q = focused; q && q !== col; q = q.parent); if (!q) return
            var y = focused.mapToItem(col, 0, 0).y; if (y < contentY + 6) to(y - 24); else if (y + focused.height > contentY + height - p.under - 10) to(y + focused.height + 24 + p.under - height) }
        Column { id: col; x: 6; width: fl.width - 26
            Item { width: parent.width; height: visible ? nt.height + 4 : 0; visible: p.why !== "" && board.link !== "busy"
                Notice { id: nt; objectName: "needs"; icon_: "plug"; c: Ui.ink; text: board.link !== "on" && p.need !== "" ? (board.link === "none" || board.link === "off" ? board.linkSays.text : board.linkSays.title + ". " + board.linkSays.text) : p.why
                    Btn { visible: board.link !== "on"; text: "Look again"; onClicked: kbd.connect() } } } } }
}
