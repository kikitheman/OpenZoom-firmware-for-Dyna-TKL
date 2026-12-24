pragma Singleton
import QtQuick

// Colours, sizes and motion shared by every control. The accent follows the app setting (backend.accent), so changing it
// recolours the whole window at once. d(ms) scales a duration by the "Smooth animations" setting (0 = jump to the end).
QtObject {
    readonly property bool light: backend ? backend.light : false
    // the Glass style: the same names, see-through, over the picture of backdrop.py
    readonly property bool glass: backend ? backend.glass : false
    property Item scene: null           // what a floating part blurs (set by Main.qml)
    signal frame()                      // before every picture the window draws (sent by Main.qml)
    property real under: 0              // room at the end of a page for the save bar that floats over it
    function a(c, part) { return Qt.rgba(c.r, c.g, c.b, part) }
    readonly property int r: glass ? 11 : 6             // corners of buttons and fields
    readonly property int rCard: glass ? 20 : 10
    // canvas, surface, sunken, line, ink, muted (docs/ux-redesign.md, section 5)
    readonly property color bg: glass ? (light ? "#e3e9f1" : "#0b1017") : light ? "#f2f3f2" : "#161a1b"
    readonly property color solid: glass ? (light ? "#f4f7fa" : "#212a35") : light ? "#fafbfa" : "#1c2122"      // a surface nothing shines through
    readonly property color panel: glass ? (light ? "#a6ffffff" : "#1affffff") : solid
    readonly property color key: glass ? (light ? "#b8ffffff" : "#1cffffff") : bg
    readonly property color soft: glass ? (light ? "#e6ffffff" : "#33ffffff") : light ? "#e7eae8" : "#262c2d"
    readonly property color border: glass ? (light ? "#24182838" : "#2effffff") : light ? "#d9ddda" : "#30383a"
    readonly property color card: light ? "#73ffffff" : "#12ffffff"             // Glass only: the sheet a group lies on, its edge, its shine
    readonly property color edge: light ? "#b3ffffff" : "#26ffffff"
    readonly property color shine: light ? "#ffffffff" : "#80ffffff"
    readonly property color fg: glass ? (light ? "#141b21" : "#f3f6f8") : light ? "#20272a" : "#e3e8e6"
    readonly property color dim: glass ? (light ? "#404c56" : "#bcc6ce") : light ? "#5a6569" : "#99a5a7"
    readonly property color trough: glass ? (light ? "#40182838" : "#47ffffff") : light ? "#cdd3d0" : "#3a4446"
    readonly property color good: glass ? (light ? "#25593a" : "#a5d9b5") : light ? "#3f6b4f" : "#8fbb9d"
    readonly property color warn: glass ? (light ? "#6e4508" : "#efc985") : light ? "#8a5a12" : "#d8ae6b"
    readonly property color warnWash: glass ? a(warn, 0.16) : light ? "#f3ead9" : "#2f291d"
    readonly property color bad: glass ? (light ? "#94291f" : "#ffaaa2") : light ? "#a13b34" : "#e08a82"
    readonly property color badWash: glass ? a(bad, 0.18) : Qt.tint(panel, a(bad, 0.14))
    readonly property color accent: backend ? backend.accent : "#93b4bc"
    // the accent for words: as much nearer to the ink as it takes to be readable (4.5 : 1)
    function shineOf(c) { function l(x) { return x <= 0.04045 ? x / 12.92 : Math.pow((x + 0.055) / 1.055, 2.4) } return 0.2126 * l(c.r) + 0.7152 * l(c.g) + 0.0722 * l(c.b) }
    readonly property color link: { var b = glass ? (light ? 0.58 : 0.07) : shineOf(bg), c = accent
        for (var t = 0; t <= 1; t += 0.05) {
            c = Qt.rgba(accent.r + (fg.r - accent.r) * t, accent.g + (fg.g - accent.g) * t, accent.b + (fg.b - accent.b) * t, 1)
            var s = shineOf(c); if ((Math.max(s, b) + 0.05) / (Math.min(s, b) + 0.05) >= 4.5) break }
        return c }
    // the light fill of what is chosen: the accent, mostly thinned out
    readonly property color wash: glass ? a(accent, light ? 0.24 : 0.36) : Qt.tint(panel, a(accent, light ? 0.16 : 0.17))
    readonly property color accentFg: (accent.r * 0.299 + accent.g * 0.587 + accent.b * 0.114) > 0.5 ? "#12191b" : "#f7faf9"
    // the menu: a calm tone of the accent, and one soft colour per area
    readonly property color side: glass ? card : Qt.tint(light ? "#eceeed" : "#14181a", a(accent, light ? 0.10 : 0.09))
    readonly property var areas: glass ? (light ? ["#1f4f82", "#6b3a80", "#1f5733", "#7a4012", "#404c59"] : ["#9cc8f5", "#d9b4ec", "#a3dfb6", "#f5bf8e", "#c2cedb"])
                                       : light ? ["#2f5f92", "#7c4c91", "#2f6944", "#8c4e1c", "#505c69"] : ["#7fb0e0", "#c29ad6", "#86c29a", "#e0a672", "#a3b1c0"]
    function area(i) { return areas[i % areas.length] }
    function areaWash(i) { var c = Qt.color(area(i)); return glass ? a(c, light ? 0.20 : 0.26) : Qt.tint(side, a(c, light ? 0.17 : 0.20)) }
    readonly property string family: backend ? backend.uiFont : "Segoe UI"
    readonly property real motion: backend ? (backend.animations ? 1 : 0) : 1
    readonly property real fscale: backend ? backend.fontScale : 1
    function fs(px) { return Math.round(px * fscale) }
    function d(ms) { return Math.round(ms * motion) }
}
