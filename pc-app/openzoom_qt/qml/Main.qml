import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

ApplicationWindow {
    id: win
    width: 1240
    height: 800
    minimumWidth: 900
    minimumHeight: 600
    visible: true
    title: "OpenZoomTKL Toolbox"
    color: Theme.bg
    font.family: Theme.family

    onClosing: (close) => { if (shell.quitting) return; if (updater.writing) { close.accepted = false; win.askQuit(); return } if (shell.closeToTray()) { close.accepted = false; shell.hideToTray() } else shell.quit_app() }
    property int page: backend.startPage()
    onPageChanged: backend.rememberPage(page)
    function askQuit() { if (!win.visible) shell.show_window(); quitDialog.open() }
    Connections { target: shell; function onQuitConfirmRequested() { win.askQuit() } }
    readonly property var pages: [
        { name: "GIF Upload", icon: "▣", sub: "Upload a picture or GIF to the keyboard's display" },
        { name: "Keyboard", icon: "⌨", sub: "Lighting, keymap and per-key colours" },
        { name: "Screen", icon: "▭", sub: "Weather, time, live PC data, now playing, notifications and extras for the keyboard screen" },
        { name: "Screen Theme", icon: "✦", sub: "Colours, clock and fonts of the keyboard screen's status page" },
        { name: "Settings", icon: "⚙", sub: "How the app itself behaves" }
    ]

    // ---- side menu
    Rectangle {
        id: side
        width: 244; height: parent.height; color: Theme.side
        Column {
            x: 18; y: 22; width: parent.width - 36; spacing: 22
            Row {
                spacing: 12
                Rectangle { width: 42; height: 42; radius: 12; color: Theme.accent
                    Text { anchors.centerIn: parent; text: "OZ"; color: Theme.accentFg; font.pixelSize: Theme.fs(16); font.bold: true } }
                Column { anchors.verticalCenter: parent.verticalCenter
                    Text { text: "OpenZoom"; color: Theme.fg; font.pixelSize: Theme.fs(18); font.bold: true }
                    Text { text: "Zoom TKL Dyna"; color: Theme.dim; font.pixelSize: Theme.fs(12) } }
            }
            Text { text: "MENU"; color: Theme.dim; font.pixelSize: Theme.fs(11); font.bold: true; leftPadding: 6 }
            SideMenu { width: parent.width; pages: win.pages; current: win.page; onPicked: (i) => win.page = i }
        }
        Row { x: 24; anchors.bottom: parent.bottom; anchors.bottomMargin: 32; spacing: 8
            Rectangle { width: 9; height: 9; radius: 4.5; anchors.verticalCenter: parent.verticalCenter; color: backend.connected ? Theme.good : Theme.dim }
            Text { text: backend.connected ? "Keyboard connected" : "Not connected"; color: Theme.dim; font.pixelSize: Theme.fs(12) } }
        Text { anchors.left: parent.left; anchors.leftMargin: 24; anchors.bottom: parent.bottom; anchors.bottomMargin: 8; text: "Open source - GPL-3.0"; color: Theme.dim; font.pixelSize: Theme.fs(11) }
    }

    // ---- page header and pages
    Item {
        anchors { left: side.right; right: parent.right; top: parent.top; bottom: parent.bottom; margins: 26 }
        Column {
            id: head
            width: parent.width
            Rectangle { width: 36; height: 4; radius: 2; color: Theme.accent }
            Item { width: 1; height: 8 }
            Text { text: win.pages[win.page].name; color: Theme.fg; font.pixelSize: Theme.fs(30); font.bold: true }
            Text { text: win.pages[win.page].sub; color: Theme.dim; font.pixelSize: Theme.fs(13) }
        }
        // pages are created the first time they are shown
        Item {
            id: stage
            anchors { top: head.bottom; topMargin: 18; left: parent.left; right: parent.right; bottom: parent.bottom }
            Repeater {
                model: 5
                Loader {
                    anchors.fill: parent
                    active: false
                    property bool seen: win.page === index
                    onSeenChanged: if (seen) active = true
                    Component.onCompleted: if (seen) active = true
                    opacity: seen ? 1 : 0
                    visible: opacity > 0.01
                    Behavior on opacity { NumberAnimation { duration: Theme.d(200) } }
                    source: ["PageGif.qml", "PageKeyboard.qml", "PageScreen.qml", "PageTheme.qml", "PageSettings.qml"][index]
                }
            }
        }
    }

    ConfirmDialog {
        id: quitDialog
        title: "Quit while writing?"
        message: updater.closeWarning
        onAccepted: shell.stopWritingAndQuit()
    }
}
