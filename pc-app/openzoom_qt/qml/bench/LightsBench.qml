import QtQuick

// The key lights: for the whole keyboard, for single keys (chosen on the keyboard itself), for each layer.
Pad {
    id: p
    need: "lights"
    readonly property string part: nav.page === "lights" ? nav.part || "all" : was
    property string was: "all"
    Connections { target: nav; function onChanged() { if (nav.page === "lights") p.was = nav.part || "all" } }
    property int lyr: 1
    property int rev: 0
    Connections { target: kbd; function onDataChanged() { p.rev++ } }
    readonly property var ld: { rev; return kbd.layerLight(lyr) }
    readonly property bool can: board.link === "on"
    readonly property bool pk: can && kbd.perkeyAvailable
    multi: part === "keys"
    lay: part === "layers" ? lyr : 0
    over: part === "keys" && can ? board.singles : part === "layers" && can && ld.on ? {effect: ld.effect, hue: ld.hue, sat: ld.sat, val: ld.brightness, speed: board.light.speed || 0, picture: board.light.picture || "", loop: board.light.loop || 0} : null

    // ---- the chosen keys and their colour
    readonly property int chosenCount: Object.keys(many).length
    readonly property var leds: { chosenCount; return board.leds(Object.keys(many).map(Number)) }
    property int hue: 110
    property int sat: 200
    property int val: 255
    onChosen: (ids, add) => { var m = add ? Object.assign({}, many) : {}
        if (add && ids.length === 1 && m[ids[0]]) delete m[ids[0]]; else for (var i = 0; i < ids.length; i++) m[ids[i]] = true
        many = m; if (ids.length) sel = ids[0] < 1000 ? ids[0] : -1; take() }
    onPicked: (i) => { sel = i; if (i >= 0) { var m = {}; m[i] = true; many = m; take() } else many = ({}) }
    function take() { if (!chosenCount) return; var c = Qt.color(kbd.perkeyColour(leds[0])); if (c.hsvValue > 0) { if (c.hsvHue >= 0) hue = Math.min(255, Math.round(c.hsvHue * 256)); sat = Math.round(c.hsvSaturation * 255) } val = Math.round(c.hsvValue * 255) }
    function all() { var m = {}; board.everyLight().forEach(function (i) { m[i] = true }); return m }
    function paint() { if (chosenCount) { if (val < 6) val = 255; kbd.perkeyAssignHsv(leds, hue, sat, val) } }

    Leaf { here: p.part === "all"
        Shine { enabled: p.can; effect: board.light.effect || 0; val: board.light.val || 0; hue: board.light.hue || 0; sat: board.light.sat || 0; speed: board.light.speed || 0; onPut: (k, v) => kbd.setRgb(k, v)
            extra: [LineFlip { objectName: "audio"; text: "Follow the sound of this PC"; enabled: p.can && kbd.audioMissing === ""; on: kbd.audioOn; onToggled: (v) => kbd.setAudio(v)
                    sub: kbd.audioMissing !== "" ? "Off: " + kbd.audioMissing : kbd.audioNote !== "" ? kbd.audioNote : "For Audio pulse and Audio bars" },
                Line { text: "Colour of the screen's theme"; Btn { text: "Use it"; enabled: p.can; onClicked: themeModel.syncLighting() } }] } }

    Leaf { here: p.part === "keys"
        Item { width: parent ? parent.width : 800; implicitHeight: Math.max(lk.height, rk.height); enabled: p.pk
            Column { id: lk; width: Math.round((parent.width - 56) * 0.4)
                Tx { objectName: "chosenWord"; text: p.chosenCount ? p.chosenCount + (p.chosenCount === 1 ? " light chosen" : " lights chosen") : "Choose keys"; font.pixelSize: Ui.title; font.weight: Font.DemiBold; bottomPadding: 3 }
                Note { text: "Click a key, or draw a box over several. Shift or Ctrl adds more. The lamps and the five corner lights of the case can be chosen too."; bottomPadding: 10 }
                Row { spacing: 8; bottomPadding: 12
                    Btn { objectName: "chooseAll"; text: "All"; onClicked: { p.many = p.all(); p.take() } }
                    Btn { text: "None"; enabled: p.chosenCount > 0; onClicked: { p.many = ({}); p.sel = -1 } }
                    Btn { objectName: "darken"; text: "Switch off"; enabled: p.chosenCount > 0; onClicked: { kbd.perkeyAssign(p.leds, 0, 0, 0); p.val = 0 } } }
                Notice { visible: p.can && !p.pk; text: kbd.perkeyText }
                Line { visible: p.pk && board.light.effect !== 8; text: "The keyboard shows another effect now"; Btn { objectName: "usePerkey"; text: "Show these colours"; onClicked: kbd.perkeyUseEffect() } }
                Line { text: "Every light off"; sub: "All 100 at once"; Hold { text: "Hold to clear"; onConfirmed: kbd.perkeyAssign(board.leds(board.everyLight()), 0, 0, 0) } } }
            Column { id: rk; x: lk.width + 56; width: parent.width - x; spacing: 10; enabled: p.pk && p.chosenCount > 0
                Colour { objectName: "keyColour"; width: parent.width; height: 128; hue: p.hue; sat: p.sat; onMoved: (h, s) => { p.hue = h; p.sat = s; p.paint() } }
                LineSlide { text: "Brightness"; percent: true; words: 90; value: p.val; onMoved: (v) => { p.val = Math.max(v, 6); p.paint() } }
                Row { spacing: 10
                    Rectangle { width: 34; height: 34; radius: Ui.r; color: Qt.hsva(p.hue / 256, p.sat / 255, p.val / 255, 1); border.width: 1; border.color: "#60808080"; opacity: rk.enabled ? 1 : 0.42 }
                    Entry { id: hx; objectName: "hexField"; width: 112; placeholderText: "#rrggbb"; wrong: text !== "" && !/^#?[0-9a-fA-F]{0,6}$/.test(text); Accessible.name: "Exact colour"
                        onAccepted: { var m = /^#?([0-9a-fA-F]{6})$/.exec(text.trim()); if (!m || !p.chosenCount) return; var v = parseInt(m[1], 16); kbd.perkeyAssign(p.leds, v >> 16, (v >> 8) & 255, v & 255); p.take() } }
                    Btn { objectName: "hexApply"; text: "Use"; enabled: /^#?[0-9a-fA-F]{6}$/.test(hx.text.trim()); onClicked: hx.accepted() } }
                Row { spacing: 18; enabled: p.pk
                    Btn { kind: "text"; text: "This colour for every light"; onClicked: kbd.perkeyAssignHsv(board.leds(board.everyLight()), p.hue, p.sat, p.val) }
                    Btn { kind: "text"; text: "Read from the keyboard"; onClicked: kbd.perkeyRead() } } } } }

    Leaf { here: p.part === "layers"
        Column { width: parent ? parent.width : 800; spacing: 4
            Notice { visible: p.can && !kbd.layerLightAvailable; text: "This keyboard firmware has no lights per layer. Update it first."; Btn { text: "Updates"; onClicked: nav.go("updates") } }
            Item { width: parent.width; height: 40; enabled: p.can && kbd.layerLightAvailable
                Tabs { label: "Layer"; model: ["Fn", "Layer 2", "Layer 3"]; current: p.lyr - 1; gap: 24; onPicked: (i) => p.lyr = i + 1 }
                Row { anchors.right: parent.right; spacing: 22
                    Btn { kind: "text"; text: "Read from the keyboard"; onClicked: kbd.readLayerLight() }
                    Row { spacing: 10; height: Ui.ctl; Tx { text: "Its own lights"; anchors.verticalCenter: parent.verticalCenter }
                        Flip { id: own; objectName: "ownLights"; anchors.verticalCenter: parent.verticalCenter; Accessible.name: "Its own lights"; checked: p.ld.on === true; onToggled: { kbd.setLayerLight(p.lyr, "on", checked); checked = Qt.binding(function () { return p.ld.on === true }) } } } } }
            Note { visible: !p.ld.on; text: "Off: on this layer the keyboard keeps the lights it has. On: it switches to these while the layer is used, and back when you leave it."; bottomPadding: 10 }
            Shine { enabled: p.can && kbd.layerLightAvailable && p.ld.on === true; effect: p.ld.effect || 0; val: p.ld.brightness || 0; hue: p.ld.hue || 0; sat: p.ld.sat || 0; onPut: (k, v) => kbd.setLayerLight(p.lyr, k, v) } } }
}
