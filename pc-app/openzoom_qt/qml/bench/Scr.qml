import QtQuick

// The keyboard's small screen, lifted out and shown large, with a choice of its page. drag: its parts can be moved with the mouse.
Item {
    id: s
    property bool drag: false
    default property alias more: r.data
    // it comes out of the keyboard at its left
    property real out: 0
    Component.onCompleted: out = 1
    Behavior on out { enabled: Ui.moves; NumberAnimation { duration: Ui.turn + 60; easing.type: Easing.OutCubic } }
    implicitHeight: glass_.height + 44
    Rectangle { id: glass_; width: Math.min(parent.width, (Ui.besideH - (Ui.glass ? 60 : 44)) * 320 / 172 + 16); height: Math.round((width - 16) * 172 / 320) + 16; radius: 12; color: "#08090a"; border.width: 1; border.color: Ui.light ? "#8f9696" : "#000000"
        transformOrigin: Item.TopLeft; scale: 0.34 + 0.66 * s.out; x: -110 * (1 - s.out); y: 16 * (1 - s.out)
        Image { x: 8; y: 8; width: parent.width - 16; height: parent.height - 16; cache: false; asynchronous: true; retainWhileLoading: true; smooth: true; mipmap: false; source: "image://themepreview/frame?" + themeModel.revision
            Accessible.role: Accessible.Graphic; Accessible.name: "The keyboard's screen: " + themeModel.previewPage
            MouseArea { anchors.fill: parent; enabled: s.drag; cursorShape: s.drag ? Qt.OpenHandCursor : Qt.ArrowCursor
                onPressed: (m) => themeModel.layoutPress(m.x / width, m.y / height)
                onPositionChanged: (m) => { if (pressed) themeModel.layoutDrag(m.x / width, m.y / height) }
                onReleased: themeModel.layoutRelease() } } }
    Row { id: r; y: glass_.height + 10; spacing: 10; width: parent.width
        Drop { objectName: "previewPage"; label: "Page in the preview"; width: Math.min(196, glass_.width * 0.5); model: themeModel.pages; current: themeModel.previewPage; onPicked: (v) => themeModel.setState("page", v) } }
}
