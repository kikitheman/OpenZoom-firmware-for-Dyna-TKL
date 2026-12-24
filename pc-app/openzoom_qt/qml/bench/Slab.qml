import QtQuick
import QtQuick.Effects
import ".." as Now

// The surface of a list, a hint or a question that floats. Glass: the window behind it, blurred.
Item {
    id: p
    property real radius: Ui.r + 3
    readonly property bool blur: Ui.glass && Now.Theme.scene !== null && GraphicsInfo.api !== GraphicsInfo.Software && GraphicsInfo.api !== GraphicsInfo.Unknown
    RectangularShadow { anchors.fill: parent; radius: p.radius; blur: 28; spread: 0; offset: Qt.vector2d(0, 8); color: Ui.light ? "#38182022" : "#80000000" }
    Rectangle { visible: !p.blur; anchors.fill: parent; radius: p.radius; color: Ui.slab; border.width: 1; border.color: Ui.light ? "#c9cecd" : "#474d50" }
    Loader { anchors.fill: parent; active: p.blur && p.visible; source: "../GlassPane.qml"; onLoaded: item.radius = Qt.binding(() => p.radius) }
    // nearly solid: what lies below may shine through a little, but never get between the words
    Rectangle { visible: p.blur; anchors.fill: parent; anchors.margins: 1; radius: p.radius - 1; antialiasing: true; color: Qt.alpha(Ui.light ? "#f4f7fa" : "#10161e", Ui.light ? 0.80 : 0.84) }
}
