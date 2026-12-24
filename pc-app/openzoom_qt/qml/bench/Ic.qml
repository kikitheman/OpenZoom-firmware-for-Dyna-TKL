import QtQuick
import QtQuick.Shapes

// The app's own icons: one line, round ends, drawn on a 16 x 16 grid.
Shape {
    id: ic
    property string name: ""
    property color c: Ui.ink
    property real s: 16
    property real stroke: 1.5
    readonly property var forms: ({
        up: "M8 13V3M4 7l4-4 4 4", down: "M8 3v10M4 9l4 4 4-4", left: "M13 8H3M7 4L3 8l4 4", right: "M3 8h10M9 4l4 4-4 4",
        check: "M3 8.5l3.2 3.2L13 4.8", close: "M4 4l8 8M12 4l-8 8", find: "M11.2 11.2L14 14M7.2 12a4.8 4.8 0 1 0 0-9.6a4.8 4.8 0 0 0 0 9.6",
        fold: "M4 6l4 4 4-4", go: "M6 4l4 4-4 4", warn: "M8 2.5L14 13.2H2zM8 6.6v3M8 11.3v.2", undo: "M3 6.5h6.6a3.4 3.4 0 0 1 0 6.8H6M5.8 3.5L3 6.5l2.8 3",
        plug: "M5.5 2v3.5M10.5 2v3.5M3.8 5.5h8.4v2.3a4.2 4.2 0 0 1-8.4 0zM8 12v2.4", turnleft: "M4.2 11.8a5.2 5.2 0 1 0-.6-6.2M3.4 2.6v3.2h3.2", turnright: "M11.8 11.8a5.2 5.2 0 1 1 .6-6.2M12.6 2.6v3.2H9.4",
        push: "M8 2v6M5.4 5.6L8 8.2l2.6-2.6M3 12.6h10", minus: "M3.5 8h9", plus: "M3.5 8h9M8 3.5v9" })
    width: s; height: s
    preferredRendererType: Shape.CurveRenderer
    ShapePath { strokeColor: ic.c; strokeWidth: ic.stroke; fillColor: "transparent"; capStyle: ShapePath.RoundCap; joinStyle: ShapePath.RoundJoin
        scale: Qt.size(ic.s / 16, ic.s / 16)
        PathSvg { path: ic.forms[ic.name] || "" } }
}
