import QtQuick
import QtQuick.Templates as C

// A button. kind: "main" (the one next step), "" (plain), "text" (a word that can be pressed). `show` forces a look (gallery).
C.AbstractButton {
    id: b
    property string kind: ""
    property string icon_: ""
    property string icon2: ""                   // an icon after the word
    property bool busy: false
    property bool bad: false
    property string show: ""
    readonly property bool hot: enabled && (hovered || show === "hover")
    readonly property bool low: enabled && (down || show === "press")
    readonly property bool words: kind === "text"
    readonly property color ink: kind === "main" ? Ui.accentInk : bad ? Ui.bad : words ? Ui.accentText : Ui.ink
    implicitHeight: Ui.ctl; implicitWidth: row.implicitWidth + (words ? 0 : Math.round(text ? 32 : 18))
    hoverEnabled: true; focusPolicy: Qt.StrongFocus
    opacity: enabled ? 1 : 0.42
    onClicked: if (busy) return
    Accessible.role: Accessible.Button; Accessible.name: text; Accessible.description: busy ? "Working" : ""
    HoverHandler { cursorShape: Qt.PointingHandCursor }
    background: Item {
        // a low key: its side shows below the top, and is gone while it is held down
        visible: !b.words
        Rectangle { anchors.fill: parent; radius: Ui.r; color: b.kind === "main" ? Qt.darker(Ui.accent, 1.3) : Ui.glass ? "transparent" : Ui.light ? "#b9bfbd" : "#17191a" }
        Rectangle { id: cover; width: parent.width; height: parent.height - (Ui.glass && b.kind !== "main" ? 0 : 2); y: b.low && height < parent.height ? 2 : 0; radius: Ui.r
            Behavior on y { NumberAnimation { duration: Ui.press; easing.type: Ui.easeOut } }
            color: b.kind === "main" ? b.hot ? Qt.lighter(Ui.accent, Ui.light ? 1.12 : 1.05) : Ui.accent : Ui.glass ? (b.hot ? (Ui.light ? "#e6ffffff" : "#33ffffff") : Ui.field) : b.hot ? (Ui.light ? "#ffffff" : "#454b4e") : (Ui.light ? "#f6f7f6" : "#3a4043")
            Behavior on color { ColorAnimation { duration: Ui.press } }
            border.width: Ui.glass && b.kind !== "main" ? 1 : 0; border.color: Ui.hair } }
    contentItem: Item {
        implicitWidth: row.implicitWidth
        Row { id: row; anchors.centerIn: parent; anchors.verticalCenterOffset: b.words ? 0 : b.low ? 1 : -1; spacing: 7
            Behavior on anchors.verticalCenterOffset { NumberAnimation { duration: Ui.press } }
            Ic { visible: b.icon_ !== "" && !b.busy; name: b.icon_; c: b.ink; anchors.verticalCenter: parent.verticalCenter }
            Busy { visible: b.busy; on: b.busy && b.visible; c: b.ink; anchors.verticalCenter: parent.verticalCenter }
            Tx { visible: text !== ""; anchors.verticalCenter: parent.verticalCenter; text: b.text; color: b.ink; opacity: b.words && b.low ? 0.6 : 1; font.weight: b.kind === "main" ? Font.DemiBold : Font.Medium; Accessible.ignored: true
                Rectangle { visible: b.words && b.hot; width: parent.width; height: 1; y: parent.height - 1; color: b.ink; opacity: 0.6 } }
            Ic { visible: b.icon2 !== ""; name: b.icon2; s: 14; c: b.ink; anchors.verticalCenter: parent.verticalCenter } } }
    Ring { on: b.visualFocus || b.show === "focus"; gap: b.words ? 4 : 3 }
}
