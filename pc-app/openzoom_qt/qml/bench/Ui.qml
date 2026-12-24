pragma Singleton
import QtQuick

// Every colour, size and movement of the new window, in one place (docs/ux-keyboard-first.md).
QtObject {
    id: ui
    readonly property bool light: backend.light
    readonly property bool glass: backend.glass
    property Item scene: null                   // what a floating part may blur (Glass)
    signal frame()
    function a(c, part) { return Qt.rgba(c.r, c.g, c.b, part) }

    // ---- the bench: aluminium, seen from above. Glass: frosted panes over a soft picture; the keyboard stays solid metal
    readonly property color bench0: glass ? (light ? "#e3e9f1" : "#0b1017") : light ? "#eceeed" : "#26292b"
    readonly property color bench1: glass ? bench0 : light ? "#dfe2e1" : "#1d2022"
    readonly property color ink: glass ? (light ? "#141b21" : "#f3f6f8") : light ? "#1a1d1e" : "#eceeed"
    readonly property color dim: glass ? (light ? "#404c56" : "#bcc6ce") : light ? "#566063" : "#a5adaf"
    readonly property color hair: glass ? (light ? "#26182838" : "#2effffff") : light ? "#cdd2d1" : "#393e40"
    readonly property color groove: glass ? (light ? "#40182838" : "#47ffffff") : light ? "#b9c0be" : "#4b5254"     // the empty part of a slider, a switch that is off
    readonly property color veil: light ? "#5a20282a" : "#8c000000"       // over the window while a question is open
    property bool veiled: false
    readonly property color pane: glass ? (light ? "#73ffffff" : "#12ffffff") : "transparent"                          // Glass: the sheet the bench lies on
    readonly property color paneEdge: light ? "#b3ffffff" : "#26ffffff"
    readonly property color slab: glass ? (light ? "#f4f7fa" : "#212a35") : light ? "#f8f9f8" : "#2c3032"             // lists and questions that float
    readonly property color field: glass ? (light ? "#a6ffffff" : "#1affffff") : light ? "#f8f9f8" : "#181b1c"
    readonly property color hover: glass ? (light ? "#80ffffff" : "#24ffffff") : light ? "#14182022" : "#14ffffff"
    readonly property color good: light ? "#2c6242" : "#9bd0ac"
    readonly property color warn: light ? "#7a4e0c" : "#e6bd7c"
    readonly property color bad: light ? "#9b2f27" : "#ffaca4"
    // ---- the one accent: soft lamp green, or the one the owner picked
    readonly property bool own: { backend.accent; return !backend.get("accent") }
    readonly property color accent: own ? (light ? "#17705b" : "#8fcfba") : backend.accent
    readonly property color accentInk: shine(accent) > 0.30 ? "#0b1f19" : "#ffffff"
    readonly property color accentText: { var b = glass ? (light ? 0.58 : 0.07) : shine(bench1), c = accent           // the accent for words, readable (4.5 : 1)
        for (var t = 0; t <= 1; t += 0.05) { c = mix(accent, ink, t); var s = shine(c); if ((Math.max(s, b) + 0.05) / (Math.min(s, b) + 0.05) >= 4.5) break }
        return c }
    function shine(c) { function l(x) { return x <= 0.04045 ? x / 12.92 : Math.pow((x + 0.055) / 1.055, 2.4) } return 0.2126 * l(c.r) + 0.7152 * l(c.g) + 0.0722 * l(c.b) }
    function mix(c, d, t) { return Qt.rgba(c.r + (d.r - c.r) * t, c.g + (d.g - c.g) * t, c.b + (d.b - c.b) * t, 1) }
    // ---- the keyboard: silver by day, gunmetal by night
    readonly property color well: light ? "#303436" : "#0c0d0e"
    readonly property color cap: light ? "#f2f3f1" : "#566066"
    readonly property color capInk: light ? "#33383a" : "#eef1f1"
    readonly property color capDark: light ? "#5a6063" : "#2f3336"
    readonly property color capDarkInk: light ? "#f0f2f1" : "#c9d0d2"
    readonly property var metal: light ? ["#d5d8d7", "#e6e8e7", "#d2d5d4", "#c6cac9"] : ["#43474a", "#4b5053", "#3d4144", "#34383a"]
    readonly property color metalEdge: light ? "#f6f8f7" : "#5b6063"

    // ---- type: Barlow; the narrow cut for the legends of the keys. Numbers are equally wide everywhere
    readonly property string family: { backend.uiFont; return backend.get("ui_font") || "Barlow" }
    readonly property string narrow: { backend.uiFont; return backend.get("ui_font") || "Barlow Semi Condensed" }
    readonly property real fscale: backend.fontScale
    function fs(px) { return Math.round(px * fscale) }
    readonly property int tiny: fs(12)
    readonly property int small: fs(13)
    readonly property int body: fs(15)
    readonly property int head: fs(18)
    readonly property int title: fs(28)
    // ---- space
    readonly property int s1: 4
    readonly property int s2: 8
    readonly property int s3: 12
    readonly property int s4: 16
    readonly property int s5: 24
    readonly property int s6: 32
    readonly property int s7: 48
    readonly property int r: glass ? 9 : 7
    readonly property int ctl: 34                // the height of a control
    // ---- the keyboard made small: where the place beside it begins, and how high that is (set by the window)
    property real besideX: 620
    property real besideH: 234
    // ---- movement, thousandths of a second; 0 when the owner or the system wants none
    readonly property bool moves: { backend.animations; return board.moves }
    function d(ms) { return moves ? ms : 0 }
    readonly property int press: d(90)
    readonly property int quick: d(200)
    readonly property int quickOut: d(130)
    readonly property int turn: d(280)
    readonly property int wake: d(800)
    readonly property int easeIn: Easing.OutCubic
    readonly property int easeOut: Easing.OutQuad
    // springs without overshoot, for things that are pushed or dragged
    readonly property real spring: 5.2
    readonly property real damping: 0.52
}
