import QtQuick

// The picture of the keyboard's screen with a choice of its page. drag: its parts can be moved with the mouse.
Column {
    id: p
    property bool drag: false
    width: parent ? parent.width : 320
    spacing: 10
    Dropdown { objectName: "previewPage"; width: parent.width; model: themeModel.pages; current: themeModel.previewPage; onPicked: (v) => themeModel.setState("page", v) }
    Rectangle { width: parent.width; height: width * 344 / 640; radius: Theme.r; color: "#000"; clip: true
        Image { anchors.fill: parent; cache: false; smooth: false; source: "image://themepreview/frame?" + themeModel.revision }
        MouseArea { anchors.fill: parent; enabled: p.drag
            onPressed: (m) => themeModel.layoutPress(m.x / width, m.y / height)
            onPositionChanged: (m) => { if (pressed) themeModel.layoutDrag(m.x / width, m.y / height) }
            onReleased: themeModel.layoutRelease() } }
}
