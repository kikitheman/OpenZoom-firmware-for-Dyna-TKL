import QtQuick
import QtQuick.Dialogs
import QtQuick.Window

PageScroll {
    id: page
    property real frame: 0
    // the preview plays only while it can be seen: not on another page, not with the window in the tray or minimised
    readonly property bool shown: page.visible && Window.visibility !== Window.Hidden && Window.visibility !== Window.Minimized
    Timer { interval: gifModel.delayAt(Math.floor(page.frame)); repeat: true; running: gifModel.frameCount > 1 && page.shown
        onTriggered: page.frame = (page.frame + 1) % gifModel.frameCount }
    Connections { target: gifModel
        function onProgressChanged(f) { up.progress = f }
        function onFinished(ok, text) { up.progress = 1; up.finish(ok ? "Uploaded" : (text === "Cancelled" ? "Cancelled" : "Upload failed"), ok); upNote.show(text, ok) }
        function onLoadedChanged() { page.frame = 0 }
    }
    DropArea { anchors.fill: parent; onDropped: (d) => { if (d.hasUrls && d.urls.length > 0) gifModel.load(d.urls[0].toString()) } }
    FileDialog { id: dlg; nameFilters: ["Images (*.gif *.png *.jpg *.jpeg *.bmp *.webp)"]; onAccepted: gifModel.load(selectedFile.toString()) }

    Column { width: parent.width; spacing: 14
        Card { width: parent.width
            Column { spacing: 12; width: parent.width
                Text { text: "Picture or GIF"; color: Theme.fg; font.pixelSize: Theme.fs(17); font.bold: true }
                Row { spacing: 12
                    MorphButton { id: pick; text: "Choose a file..."; width: 200; onClicked: dlg.open() }
                    Text { anchors.verticalCenter: parent.verticalCenter; text: gifModel.fileName; color: Theme.dim; font.pixelSize: Theme.fs(14); elide: Text.ElideMiddle; width: 400 }
                }
                Rectangle { width: Math.min(parent.width, 640); height: width * 172 / 320; radius: 10; color: "#000"; clip: true
                    Image { anchors.fill: parent; cache: false; smooth: true; visible: gifModel.loaded
                        source: gifModel.loaded ? "image://gifframe/" + Math.floor(page.frame) + "?" + gifModel.fileName + gifModel.frameCount : "" }
                    Text { anchors.centerIn: parent; visible: !gifModel.loaded; text: "No picture chosen"; color: Theme.dim; font.pixelSize: Theme.fs(14) } }
                Text { width: parent.width; wrapMode: Text.WordWrap; color: Theme.dim; font.pixelSize: Theme.fs(13); text: gifModel.info }
            } }
        Card { width: parent.width
            Column { spacing: 8; width: parent.width
                Text { text: "Upload"; color: Theme.fg; font.pixelSize: Theme.fs(17); font.bold: true }
                Row { spacing: 12; height: 38
                    Text { anchors.verticalCenter: parent.verticalCenter; width: 120; text: "Fit to screen"; color: Theme.fg; font.pixelSize: Theme.fs(14) }
                    Dropdown { id: md; anchors.verticalCenter: parent.verticalCenter; width: 240; model: gifModel.modes; current: gifModel.mode
                        onPicked: (v) => { gifModel.mode = v; md.current = v } } }
                Row { spacing: 12; height: 38
                    Text { anchors.verticalCenter: parent.verticalCenter; width: 120; text: "Compression"; color: Theme.fg; font.pixelSize: Theme.fs(14) }
                    Dropdown { id: cp; anchors.verticalCenter: parent.verticalCenter; width: 240; model: gifModel.compressions; current: gifModel.compression
                        onPicked: (v) => { gifModel.compression = v; cp.current = v } } }
                Row { spacing: 12; height: 38
                    Text { anchors.verticalCenter: parent.verticalCenter; width: 120; text: "GIF speed (stock screen)"; color: Theme.fg; font.pixelSize: Theme.fs(13); wrapMode: Text.WordWrap }
                    GradSlider { anchors.verticalCenter: parent.verticalCenter; width: 240; from: 1; to: gifModel.speedLevels; value: gifModel.speed; onMoved: (v) => gifModel.speed = Math.round(v) }
                    Text { anchors.verticalCenter: parent.verticalCenter; text: gifModel.speedText; color: Theme.dim; font.pixelSize: Theme.fs(13) } }
                Row { spacing: 12
                    MorphButton { id: up; text: "Upload to keyboard"; width: 280; enabled: gifModel.loaded && !gifModel.busy
                        onClicked: { begin(); gifModel.upload() } }
                    MorphButton { text: "Cancel"; width: 140; enabled: gifModel.busy; onClicked: gifModel.cancel() }
                    MorphButton { text: logCard.visible ? "Hide log" : "Show log"; width: 140; onClicked: logCard.visible = !logCard.visible }
                }
                Notice { id: upNote; width: parent.width }
            } }
        Card { id: logCard; width: parent.width; visible: false
            Column { spacing: 8; width: parent.width
                Text { text: "Log"; color: Theme.fg; font.pixelSize: Theme.fs(17); font.bold: true }
                Text { width: parent.width; wrapMode: Text.WrapAnywhere; color: Theme.dim; font.family: "Consolas"; font.pixelSize: Theme.fs(12)
                    text: gifModel.logText === "" ? "Nothing yet." : gifModel.logText }
            } }
    }
}
