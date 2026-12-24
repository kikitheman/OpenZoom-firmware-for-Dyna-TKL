import QtQuick

// A row (or a column) of words; the diamond glides to the chosen one. Arrow keys move it.
Item {
    id: t
    property var model: []
    property int current: 0
    property bool column: false
    property int px: Ui.body
    property real gap: column ? 0 : 28
    property real rowH: 24
    property int across: 1                     // a column can have several words in a row
    property var marks: []                      // true for a word with something changed behind it
    property string label: ""
    signal picked(int i)
    property int made: 0
    readonly property Item now: { made; return rep.count > current && current >= 0 ? rep.itemAt(current) : null }
    implicitWidth: flow.implicitWidth; implicitHeight: column ? flow.implicitHeight : px * 1.35 + 14
    activeFocusOnTab: true
    Accessible.role: Accessible.PageTabList; Accessible.name: label
    function step(n) { var i = current + n; if (Math.abs(n) > 1 && (i < 0 || i >= model.length)) return; i = Math.max(0, Math.min(model.length - 1, i)); if (i !== current) picked(i) }
    Keys.onLeftPressed: (e) => { if (column && across < 2) e.accepted = false; else step(-1) }
    Keys.onRightPressed: (e) => { if (column && across < 2) e.accepted = false; else step(1) }
    Keys.onUpPressed: (e) => { if (column) step(-across); else e.accepted = false }
    Keys.onDownPressed: (e) => { if (column) step(across); else e.accepted = false }
    Grid { id: flow; columns: t.column ? t.across : Math.max(1, t.model.length); columnSpacing: t.gap; x: t.column ? 18 : 0
        Repeater { id: rep; model: t.model; onItemAdded: t.made++
            Item { id: one; width: word.implicitWidth; height: t.column ? t.rowH : t.implicitHeight; readonly property bool on: index === t.current
                Accessible.role: Accessible.PageTab; Accessible.name: modelData; Accessible.selected: on; Accessible.onPressAction: t.picked(index)
                // as wide as the bold word, so nothing moves when it is chosen
                Tx { id: word; text: modelData; font.pixelSize: t.px; font.weight: Font.DemiBold; opacity: 0; Accessible.ignored: true }
                Tx { anchors.verticalCenter: t.column ? parent.verticalCenter : undefined; text: modelData; font.pixelSize: t.px; font.weight: one.on ? Font.DemiBold : Font.Normal; color: one.on || ma.containsMouse ? Ui.ink : Ui.dim; Accessible.ignored: true
                    Behavior on color { ColorAnimation { duration: Ui.press } } }
                Rectangle { visible: t.marks[index] === true; width: 5; height: 5; radius: 1; rotation: 45; antialiasing: true; color: Ui.accentText; x: parent.width + 5; y: 5 }
                MouseArea { id: ma; anchors.fill: parent; anchors.leftMargin: t.column ? -18 : -t.gap / 2; anchors.rightMargin: t.column ? -10 : -t.gap / 2; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onPressed: t.picked(index) } } } }
    Lamp { id: mark; s: 6; visible: t.now !== null
        x: !t.now ? 0 : t.column ? t.now.x : t.now.x + t.now.width / 2 - width / 2
        y: !t.now ? 0 : t.column ? t.now.y + t.now.height / 2 - height / 2 : t.px * 1.35 + 3
        Behavior on x { enabled: Ui.moves; SmoothedAnimation { duration: Ui.quick; velocity: -1 } }
        Behavior on y { enabled: Ui.moves; SmoothedAnimation { duration: Ui.quick; velocity: -1 } } }
    Ring { on: t.activeFocus && t.keyed; anchors.leftMargin: -8; anchors.rightMargin: -8 }
    property bool keyed: false
    onActiveFocusChanged: keyed = activeFocus && typeof win !== "undefined" && win.byKey === true
}
