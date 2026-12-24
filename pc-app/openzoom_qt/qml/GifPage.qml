import QtQuick
import QtQuick.Dialogs
import QtQuick.Window

Page {
    id: page
    objectName: "gifPage"
    title: "Picture or GIF"
    lead: "Your own picture on the keyboard's screen, as a page of its own."
    need: "gif"
    property real frame: 0
    // the preview plays only while it can be seen: not on another page, not with the window in the tray or minimised
    readonly property bool shown: page.visible && Window.visibility !== Window.Hidden && Window.visibility !== Window.Minimized
    Timer { interval: gifModel.delayAt(Math.floor(page.frame)); repeat: true; running: gifModel.frameCount > 1 && page.shown
        onTriggered: page.frame = (page.frame + 1) % gifModel.frameCount }
    Connections { target: gifModel
        function onProgressChanged(f) { up.progress = f }
        function onFinished(ok, text) { up.progress = 1; up.finish(ok ? "Uploaded" : (text === "Cancelled" ? "Cancelled" : "Upload failed"), ok); said.text = text; said.color = ok ? Theme.good : Theme.bad }
        function onLoadedChanged() { page.frame = 0 } }
    FileDialog { id: dlg; nameFilters: ["Images (*.gif *.png *.jpg *.jpeg *.bmp *.webp)"]; onAccepted: gifModel.load(selectedFile.toString()) }
    Section { title: "Picture"; note: "GIF, PNG, JPG, BMP or WebP. You can also drop a file on the picture."; line: false
        Rectangle { width: Math.min(parent.width, 560); height: width * 172 / 320; radius: Theme.r; color: "#000"; clip: true; border.width: drop.containsDrag ? 2 : 0; border.color: Theme.accent
            Image { anchors.fill: parent; cache: false; smooth: true; visible: gifModel.loaded
                source: gifModel.loaded ? "image://gifframe/" + Math.floor(page.frame) + "?" + gifModel.fileName + gifModel.frameCount : "" }
            Txt { anchors.centerIn: parent; visible: !gifModel.loaded; text: "No picture chosen"; color: "#99a5a7" }
            DropArea { id: drop; anchors.fill: parent; onDropped: (d) => { if (d.hasUrls && d.urls.length > 0) gifModel.load(d.urls[0].toString()) } } }
        Item { width: 1; height: 10 }
        Row { spacing: 12; width: parent.width
            MorphButton { id: pick; text: "Choose a file..."; onClicked: dlg.open() }
            Say { anchors.verticalCenter: parent.verticalCenter; width: parent.width - pick.width - 12; text: gifModel.fileName; elide: Text.ElideMiddle; wrapMode: Text.NoWrap } }
        Say { topPadding: 6; text: gifModel.info } }
    Section { title: "Upload"
        SetRow { text: "Fit to screen"; Dropdown { width: 220; model: gifModel.modes; current: gifModel.mode; onPicked: (v) => { gifModel.mode = v; current = v } } }
        SetRow { text: "Compression"; Dropdown { width: 220; model: gifModel.compressions; current: gifModel.compression; onPicked: (v) => { gifModel.compression = v; current = v } } }
        SetRow { text: "Speed"; sub: "Only for the original screen firmware. " + gifModel.speedText
            GradSlider { anchors.verticalCenter: parent.verticalCenter; width: 180; from: 1; to: gifModel.speedLevels; value: gifModel.speed; label: "Speed"; onMoved: (v) => gifModel.speed = Math.round(v) } }
        SettingRow { kind: "spin"; key: "default_gif_speed"; label: "Speed to start with"; sub: "0: the one used last"; from: 0; to: gifModel.speedLevels }
        Item { width: 1; height: 10 }
        Row { spacing: 8
            MorphButton { id: up; objectName: "upload"; text: "Upload to keyboard"; primary: true; enabled: gifModel.loaded && !gifModel.busy && reach.link !== "ble"; onClicked: { begin(); said.text = ""; gifModel.upload() } }
            MorphButton { text: "Cancel"; visible: gifModel.busy; onClicked: gifModel.cancel() } }
        Txt { id: said; visible: text !== ""; width: parent.width; wrapMode: Text.WordWrap; topPadding: 8 } }
    Fold { title: "Details"; sub: "What the last upload did"
        body: Txt { width: parent ? parent.width : 300; wrapMode: Text.WrapAnywhere; color: Theme.dim; font.family: "Consolas"; font.pixelSize: Theme.fs(12); text: gifModel.logText === "" ? "Nothing yet." : gifModel.logText } }
}
