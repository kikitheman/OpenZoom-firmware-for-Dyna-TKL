import QtQuick

Column { id: p
    spacing: 14
    property var sel: []
    property int rev: 0
    property real val: 255
    property real hue: 0
    property real sat: 255
    Connections { target: kbd; function onPerkeyChanged() { p.rev++ } }
    function toggle(leds, add) {
        var a = add ? sel.slice() : []
        for (var i = 0; i < leds.length; i++) { var k = a.indexOf(leds[i]); if (k >= 0 && add) a.splice(k, 1); else if (k < 0) a.push(leds[i]) }
        sel = a
    }
    function paint() { if (sel.length) kbd.perkeyAssignHsv(sel, hue, sat, val) }
    Card { width: parent.width
        Column { spacing: 10; width: parent.width
            Text { text: "Per-key colours"; color: Theme.fg; font.pixelSize: 17; font.bold: true }
            Text { width: parent.width; wrapMode: Text.WordWrap; color: Theme.dim; font.pixelSize: 12
                text: "Click a key (Ctrl-click adds), then pick a colour: it is written to the keyboard at once. The keyboard must run the per-key effect (button below) and the brightness on the Effects page still scales everything. Needs the per-key firmware build." }
            Text { color: kbd.perkeyAvailable ? Theme.dim : Theme.bad; font.pixelSize: 13; text: kbd.perkeyText; width: parent.width; wrapMode: Text.WordWrap }
            Item { id: board; width: parent.width; height: width * kbd.layoutSize[1] / kbd.layoutSize[0]
                readonly property real u: width / kbd.layoutSize[0]
                Repeater { model: { p.rev; return kbd.perkeyKeys() }
                    Rectangle { x: modelData.x * board.u; y: modelData.y * board.u; width: modelData.w * board.u - 3; height: modelData.h * board.u - 3; radius: 6
                        color: modelData.colour; border.width: p.sel.indexOf(modelData.leds[0]) >= 0 ? 3 : 1; border.color: p.sel.indexOf(modelData.leds[0]) >= 0 ? Theme.fg : Theme.border
                        Text { anchors.centerIn: parent; text: modelData.label; font.pixelSize: Math.max(8, Math.min(11, board.u * 0.38))
                            color: (Qt.color(modelData.colour).r * 0.3 + Qt.color(modelData.colour).g * 0.6 + Qt.color(modelData.colour).b * 0.1) > 0.55 ? "#101418" : "#f4f6f8" }
                        MouseArea { anchors.fill: parent; onClicked: (m) => p.toggle(modelData.leds, m.modifiers & Qt.ControlModifier) } } } }
            Row { spacing: 8
                Text { anchors.verticalCenter: parent.verticalCenter; text: "Underglow"; color: Theme.fg; font.pixelSize: 13 }
                Repeater { model: { p.rev; return kbd.perkeyUnderglow() }
                    Rectangle { width: 40; height: 30; radius: 7; color: modelData.colour; border.width: p.sel.indexOf(modelData.led) >= 0 ? 3 : 1; border.color: p.sel.indexOf(modelData.led) >= 0 ? Theme.fg : Theme.border
                        Text { anchors.centerIn: parent; text: modelData.label; font.pixelSize: 10; color: "#101418" }
                        MouseArea { anchors.fill: parent; onClicked: (m) => p.toggle([modelData.led], m.modifiers & Qt.ControlModifier) } } } }
            Text { color: Theme.fg; font.pixelSize: 14; font.bold: true; text: p.sel.length ? p.sel.length + " LED" + (p.sel.length === 1 ? "" : "s") + " selected" : "No key selected" }
        } }
    Card { width: parent.width
        Column { spacing: 8; width: parent.width
            Text { text: "Colour"; color: Theme.fg; font.pixelSize: 17; font.bold: true }
            Row { spacing: 12; height: 36
                Text { anchors.verticalCenter: parent.verticalCenter; width: 90; text: "Hue"; color: Theme.fg; font.pixelSize: 14 }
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
        } }
}
