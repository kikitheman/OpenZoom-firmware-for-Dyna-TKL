import QtQuick

Column { id: p
    spacing: 14
    property var sel: []
    property int rev: 0
    property real val: 255
    property real hue: 0
    property real sat: 255
    property var keysList: { p.rev; return kbd.perkeyKeys() }
    property var drag: null      // {x0, y0, x1, y1, moved, add} in board pixels while the mouse is down
    Connections { target: kbd; function onPerkeyChanged() { p.rev++ } }
    property var ugList: { p.rev; return kbd.perkeyUnderglow() }
    // coordinates are those of the whole drawing area ("zone"): the keys, the underglow chips and the margins around them
    function hit(x0, y0, x1, y1) {
        var a = Math.min(x0, x1), b = Math.max(x0, x1), c = Math.min(y0, y1), d = Math.max(y0, y1), out = []
        var o = board.mapToItem(zone, 0, 0), u = board.u
        for (var i = 0; i < keysList.length; i++) {
            var k = keysList[i]
            if (o.x + k.x * u <= b && o.x + (k.x + k.w) * u - 3 >= a && o.y + k.y * u <= d && o.y + (k.y + k.h) * u - 3 >= c) out = out.concat(k.leds)
        }
        for (var j = 0; j < ugRep.count; j++) {
            var it = ugRep.itemAt(j)
            if (!it) continue
            var q = it.mapToItem(zone, 0, 0)
            if (q.x <= b && q.x + it.width >= a && q.y <= d && q.y + it.height >= c) out.push(ugList[j].led)
        }
        return out
    }
    function finishDrag(x, y) {
        if (!drag) return
        var d = drag; drag = null
        var h = d.moved ? hit(d.x0, d.y0, x, y) : hit(x, y, x, y)
        if (d.moved) { var a = d.add ? sel.slice() : []; for (var i = 0; i < h.length; i++) if (a.indexOf(h[i]) < 0) a.push(h[i]); sel = a }
        else if (d.add && h.length) toggle(h, true)
        else sel = h
    }
    function applyHex(t) {
        var m = /^#?([0-9a-fA-F]{6})$/.exec(String(t).trim())
        if (!m || !sel.length) return false
        var v = parseInt(m[1], 16)
        kbd.perkeyAssign(sel, (v >> 16) & 255, (v >> 8) & 255, v & 255)
        return true
    }
    function toggle(leds, add) {
        var a = add ? sel.slice() : []
        for (var i = 0; i < leds.length; i++) { var k = a.indexOf(leds[i]); if (k >= 0 && add) a.splice(k, 1); else if (k < 0) a.push(leds[i]) }
        sel = a
    }
    function paint() { if (sel.length) kbd.perkeyAssignHsv(sel, hue, sat, val) }
    Card { width: parent.width; padding: 0
        Item { id: zone; width: parent.width; height: colA.height + 32
          Column { id: colA; x: 16; y: 16; spacing: 10; width: parent.width - 32
            Text { text: "Per Key RGB"; color: Theme.fg; font.pixelSize: Theme.fs(17); font.bold: true }
            Text { width: parent.width; wrapMode: Text.WordWrap; color: Theme.dim; font.pixelSize: Theme.fs(12)
                text: "Click a key or drag a box over several (Shift or Ctrl adds to the selection), then pick a colour: it is written to the keyboard at once. The keyboard must run the per-key effect (button below) and the brightness on the Effects page still scales everything. Needs the per-key firmware build." }
            Text { color: kbd.perkeyAvailable ? Theme.dim : Theme.bad; font.pixelSize: Theme.fs(13); text: kbd.perkeyText; width: parent.width; wrapMode: Text.WordWrap }
            Item { id: board; objectName: "boardItem"; width: Math.min(parent.width, 860); height: width * (kbd.layoutSize[1] + 2.3) / kbd.layoutSize[0]
                readonly property real u: width / kbd.layoutSize[0]
                Repeater { model: p.keysList
                    Rectangle { x: modelData.x * board.u; y: modelData.y * board.u; width: modelData.w * board.u - 3; height: modelData.h * board.u - 3; radius: 6
                        color: modelData.colour; border.width: p.sel.indexOf(modelData.leds[0]) >= 0 ? 3 : 1; border.color: p.sel.indexOf(modelData.leds[0]) >= 0 ? Theme.fg : Theme.border
                        Text { anchors.centerIn: parent; text: modelData.label; font.pixelSize: Math.max(8, Math.min(11, board.u * 0.38))
                            color: (Qt.color(modelData.colour).r * 0.3 + Qt.color(modelData.colour).g * 0.6 + Qt.color(modelData.colour).b * 0.1) > 0.55 ? "#101418" : "#f4f6f8" }
                    } }
                // underglow: the three front LEDs sit under the left, down and right arrow keys, the five corner LEDs at the bottom left
                // (from the case edge to the inside), as in the classic app
                readonly property var arrowX: {
                    var a = []
                    for (var i = 0; i < p.keysList.length; i++) { var k = p.keysList[i]; if (k.leds.length && [89, 90, 91].indexOf(k.leds[0]) >= 0) a.push((k.x + k.w / 2) * u) }
                    a.sort(function (m, n) { return m - n }); return a }
                readonly property real ugR: u * 0.32
                readonly property real ugY: (kbd.layoutSize[1] + 0.75) * u
                Repeater { id: ugRep; model: p.ugList
                    Rectangle { readonly property int idx: parseInt(modelData.label.substring(1)) - 1
                        readonly property bool front: modelData.label.charAt(0) === "F"
                        x: (front ? (idx < board.arrowX.length ? board.arrowX[idx] : (kbd.layoutSize[0] - 3 + idx) * board.u) : (0.4 + idx) * board.u) - board.ugR
                        y: board.ugY - board.ugR; width: board.ugR * 2; height: board.ugR * 2; radius: board.ugR
                        color: modelData.colour; border.width: p.sel.indexOf(modelData.led) >= 0 ? 3 : 1; border.color: p.sel.indexOf(modelData.led) >= 0 ? Theme.fg : Theme.border
                        Text { anchors.centerIn: parent; text: modelData.label; font.pixelSize: Math.max(8, Math.min(11, board.u * 0.3))
                            color: (Qt.color(modelData.colour).r * 0.3 + Qt.color(modelData.colour).g * 0.6 + Qt.color(modelData.colour).b * 0.1) > 0.55 ? "#101418" : "#f4f6f8" } } }
                Text { visible: board.arrowX.length > 0; x: board.arrowX.length ? (board.arrowX[0] + board.arrowX[board.arrowX.length - 1]) / 2 - width / 2 : 0
                    y: board.ugY + board.ugR + 4; text: "front LEDs"; color: Theme.dim; font.pixelSize: Theme.fs(11) }
                Rectangle { id: cornerLine; x: (0.4 - 0.32) * board.u; y: board.ugY + board.ugR + 10; width: 4.64 * board.u - 6; height: 2; color: Theme.dim }
                Text { x: cornerLine.x + cornerLine.width - 6; y: cornerLine.y - 8; text: "\u25B8"; color: Theme.dim; font.pixelSize: Theme.fs(14) }
                Text { x: cornerLine.x; y: cornerLine.y + 6; text: "corner LEDs: case edge  \u2192  inside"; color: Theme.dim; font.pixelSize: Theme.fs(11) }
            }
            Text { color: Theme.fg; font.pixelSize: Theme.fs(14); font.bold: true; text: p.sel.length ? p.sel.length + " LED" + (p.sel.length === 1 ? "" : "s") + " selected" : "No key selected" }
          }
          Rectangle { visible: p.drag !== null && p.drag.moved; z: 5; color: Qt.rgba(1, 1, 1, 0.12); border.color: Theme.accent; border.width: 1
              x: p.drag ? Math.min(p.drag.x0, p.drag.x1) : 0; y: p.drag ? Math.min(p.drag.y0, p.drag.y1) : 0
              width: p.drag ? Math.abs(p.drag.x1 - p.drag.x0) : 0; height: p.drag ? Math.abs(p.drag.y1 - p.drag.y0) : 0 }
          MouseArea { id: bma; objectName: "boardMouse"; anchors.fill: parent; z: 4        // the whole card: a drag from anywhere draws the selection box
              onPressed: (m) => { p.drag = { x0: m.x, y0: m.y, x1: m.x, y1: m.y, moved: false, add: (m.modifiers & (Qt.ShiftModifier | Qt.ControlModifier)) !== 0 } }
              onPositionChanged: (m) => { if (p.drag) { var d = p.drag; d.x1 = m.x; d.y1 = m.y; if (Math.abs(m.x - d.x0) > 4 || Math.abs(m.y - d.y0) > 4) d.moved = true; p.drag = null; p.drag = d } }
              onReleased: (m) => p.finishDrag(m.x, m.y)
              onCanceled: p.drag = null
              onPressedChanged: if (!pressed && p.drag) p.finishDrag(p.drag.x1, p.drag.y1) }
        } }
    Card { width: parent.width
        Column { spacing: 8; width: parent.width
            Row { spacing: 28; width: parent.width
                Column { id: leftCol; spacing: 8; width: 500
            Text { text: "Colour"; color: Theme.fg; font.pixelSize: Theme.fs(17); font.bold: true }
            Row { spacing: 12; height: 36
                Text { anchors.verticalCenter: parent.verticalCenter; width: 90; text: "Hue"; color: Theme.fg; font.pixelSize: Theme.fs(14) }
                Rectangle { anchors.verticalCenter: parent.verticalCenter; width: 300; height: 16; radius: 8
                    gradient: Gradient { orientation: Gradient.Horizontal
                        GradientStop { position: 0.00; color: "#ff0000" } GradientStop { position: 0.17; color: "#ffff00" } GradientStop { position: 0.33; color: "#00ff00" }
                        GradientStop { position: 0.50; color: "#00ffff" } GradientStop { position: 0.67; color: "#0000ff" } GradientStop { position: 0.83; color: "#ff00ff" } GradientStop { position: 1.00; color: "#ff0000" } }
                    Rectangle { x: (parent.width - 8) * p.hue / 255; y: -3; width: 8; height: 22; radius: 4; color: Theme.fg; border.color: Theme.bg }
                    MouseArea { anchors.fill: parent; enabled: kbd.perkeyAvailable
                        onPressed: (m) => { p.hue = 255 * Math.max(0, Math.min(1, m.x / width)); p.paint() }
                        onPositionChanged: (m) => { if (pressed) { p.hue = 255 * Math.max(0, Math.min(1, m.x / width)); p.paint() } } } } }
            LabeledSlider { label: "Saturation"; labelWidth: 90; value: p.sat; onMoved: (v) => { p.sat = v; p.paint() } }
            LabeledSlider { label: "Value"; labelWidth: 90; value: p.val; onMoved: (v) => { p.val = v; p.paint() } }
            Row { spacing: 10; height: 36
                Text { anchors.verticalCenter: parent.verticalCenter; width: 90; text: "Exact colour"; color: Theme.fg; font.pixelSize: Theme.fs(14) }
                Field { id: hexf; objectName: "hexField"; anchors.verticalCenter: parent.verticalCenter; width: 130; placeholder: "#rrggbb"; onAccepted: hexApply.clicked() }
                MorphButton { id: hexApply; objectName: "hexApply"; anchors.verticalCenter: parent.verticalCenter; text: "Apply"; width: 100
                    enabled: kbd.perkeyAvailable && p.sel.length > 0
                    onClicked: { if (!p.applyHex(hexf.text)) note.show("Enter a colour like #ff8800 and select at least one key.", false) } } }
            Row { spacing: 10; height: 36
                Toggle { anchors.verticalCenter: parent.verticalCenter; checked: kbd.perkeyAutosave; onToggled: (v) => kbd.perkeySetAutosave(v) }
                Text { anchors.verticalCenter: parent.verticalCenter; text: "Save automatically"; color: Theme.fg; font.pixelSize: Theme.fs(14) } }
                }
                Column { spacing: 8; width: Math.max(260, parent.width - 528)
                    Text { text: "Actions"; color: Theme.fg; font.pixelSize: Theme.fs(17); font.bold: true }
            Flow { width: parent.width; spacing: 10
                MorphButton { text: "Selected keys off"; width: 190; enabled: kbd.perkeyAvailable && p.sel.length > 0; onClicked: kbd.perkeyAssign(p.sel, 0, 0, 0) }
                MorphButton { text: "Select all"; width: 150; onClicked: { var a = []; for (var i = 0; i < kbd.ledCount; i++) a.push(i); p.sel = a } }
                MorphButton { text: "Apply colour to all"; width: 200; enabled: kbd.perkeyAvailable
                    onClicked: { var a = []; for (var i = 0; i < kbd.ledCount; i++) a.push(i); kbd.perkeyAssignHsv(a, p.hue, p.sat, p.val) } }
                MorphButton { text: "Clear all (off)"; width: 170; enabled: kbd.perkeyAvailable
                    onClicked: { var a = []; for (var i = 0; i < kbd.ledCount; i++) a.push(i); kbd.perkeyAssign(a, 0, 0, 0) } }
                MorphButton { text: "Read from keyboard"; width: 210; enabled: kbd.perkeyAvailable; onClicked: kbd.perkeyRead() }
                MorphButton { text: "Use per-key effect on keyboard"; width: 300; enabled: kbd.perkeyAvailable; onClicked: kbd.perkeyUseEffect() }
                MorphButton { text: "Save to keyboard"; width: 200; enabled: kbd.perkeyAvailable; onClicked: kbd.perkeySave() } }
            Notice { id: note; width: parent.width }
            Connections { target: kbd; function onMessage(t, ok) { note.show(t, ok) } }
                }
            }
        } }
}
