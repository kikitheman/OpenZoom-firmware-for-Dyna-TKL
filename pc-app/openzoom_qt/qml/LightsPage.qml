import QtQuick

Page {
    id: p
    objectName: "lightsPage"
    title: "Key lights"
    lead: "Effects and colours. You see them on the keyboard at once."
    need: "lights"
    property int scope: 0                        // whole keyboard, single keys, per layer
    property int lyr: 1
    property int rev: 0
    property int pkRev: 0
    property var sel: []
    property real val: 255
    property real hue: 0
    property real sat: 255
    property string note: ""
    property var drag: null                      // {x0, y0, x1, y1, moved, add} in pixels of the drawing while the mouse is down
    property var keysList: { rev; pkRev; return kbd.perkeyKeys() }
    property var ugList: { pkRev; return kbd.perkeyUnderglow() }
    readonly property var ld: { rev; return kbd.layerLight(lyr) }
    readonly property int effect: { rev; return kbd.rgbValue("effect") }
    readonly property bool pkOn: effect === 8
    function where() { var i = ["all", "keys", "layers"].indexOf(nav.part); if (nav.page === "lights" && i >= 0) scope = i }
    Component.onCompleted: where()
    Connections { target: nav; function onChanged() { p.where() } }
    Connections { target: kbd; function onDataChanged() { p.rev++ } function onPerkeyChanged() { p.pkRev++ } }
    function effectName(id) { var e = kbd.effects.filter(function (x) { return x[0] === id }); return e.length ? e[0][1] : id === 8 ? "Colours of single keys" : "Effect " + id }
    function effectId(name) { return kbd.effects.filter(function (x) { return x[1] === name })[0][0] }
    function ink(c) { return c.r * 0.3 + c.g * 0.6 + c.b * 0.1 > 0.5 ? "#101418" : "#f4f6f8" }
    function plain(e, h, s, b) { return [1, 2, 7].indexOf(e) >= 0 ? Qt.hsva(h / 255 * 0.999, s / 255, 0.25 + 0.75 * b / 255, 1) : undefined }          // the effects with one colour
    readonly property var one: scope === 2 ? (ld.on ? plain(ld.effect, ld.hue, ld.sat, ld.brightness) : undefined) : (rev, plain(effect, kbd.rgbValue("hue"), kbd.rgbValue("sat"), kbd.rgbValue("brightness")))
    function look(k) {
        if (scope !== 1) return one === undefined ? {} : {fill: one, ink: ink(one)}
        var c = Qt.color(k.colour), on = sel.indexOf(k.leds ? k.leds[0] : k.led) >= 0
        return {fill: c, ink: ink(c), thick: on, line: on ? Theme.fg : Theme.border}
    }
    readonly property var caseLights: {          // the three front lights sit under the left, down and right arrow keys, the five corner ones at the bottom left
        var a = []
        for (var i = 0; i < keysList.length; i++) { var k = keysList[i]; if ([89, 90, 91].indexOf(k.leds[0]) >= 0) a.push(k.x + k.w / 2 - 0.46) }
        a.sort(function (m, n) { return m - n })
        return ugList.map(function (g) { var n = parseInt(g.label.substring(1)) - 1; return {led: g.led, label: g.label, colour: g.colour, x: g.label.charAt(0) === "F" ? (n < a.length ? a[n] : 15.6 + n) : 0.1 + n} })
    }
    function hit(x0, y0, x1, y1) {
        var u = view.u, ox = view.area.x, oy = view.area.y, a = (Math.min(x0, x1) - ox) / u, b = (Math.max(x0, x1) - ox) / u, c = (Math.min(y0, y1) - oy) / u, d = (Math.max(y0, y1) - oy) / u, out = []
        for (var i = 0; i < keysList.length; i++) { var k = keysList[i]; if (k.x <= b && k.x + k.w - 0.08 >= a && k.y <= d && k.y + k.h - 0.08 >= c) out = out.concat(k.leds) }
        for (var j = 0; j < caseLights.length; j++) { var g = caseLights[j]; if (g.x <= b && g.x + 0.92 >= a && 6.65 <= d && 7.37 >= c) out.push(g.led) }
        return out
    }
    function finishDrag(x, y) {
        if (!drag) return
        var d = drag; drag = null
        var h = d.moved ? hit(d.x0, d.y0, x, y) : hit(x, y, x, y)
        if (d.moved) { var a = d.add ? sel.slice() : []; for (var i = 0; i < h.length; i++) if (a.indexOf(h[i]) < 0) a.push(h[i]); sel = a }
        else if (d.add && h.length) toggle(h)
        else sel = h
    }
    function toggle(leds) {
        var a = sel.slice()
        for (var i = 0; i < leds.length; i++) { var k = a.indexOf(leds[i]); if (k >= 0) a.splice(k, 1); else a.push(leds[i]) }
        sel = a
    }
    function everything() { var a = []; for (var i = 0; i < kbd.ledCount; i++) a.push(i); return a }
    function paint() { if (sel.length) kbd.perkeyAssignHsv(sel, hue, sat, val) }
    function applyHex(t) {
        var m = /^#?([0-9a-fA-F]{6})$/.exec(String(t).trim())
        if (!m || !sel.length) return false
        var v = parseInt(m[1], 16)
        kbd.perkeyAssign(sel, (v >> 16) & 255, (v >> 8) & 255, v & 255)
        return true
    }

    Segmented { objectName: "scope"; model: ["Whole keyboard", "Single keys", "Per layer"]; current: p.scope; onPicked: (i) => p.scope = i }
    Item { width: 1; height: 12 }
    KeyboardView { id: view; objectName: "lightsView"; width: Math.min(parent.width, 980); height: implicitHeight; keys: p.keysList; lights: p.caseLights; look: p.look; mouse: false; live: kbd.connected
        Rectangle { visible: p.drag !== null && p.drag.moved; z: 5; color: Theme.accent; opacity: 0.25
            x: p.drag ? Math.min(p.drag.x0, p.drag.x1) : 0; y: p.drag ? Math.min(p.drag.y0, p.drag.y1) : 0
            width: p.drag ? Math.abs(p.drag.x1 - p.drag.x0) : 0; height: p.drag ? Math.abs(p.drag.y1 - p.drag.y0) : 0 }
        MouseArea { objectName: "boardMouse"; anchors.fill: parent; z: 4; visible: p.scope === 1        // a drag from anywhere draws the selection box
            onPressed: (m) => { p.drag = { x0: m.x, y0: m.y, x1: m.x, y1: m.y, moved: false, add: (m.modifiers & (Qt.ShiftModifier | Qt.ControlModifier)) !== 0 } }
            onPositionChanged: (m) => { if (p.drag) { var d = p.drag; d.x1 = m.x; d.y1 = m.y; if (Math.abs(m.x - d.x0) > 4 || Math.abs(m.y - d.y0) > 4) d.moved = true; p.drag = null; p.drag = d } }
            onReleased: (m) => p.finishDrag(m.x, m.y)
            onCanceled: p.drag = null
            onPressedChanged: if (!pressed && p.drag) p.finishDrag(p.drag.x1, p.drag.y1) } }
    Item { width: 1; height: 16 }

    // ---- the whole keyboard
    Section { visible: p.scope === 0; title: "Effect"
        SetRow { text: "Effect"; Dropdown { objectName: "effect"; width: 220; popupHeight: 340; enabled: kbd.connected; model: kbd.effects.map(function (e) { return e[1] }); current: p.effectName(p.effect); onPicked: (v) => kbd.setRgb("effect", p.effectId(v)) } }
        LabeledSlider { label: "Brightness"; percent: true; enabled: kbd.connected; value: { p.rev; return kbd.rgbValue("brightness") } onMoved: (v) => kbd.setRgb("brightness", v) }
        LabeledSlider { label: "Speed"; percent: true; enabled: kbd.connected && p.effect !== 12; value: { p.rev; return kbd.rgbValue("speed") } onMoved: (v) => kbd.setRgb("speed", v) }
        SetRow { text: "Hue"; enabled: kbd.connected && p.effect !== 12
            HueBar { anchors.verticalCenter: parent.verticalCenter; value: { p.rev; return kbd.rgbValue("hue") } onMoved: (v) => kbd.setRgb("hue", v) }
            Rectangle { anchors.verticalCenter: parent.verticalCenter; width: 34; height: 26; radius: Theme.r; border.color: Theme.border; color: { p.rev; return kbd.hexColour(kbd.rgbValue("hue")) } } }
        LabeledSlider { label: "Saturation"; percent: true; enabled: kbd.connected && p.effect !== 12; value: { p.rev; return kbd.rgbValue("sat") } onMoved: (v) => kbd.setRgb("sat", v) }
        Say { visible: p.effect === 12; topPadding: 6; text: "Shows the picture of the screen's theme, with every key as one pixel, and changes by itself when you send another theme. Speed, hue and saturation are not used." } }
    Section { visible: p.scope === 0; title: "Follow"; note: "Lights that take their colour or rhythm from somewhere else."
        SetRow { text: "The theme's accent colour"; sub: "Sets hue and saturation once"; MorphButton { text: "Use it"; enabled: kbd.connected; onClicked: themeModel.syncLighting() } }
        SettingToggle { text: "The sound of this PC"; sub: kbd.audioMissing !== "" ? "Off: " + kbd.audioMissing : kbd.audioNote !== "" ? kbd.audioNote : "For the effects Audio pulse and Audio bars"; enabled: kbd.connected && kbd.audioMissing === ""; checked: kbd.audioOn; onToggled: (v) => kbd.setAudio(v) } }

    // ---- single keys
    Section { visible: p.scope === 1; title: p.sel.length ? p.sel.length + (p.sel.length === 1 ? " light chosen" : " lights chosen") : "No key chosen"; note: "Click a key or drag a box. Shift or Ctrl adds to the choice."
        SetRow { visible: !p.pkOn; text: "The keyboard shows another effect now"; sub: kbd.perkeyAvailable ? "Switch to the colours of single keys to see them." : kbd.perkeyText; MorphButton { objectName: "usePerkey"; text: "Show these colours"; enabled: kbd.perkeyAvailable; onClicked: kbd.perkeyUseEffect() } }
        SetRow { text: "Hue"; enabled: kbd.perkeyAvailable; HueBar { anchors.verticalCenter: parent.verticalCenter; value: p.hue; onMoved: (v) => { p.hue = v; p.paint() } }
            Rectangle { anchors.verticalCenter: parent.verticalCenter; width: 34; height: 26; radius: Theme.r; border.color: Theme.border; color: Qt.hsva(p.hue / 255 * 0.999, p.sat / 255, p.val / 255, 1) } }
        LabeledSlider { label: "Saturation"; percent: true; enabled: kbd.perkeyAvailable; value: p.sat; onMoved: (v) => { p.sat = v; p.paint() } }
        LabeledSlider { label: "Brightness of the colour"; percent: true; enabled: kbd.perkeyAvailable; value: p.val; onMoved: (v) => { p.val = v; p.paint() } }
        SetRow { text: "Exact colour"; sub: p.note
            Field { id: hexf; objectName: "hexField"; width: 110; placeholder: "#rrggbb"; onAccepted: hexApply.clicked() }
            MorphButton { id: hexApply; objectName: "hexApply"; text: "Apply"; enabled: kbd.perkeyAvailable && p.sel.length > 0; onClicked: p.note = p.applyHex(hexf.text) ? "" : "Enter a colour like #ff8800." } }
        SetRow { text: "Choose"; MorphButton { text: "All"; onClicked: p.sel = p.everything() } MorphButton { text: "None"; enabled: p.sel.length > 0; onClicked: p.sel = [] } }
        SetRow { text: "Chosen lights off"; MorphButton { text: "Off"; enabled: kbd.perkeyAvailable && p.sel.length > 0; onClicked: kbd.perkeyAssign(p.sel, 0, 0, 0) } }
        SetRow { text: "Every light in this colour"; MorphButton { text: "Colour all"; enabled: kbd.perkeyAvailable; onClicked: kbd.perkeyAssignHsv(p.everything(), p.hue, p.sat, p.val) } }
        SetRow { text: "Every light off"; HoldButton { text: "Clear all"; enabled: kbd.perkeyAvailable; onConfirmed: kbd.perkeyAssign(p.everything(), 0, 0, 0) } }
        SetRow { text: "Read the colours again"; sub: kbd.perkeyText; MorphButton { text: "Read"; enabled: kbd.perkeyAvailable; onClicked: kbd.perkeyRead() } } }

    // ---- per layer
    Section { visible: p.scope === 2; title: "Layer"; note: "The keyboard switches to these lights while the layer is used, and back when you leave it."
        Bar { visible: kbd.connected && !kbd.layerLightAvailable; width: parent.width; text: "This keyboard firmware has no lights per layer. Update it on the Updates page." }
        Segmented { model: ["Fn", "Layer 2", "Layer 3"]; current: p.lyr - 1; onPicked: (i) => p.lyr = i + 1 }
        Item { width: 1; height: 6 }
        SettingToggle { text: "Its own lights"; enabled: kbd.connected && kbd.layerLightAvailable; checked: p.ld.on; onToggled: (v) => kbd.setLayerLight(p.lyr, "on", v) }
        Column { width: parent.width; enabled: kbd.connected && p.ld.on
            SetRow { text: "Effect"; line: true; Dropdown { width: 220; popupHeight: 340; model: kbd.effects.map(function (e) { return e[1] }); current: p.effectName(p.ld.effect); onPicked: (v) => kbd.setLayerLight(p.lyr, "effect", p.effectId(v)) } }
            SetRow { text: "Hue"; HueBar { anchors.verticalCenter: parent.verticalCenter; value: p.ld.hue; onMoved: (v) => kbd.setLayerLight(p.lyr, "hue", v) } }
            LabeledSlider { label: "Saturation"; percent: true; value: p.ld.sat; onMoved: (v) => kbd.setLayerLight(p.lyr, "sat", v) }
            LabeledSlider { label: "Brightness"; percent: true; value: p.ld.brightness; onMoved: (v) => kbd.setLayerLight(p.lyr, "brightness", v) } }
        Item { width: 1; height: 8 }
        LinkText { text: "Read again from the keyboard"; enabled: kbd.connected; onClicked: kbd.readLayerLight() } }
}
