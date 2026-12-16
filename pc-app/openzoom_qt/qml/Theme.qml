pragma Singleton
import QtQuick

// Colours, sizes and motion shared by every control. The accent follows the app setting (backend.accent), so changing it
// recolours the whole window at once. d(ms) scales a duration by the "Smooth animations" setting (0 = jump to the end).
QtObject {
    readonly property color bg: "#13161c"
    readonly property color side: "#0f1217"
    readonly property color panel: "#1b1f28"
    readonly property color soft: "#262c38"
    readonly property color btn: "#262c38"
    readonly property color btnHi: "#343c4d"
    readonly property color trough: "#323a4a"
    readonly property color border: "#2a3040"
    readonly property color fg: "#eceef2"
    readonly property color dim: "#8e96a6"
    readonly property color knob: "#b4bccd"
    readonly property color good: "#30d18c"
    readonly property color bad: "#f26d6d"
    readonly property color accent: backend ? backend.accent : "#ff8a3d"
    readonly property color accentHi: Qt.lighter(accent, 1.22)
    readonly property color accentLo: Qt.darker(accent, 1.16)
    readonly property color accentFg: (accent.r * 0.299 + accent.g * 0.587 + accent.b * 0.114) > 0.55 ? "#10131a" : "#ffffff"
    readonly property string family: backend ? backend.uiFont : "Segoe UI"
    readonly property real motion: backend ? (backend.animations ? 1 : 0) : 1
    function d(ms) { return Math.round(ms * motion) }
}
