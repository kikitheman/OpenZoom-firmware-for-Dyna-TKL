import QtQuick

// The surface of something that floats over the page: a list, a question, the save bar. Flat: a plain surface. Glass: the page
// below it, blurred; plain again where the graphics cannot do that.
Item {
    id: p
    property real radius: Theme.r
    readonly property bool blur: Theme.glass && Theme.scene !== null && GraphicsInfo.api !== GraphicsInfo.Software && GraphicsInfo.api !== GraphicsInfo.Unknown
    Rectangle { visible: ld.status !== Loader.Ready; anchors.fill: parent; radius: p.radius; color: Theme.solid; border.width: 1; border.color: Theme.border }
    Loader { id: ld; anchors.fill: parent; active: p.blur && p.visible; source: "GlassPane.qml"; onLoaded: item.radius = Qt.binding(() => p.radius) }
}
