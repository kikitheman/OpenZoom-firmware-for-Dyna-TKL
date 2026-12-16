pragma Singleton
import QtQuick

// Colours, sizes and motion shared by every control. The accent follows the app setting (backend.accent), so changing it
// recolours the whole window at once. d(ms) scales a duration by the "Smooth animations" setting (0 = jump to the end).
QtObject {
    readonly property bool light: backend ? backend.light : false
    readonly property color bg: light ? "#f3f4f7" : "#13161c"
    readonly property color side: light ? "#e6e8ee" : "#0f1217"
    readonly property color panel: light ? "#ffffff" : "#1b1f28"
    readonly property color soft: light ? "#e4e7ee" : "#262c38"
    readonly property color btnFill: light ? "#ffffff" : "#0a0c11"
    readonly property color btnFillHi: light ? "#f1f3f8" : "#151922"
    readonly property color btnEdge: light ? "#c9cfdb" : "#363a43"
    readonly property color btnEdgeHi: light ? "#aab2c3" : "#53575f"
    readonly property color btn: light ? "#e4e7ee" : "#262c38"
    readonly property color btnHi: light ? "#d3d8e2" : "#343c4d"
    readonly property color trough: light ? "#c4cad6" : "#323a4a"
    readonly property color border: light ? "#d0d5df" : "#2a3040"
    readonly property color fg: light ? "#1b1f28" : "#eceef2"
    readonly property color dim: light ? "#5d6575" : "#8e96a6"
    readonly property color knob: light ? "#ffffff" : "#b4bccd"
    readonly property color good: light ? "#1a9f66" : "#30d18c"
    readonly property color bad: light ? "#d23f3f" : "#f26d6d"
    readonly property color accent: backend ? backend.accent : "#ff8a3d"
    readonly property color accentHi: Qt.lighter(accent, 1.22)
    readonly property color accentLo: Qt.darker(accent, 1.16)
    readonly property color accentFg: (accent.r * 0.299 + accent.g * 0.587 + accent.b * 0.114) > 0.55 ? "#10131a" : "#ffffff"
    readonly property string family: backend ? backend.uiFont : "Segoe UI"
    readonly property real motion: backend ? (backend.animations ? 1 : 0) : 1
    readonly property real fscale: backend ? backend.fontScale : 1
    function fs(px) { return Math.round(px * fscale) }
    function d(ms) { return Math.round(ms * motion) }
}
