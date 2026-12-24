import QtQuick

// The one drawing of the keyboard, for Keymap, Key lights and Switch health. `look(k, i)` may return {fill, ink, line, thick, mark, text}
// for a key; bump `rev` when its answers change. `picked(i)`: a key was clicked or reached with the arrow keys (-1 = nothing).
Rectangle {
    id: v
    property var keys: []
    property int sel: -1
    property int flash: -1
    property int failed: -1
    property var look: null
    property int rev: 0
    property bool screen: true
    property bool mouse: true
    property bool live: true
    property var lights: []                      // case lights below the keys: [{label, x (in keys)}]
    readonly property real u: width / 22.4
    readonly property real kr: Theme.glass ? Math.min(9, u * 0.2) : 5
    readonly property alias area: board
    signal picked(int i)
    signal entered()
    implicitHeight: u * (lights.length ? 7.9 : 6.9)
    radius: Theme.rCard; color: Theme.glass ? Theme.card : Theme.panel; border.width: activeFocus ? 2 : 1; border.color: activeFocus ? Theme.accent : Theme.border
    activeFocusOnTab: true
    Accessible.role: Accessible.Grouping
    Accessible.name: "Keyboard" + (sel >= 0 && keys[sel] ? ", " + (keys[sel].cap || keys[sel].label) + " chosen" : "")
    function move(dx, dy) {                       // the nearest key in that direction
        if (sel < 0 || !keys[sel]) { if (keys.length) picked(0); return }
        var a = keys[sel], ax = a.x + a.w / 2, ay = a.y + a.h / 2, best = -1, far = 1e9
        for (var i = 0; i < keys.length; i++) {
            if (i === sel) continue
            var k = keys[i], x = k.x + k.w / 2 - ax, y = k.y + k.h / 2 - ay, along = x * dx + y * dy, off = Math.abs(x * dy) + Math.abs(y * dx)
            if (along < 0.4 || off > along * 1.6 + 0.3) continue
            var s = along + off * 2.2
            if (s < far) { far = s; best = i }
        }
        if (best >= 0) picked(best)
    }
    Keys.onLeftPressed: move(-1, 0)
    Keys.onRightPressed: move(1, 0)
    Keys.onUpPressed: move(0, -1)
    Keys.onDownPressed: move(0, 1)
    Keys.onReturnPressed: entered()
    Keys.onEscapePressed: picked(-1)
    Item {
        id: board
        objectName: "boardItem"
        property real u: v.u
        x: v.u * 0.3; y: v.u * 0.2; width: v.u * 21.9; height: v.u * 6.5
        opacity: v.live ? 1 : 0.55
        Repeater { model: v.keys.length
            Rectangle {
                id: key
                readonly property var k: v.keys[index] || ({x: 0, y: 0, w: 1, h: 1})
                readonly property var st: { v.rev; return v.look && v.keys[index] ? v.look(k, index) : ({}) }
                readonly property bool chosen: v.sel === index
                x: k.x * v.u; y: k.y * v.u; width: k.w * v.u - v.u * 0.08; height: k.h * v.u - v.u * 0.08
                radius: k.kind === "knob" || k.knob === true ? width / 2 : v.kr
                color: st.fill !== undefined ? st.fill : v.flash === index ? Theme.good : chosen ? Theme.wash : km.containsMouse ? Theme.soft : Theme.key
                border.width: chosen || v.failed === index ? 2 : st.thick ? 2 : 1
                border.color: v.failed === index ? Theme.bad : chosen ? Theme.accent : st.line !== undefined ? st.line : km.containsMouse ? Theme.dim : Theme.border
                Txt { anchors.fill: parent; anchors.margins: 2; horizontalAlignment: Text.AlignHCenter; verticalAlignment: Text.AlignVCenter
                    text: key.st.text !== undefined ? key.st.text : key.k.cap !== undefined ? key.k.cap : key.k.label || ""
                    wrapMode: Text.WordWrap; fontSizeMode: Text.Fit; minimumPixelSize: 6; maximumLineCount: 2; elide: Text.ElideRight; textFormat: Text.PlainText; lineHeight: 0.92
                    font.pixelSize: Math.max(8, Math.min(13, v.u * (text.length > 5 && key.k.w < 1.4 ? 0.24 : 0.31)))
                    opacity: key.k.thru ? 0.42 : 1
                    color: key.st.ink !== undefined ? key.st.ink : v.flash === index ? Theme.accentFg : Theme.fg }
                Rectangle { visible: key.k.changed === true; width: 6; height: 6; radius: 3; color: Theme.accent; anchors.right: parent.right; anchors.top: parent.top; anchors.margins: 3 }
                Txt { visible: !!key.st.mark; text: key.st.mark || ""; anchors.right: parent.right; anchors.rightMargin: 4; anchors.top: parent.top; font.pixelSize: Theme.fs(12); font.weight: Font.DemiBold; color: key.st.line || Theme.fg }
                Txt { visible: key.k.kind === "enc"; anchors.horizontalCenter: parent.horizontalCenter; y: parent.height + 1; text: index === v.keys.length - 1 ? "knob right" : "knob left"; color: Theme.dim; font.pixelSize: Math.max(8, v.u * 0.22) }
                MouseArea { id: km; anchors.fill: parent; enabled: v.mouse; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: { v.forceActiveFocus(); v.picked(index) } }
            } }
        // the screen: what the theme preview shows; a click opens its pages
        Rectangle { visible: v.screen; x: 19.1 * v.u; y: 0; width: 2.6 * v.u; height: 2.3 * v.u; radius: v.kr; color: "#0e1213"; border.width: 1; border.color: sm.containsMouse ? Theme.accent : Theme.border; clip: true
            Image { anchors.fill: parent; anchors.margins: 3; fillMode: Image.PreserveAspectFit; cache: false; asynchronous: false; source: v.screen ? "image://themepreview/frame?" + themeModel.revision : "" }
            Accessible.role: Accessible.Button; Accessible.name: "Screen pages"; Accessible.onPressAction: nav.go("pages")
            MouseArea { id: sm; anchors.fill: parent; enabled: v.mouse; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: nav.go("pages") } }
        Repeater { model: v.lights.length
            Rectangle { x: v.lights[index].x * v.u; y: 6.65 * v.u; width: v.u * 0.92; height: v.u * 0.72; radius: v.kr
                readonly property var st: { v.rev; return v.look ? v.look(v.lights[index], v.keys.length + index) : ({}) }
                color: st.fill !== undefined ? st.fill : Theme.key; border.width: st.thick ? 2 : 1; border.color: st.line !== undefined ? st.line : Theme.border
                Txt { anchors.centerIn: parent; text: v.lights[index].label; font.pixelSize: Math.max(8, v.u * 0.26); color: parent.st.ink !== undefined ? parent.st.ink : Theme.fg } } }
    }
}
