import QtQuick
import QtQuick.Controls

ApplicationWindow {
    id: win
    width: 1240
    height: 800
    minimumWidth: 900
    minimumHeight: 600
    visible: true
    title: "OpenZoomTKL Toolbox"                     // DEPRECATED window (python -m openzoom_qt --old): no new functions here. The app's window is bench/Bench.qml
    color: Theme.bg
    font.family: Theme.family
    onAfterAnimating: if (Theme.glass) Theme.frame()

    onClosing: (close) => { if (shell.quitting) return; if (updater.writing) { close.accepted = false; win.askQuit(); return } if (shell.closeToTray()) { close.accepted = false; shell.hideToTray() } else shell.quit_app() }
    function askQuit() { if (!win.visible) shell.show_window(); quitDialog.open() }
    Connections { target: shell; function onQuitConfirmRequested() { win.askQuit() } }

    // a playing preview is drawn only while it can be seen (not on another page, not in the tray, not minimised)
    readonly property bool previewSeen: (nav.page === "theme" || nav.page === "pages") && visibility !== Window.Hidden && visibility !== Window.Minimized
    onPreviewSeenChanged: themeModel.setPreviewShown(previewSeen)
    Component.onCompleted: themeModel.setPreviewShown(previewSeen)

    // everything a floating part (save bar, lists, questions) may lie over
    Item {
        id: scene
        anchors.fill: parent
        Component.onCompleted: Theme.scene = scene
        Image { visible: Theme.glass; anchors.fill: parent; fillMode: Image.PreserveAspectCrop
            source: Theme.glass ? "image://backdrop/" + (Theme.light ? "light/" : "dark/") + String(Theme.accent).slice(-6) : "" }
        Item {
            id: side
            width: 240; height: parent.height
            Rectangle { visible: !Theme.glass; anchors.fill: parent; color: Theme.side }
            Sheet { x: 8; y: 8; width: parent.width - 14; height: parent.height - 16 }
            Rectangle { visible: !Theme.glass; anchors.right: parent.right; width: 1; height: parent.height; color: Theme.border }
            Column { id: brand; x: 24; y: 24
                Txt { text: "OpenZoom"; font.pixelSize: Theme.fs(16); font.weight: Font.DemiBold; color: Theme.link }
                Txt { objectName: "credit"; text: "By Athomix"; font.pixelSize: Theme.fs(12); font.weight: Font.DemiBold; color: Theme.dim } }
            Flickable { x: 14; anchors.top: brand.bottom; anchors.topMargin: 20; anchors.bottom: dev.top; anchors.bottomMargin: 8; width: parent.width - 29; contentHeight: menu.height; clip: true; boundsBehavior: Flickable.StopAtBounds
                AreaMenu { id: menu; width: parent.width } }
            DeviceLine { id: dev; x: 14; width: parent.width - 29; anchors.bottom: parent.bottom; anchors.bottomMargin: Theme.glass ? 14 : 10 }
        }

        Item {
            id: main
            anchors { left: side.right; right: parent.right; top: parent.top; bottom: parent.bottom }
            Item { id: worn; width: parent.width; height: services.smart.warning !== "" ? wb.height + 20 : 0; visible: height > 0
                Bar { id: wb; x: 36; y: 14; width: Math.min(parent.width - 72, 1168); bad: true; text: "!  " + services.smart.warning
                    MorphButton { text: "Show"; onClicked: nav.go("health") }
                    MorphButton { text: "OK"; onClicked: services.smart.warningSeen() } } }
            // pages are created the first time they are shown
            Item {
                id: stage
                property int last: -1               // the page shown before, by its place in the menu
                anchors { top: worn.bottom; left: parent.left; right: parent.right; bottom: parent.bottom; bottomMargin: Theme.glass ? 0 : bar.height }
                Repeater {
                    model: nav.pages
                    Loader {
                        id: pl
                        objectName: "page_" + modelData
                        width: stage.width; height: stage.height
                        active: false
                        readonly property bool seen: nav.page === modelData
                        function come() { if (!seen) return; active = true; leave.stop(); stage.last = index; arrive.restart() }
                        // the new page comes from where it lies in the menu, a few pixels, while it fades in; the old one is gone sooner
                        onSeenChanged: if (seen) { opacity = 0; y = stage.last < 0 ? 0 : index >= stage.last ? 14 : -14; come() } else { arrive.stop(); leave.restart() }
                        Component.onCompleted: if (seen) { active = true; stage.last = index }
                        opacity: seen ? 1 : 0
                        visible: seen || opacity > 0
                        enabled: seen
                        z: seen ? 1 : 0
                        ParallelAnimation { id: arrive
                            NumberAnimation { target: pl; property: "opacity"; to: 1; duration: Theme.d(170); easing.type: Easing.OutQuad }
                            NumberAnimation { target: pl; property: "y"; to: 0; duration: Theme.d(210); easing.type: Easing.OutCubic } }
                        NumberAnimation { id: leave; target: pl; property: "opacity"; to: 0; duration: Theme.d(70) }
                        source: modelData.charAt(0).toUpperCase() + modelData.slice(1) + "Page.qml"
                    }
                }
            }
        }
    }
    SaveBar { id: bar; x: main.x; width: main.width; anchors.bottom: parent.bottom }
    Binding { target: Theme; property: "under"; value: Theme.glass ? bar.height : 0 }

    ConfirmDialog {
        id: quitDialog
        title: "Quit while writing?"
        message: updater.closeWarning
        onAccepted: shell.stopWritingAndQuit()
    }
}
