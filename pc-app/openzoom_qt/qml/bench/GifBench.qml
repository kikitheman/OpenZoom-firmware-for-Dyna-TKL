import QtQuick
import QtQuick.Dialogs
import QtQuick.Window

// Your own picture on the keyboard's screen.
Pad {
    id: p
    small: true
    need: "gif"
    property real frame: 0
    property real part: -1
    property string said: ""
    property bool ok: true
    // it plays only while it can be seen
    readonly property bool shown: visible && Window.visibility !== Window.Hidden && Window.visibility !== Window.Minimized
    Timer { interval: gifModel.delayAt(Math.floor(p.frame)); repeat: true; running: gifModel.frameCount > 1 && p.shown; onTriggered: p.frame = (p.frame + 1) % gifModel.frameCount }
    Connections { target: gifModel
        function onProgressChanged(f) { p.part = f }
        function onFinished(ok, text) { p.part = -1; p.ok = ok; p.said = text }
        function onLoadedChanged() { p.frame = 0; p.said = "" } }
    FileDialog { id: dlg; nameFilters: ["Images (*.gif *.png *.jpg *.jpeg *.bmp *.webp)"]; onAccepted: gifModel.load(selectedFile.toString()) }

    aside: Component { Item { id: as
        Rectangle { id: scr; width: Math.min(parent.width, (Ui.besideH - (Ui.glass ? 60 : 44)) * 320 / 172 + 16); height: Math.round((width - 16) * 172 / 320) + 16; radius: 12; color: "#08090a"; border.width: drop.containsDrag ? 2 : 1; border.color: drop.containsDrag ? Ui.accent : Ui.light ? "#8f9696" : "#000000"
            Image { x: 8; y: 8; width: parent.width - 16; height: parent.height - 16; cache: false; smooth: true; visible: gifModel.loaded; source: gifModel.loaded ? "image://gifframe/" + Math.floor(p.frame) + "?" + gifModel.fileName + gifModel.frameCount : "" }
            Column { visible: !gifModel.loaded; anchors.centerIn: parent; spacing: 4
                Tx { anchors.horizontalCenter: parent.horizontalCenter; text: drop.containsDrag ? "Let go to use it" : "Drop a picture here"; color: "#eceeed" }
                Tx { anchors.horizontalCenter: parent.horizontalCenter; text: "GIF, PNG, JPG, BMP or WebP"; color: "#a5adaf"; font.pixelSize: Ui.small } }
            DropArea { id: drop; objectName: "dropPicture"; anchors.fill: parent; onDropped: (d) => { if (d.hasUrls && d.urls.length > 0) gifModel.load(d.urls[0].toString()) } } }
        Row { y: scr.height + 10; spacing: 10
            Btn { objectName: "chooseFile"; kind: gifModel.loaded ? "" : "main"; text: gifModel.loaded ? "Another..." : "Choose a file..."; onClicked: dlg.open() }
            Send { objectName: "upload"; visible: gifModel.loaded; text: gifModel.busy ? "Sending" : "Send to the keyboard"; busy: gifModel.busy; part: gifModel.busy ? Math.max(0, p.part) : -1; enabled: gifModel.busy || reach.why.gif === ""; onClicked: if (!gifModel.busy) { p.said = ""; p.part = 0; gifModel.upload() } }
            Btn { visible: gifModel.busy; text: "Cancel"; onClicked: gifModel.cancel() } } } }

    Two { a: Group { title: gifModel.loaded ? gifModel.fileName : "Your own picture"; note: gifModel.loaded ? gifModel.info : "It becomes a page of its own on the screen."
            Notice { visible: p.said !== ""; icon_: p.ok ? "check" : "warn"; c: p.ok ? Ui.good : Ui.bad; text: p.said }
            Line { text: "Fit to the screen"; Drop { width: 200; label: "Fit to the screen"; model: gifModel.modes; current: gifModel.mode; onPicked: (v) => { gifModel.mode = v; current = v } } }
            Line { text: "Compression"; Drop { width: 200; label: "Compression"; model: gifModel.compressions; current: gifModel.compression; onPicked: (v) => { gifModel.compression = v; current = v } } } }
        b: [Group { title: "Speed"; note: "Only for the original screen firmware. " + gifModel.speedText
                LineSlide { rule: true; text: "Speed"; from: 1; to: gifModel.speedLevels; value: gifModel.speed; onMoved: (v) => gifModel.speed = v }
                Opt { from: "app"; kind: "spin"; key: "default_gif_speed"; text: "Speed to start with"; sub: "0: the one used last"; low: 0; high: gifModel.speedLevels } },
            Btn { kind: "text"; text: "What the last sending did"; icon2: "right"; onClicked: nav.go("logs") }] }
}
