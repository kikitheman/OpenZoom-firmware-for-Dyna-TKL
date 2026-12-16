import QtQuick

Column {
    id: p
    spacing: 14
    property int rev: 0
    Connections { target: kbd; function onDataChanged() { p.rev++ } }
    Text { width: parent.width; wrapMode: Text.WordWrap; color: Theme.dim; font.pixelSize: Theme.fs(13)
        text: "Give a layer its own lighting. The keyboard switches to it when you use that layer and back to your normal lighting when you leave it. Press Save to keep it after unplugging. Needs keyboard firmware with this feature." }
    Text { visible: !kbd.layerLightAvailable; color: Theme.bad; font.pixelSize: Theme.fs(13); text: "This keyboard firmware has no lighting per layer. Update the firmware first." }
    Repeater { model: [1, 2, 3]
        Card { width: p.width
            Column { spacing: 8; width: parent.width
                property int n: modelData
                property var d: { p.rev; return kbd.layerLight(n) }
                SettingToggle { text: ["", "Layer 1 (while Fn is held)", "Layer 2", "Layer 3"][parent.n]; checked: parent.d.on; onToggled: (v) => kbd.setLayerLight(parent.n, "on", v) }
                Row { spacing: 12; height: 38
                    Text { anchors.verticalCenter: parent.verticalCenter; width: 120; text: "Effect"; color: Theme.fg; font.pixelSize: Theme.fs(14) }
                    Dropdown { anchors.verticalCenter: parent.verticalCenter; width: 240; popupHeight: 340
                        model: kbd.effects.map(function (e) { return e[1] })
                        current: { var e = kbd.effects.filter(function (x) { return x[0] === parent.parent.d.effect }); return e.length ? e[0][1] : "Solid colour" }
                        onPicked: (v) => kbd.setLayerLight(parent.parent.n, "effect", kbd.effects.filter(function (x) { return x[1] === v })[0][0]) } }
                LabeledSlider { label: "Hue"; value: parent.d.hue; onMoved: (v) => kbd.setLayerLight(parent.n, "hue", v) }
                LabeledSlider { label: "Saturation"; value: parent.d.sat; onMoved: (v) => kbd.setLayerLight(parent.n, "sat", v) }
                LabeledSlider { label: "Brightness"; value: parent.d.brightness; onMoved: (v) => kbd.setLayerLight(parent.n, "brightness", v) }
            } } }
    Row { spacing: 12
        MorphButton { text: "Read from keyboard"; width: 220; enabled: kbd.connected; onClicked: kbd.readLayerLight() }
        MorphButton { text: "Save to keyboard"; width: 220; enabled: kbd.connected; onClicked: kbd.saveSettings() }
    }
}
