import QtQuick

Column {
    id: p
    spacing: 14
    property int lyr: 0
    property int sel: -1
    property int rev: 0
    property string cat: "Basic"
    property int flashIdx: -1
    Connections { target: kbd; function onDataChanged() { p.rev++; if (p.lyr >= Math.max(1, kbd.layerCount)) { p.lyr = 0; p.sel = -1 } }   // a keyboard with fewer layers
        function onKeyWritten(i) { p.flashIdx = i; flashTimer.restart() } }
    Timer { id: flashTimer; interval: 600; onTriggered: p.flashIdx = -1 }
    Card { width: parent.width
        Column { spacing: 10; width: parent.width
            Row { spacing: 10
                Text { anchors.verticalCenter: parent.verticalCenter; text: "Layer"; color: Theme.fg; font.pixelSize: Theme.fs(14) }
                Segmented { anchors.verticalCenter: parent.verticalCenter; model: { var a = []; for (var i = 0; i < Math.max(1, kbd.layerCount); i++) a.push(String(i)); return a }
                    current: p.lyr; onPicked: (i) => { p.lyr = i } } }
            Flow { width: parent.width; spacing: 16
                Repeater { model: kbd.optionNames
                    Row { spacing: 8; height: 30
                        Toggle { scale: 0.8; anchors.verticalCenter: parent.verticalCenter; checked: { p.rev; return kbd.option(modelData[0]) } onToggled: (v) => kbd.setOption(modelData[0], v) }
                        Text { anchors.verticalCenter: parent.verticalCenter; text: modelData[1]; color: Theme.fg; font.pixelSize: Theme.fs(13) } } } }
            Item { id: board; width: parent.width; height: width * kbd.layoutSize[1] / kbd.layoutSize[0]
                readonly property real u: width / kbd.layoutSize[0]
                Repeater { id: rep; model: { p.rev; p.lyr; return kbd.keys(p.lyr) }
                    Rectangle { x: modelData.x * board.u; y: modelData.y * board.u; width: modelData.w * board.u - 3; height: modelData.h * board.u - 3
                        radius: modelData.kind === "knob" ? width / 2 : 6
                        color: p.flashIdx === modelData.i ? Theme.good : p.sel === modelData.i ? Theme.accent : (kma.containsMouse ? Theme.btnHi : Theme.soft)
                        border.color: Theme.border
                        Behavior on color { ColorAnimation { duration: Theme.d(100) } }
                        Text { anchors.fill: parent; anchors.margins: 2; horizontalAlignment: Text.AlignHCenter; verticalAlignment: Text.AlignVCenter
                            text: modelData.label; elide: Text.ElideRight; wrapMode: Text.WrapAnywhere; maximumLineCount: 2; font.pixelSize: Math.max(8, Math.min(12, board.u * 0.4))
                            color: p.sel === modelData.i ? Theme.bg : Theme.fg }
                        Text { visible: modelData.kind === "knob" || modelData.kind === "enc"; anchors.horizontalCenter: parent.horizontalCenter; y: parent.height + 1
                            text: modelData.kind === "knob" ? "knob press" : (modelData.caption || "knob"); color: Theme.dim; font.pixelSize: Math.max(7, board.u * 0.24) }
                        MouseArea { id: kma; anchors.fill: parent; hoverEnabled: true; onClicked: p.sel = modelData.i } } } }
            Row { spacing: 12
                Text { anchors.verticalCenter: parent.verticalCenter; color: Theme.fg; font.pixelSize: Theme.fs(14); font.bold: true
                    text: p.sel < 0 ? "Click a key, then a code in the list." : (p.rev, kbd.describe(p.lyr, p.sel, 0)) }
            }
            Notice { id: note; width: parent.width }
            Connections { target: kbd; function onMessage(t, ok) { note.show(t, ok) } }
            HoldButton { text: "Reset keymap to firmware defaults"; enabled: kbd.connected; onConfirmed: kbd.resetKeymap() }
        } }
    Card { width: parent.width
        Column { spacing: 8; width: parent.width
            Text { text: "Key codes"; color: Theme.fg; font.pixelSize: Theme.fs(17); font.bold: true }
            Row { spacing: 12
                Dropdown { id: cd; width: 220; model: kbd.categoryNames; current: p.cat; popupHeight: 340; onPicked: (v) => p.cat = v }
                Field { id: q; width: 220; placeholder: "Search" } }
            Flow { width: parent.width; spacing: 6
                Repeater { model: kbd.codes(p.cat, q.text)
                    Rectangle { width: Math.max(44, t.implicitWidth + 18); height: 30; radius: 7; color: ca.containsMouse ? Theme.btnHi : Theme.soft
                        opacity: p.sel >= 0 && kbd.connected ? 1 : 0.5
                        Text { id: t; anchors.centerIn: parent; text: modelData.label; color: Theme.fg; font.pixelSize: Theme.fs(12) }
                        MouseArea { id: ca; anchors.fill: parent; hoverEnabled: true; enabled: p.sel >= 0 && kbd.connected; onClicked: kbd.assign(p.lyr, p.sel, modelData.code) } } } }
            Row { spacing: 8; height: 38
                Text { anchors.verticalCenter: parent.verticalCenter; text: "Custom code (hex)"; color: Theme.fg; font.pixelSize: Theme.fs(14) }
                Field { id: hx; anchors.verticalCenter: parent.verticalCenter; width: 120; placeholder: "0x0004"; onAccepted: ap.clicked() }
                MorphButton { id: ap; anchors.verticalCenter: parent.verticalCenter; text: "Apply"; width: 100; enabled: p.sel >= 0 && kbd.connected
                    onClicked: {
                        var c = kbd.parseCode(hx.text)
                        if (c < 0) { note.show("Enter a hexadecimal code between 0000 and FFFF, for example 0x0004 or 04.", false); return }
                        if (kbd.isRisky(c) && !risky.confirmed) { risky.code = c; risky.visible = true; return }
                        kbd.assign(p.lyr, p.sel, c)
                    } } }
            Row { id: risky; visible: false; spacing: 12; property int code: 0; property bool confirmed: false
                Text { anchors.verticalCenter: parent.verticalCenter; color: Theme.bad; font.pixelSize: Theme.fs(13); text: "That is a QMK system code: it can restart the keyboard or erase its settings when pressed." }
                HoldButton { text: "Write it anyway"; onConfirmed: { risky.visible = false; kbd.assign(p.lyr, p.sel, risky.code) } }
            }
        } }
}
