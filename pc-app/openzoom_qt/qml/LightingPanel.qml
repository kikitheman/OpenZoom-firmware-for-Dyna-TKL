import QtQuick

Column {
    id: p
    spacing: 14
    property int rev: 0
    Connections { target: kbd; function onDataChanged() { p.rev++ } }
    Card { width: parent.width
        Column { spacing: 8; width: parent.width
            Text { text: "Effects"; color: Theme.fg; font.pixelSize: Theme.fs(17); font.bold: true }
            Text { width: parent.width; wrapMode: Text.WordWrap; color: Theme.dim; font.pixelSize: Theme.fs(12)
                text: "Live changes; press Save to keep them after unplugging. Effect numbering is derived from the firmware's enabled effects." }
            Row { spacing: 12; height: 38
                Text { anchors.verticalCenter: parent.verticalCenter; width: 120; text: "Effect"; color: Theme.fg; font.pixelSize: Theme.fs(14) }
                Dropdown { id: eff; anchors.verticalCenter: parent.verticalCenter; width: 240; popupHeight: 340
                    model: kbd.effects.map(function (e) { return e[1] })
                    current: { p.rev; var e = kbd.effects.filter(function (x) { return x[0] === kbd.rgbValue("effect") }); return e.length ? e[0][1] : "Effect " + kbd.rgbValue("effect") }
                    onPicked: (v) => { var e = kbd.effects.filter(function (x) { return x[1] === v })[0]; kbd.setRgb("effect", e[0]) } } }
            Text { visible: { p.rev; return kbd.rgbValue("effect") === 12 } width: parent.width; wrapMode: Text.WordWrap; color: Theme.dim; font.pixelSize: Theme.fs(12)
                text: "Shows the picture of the theme on the screen, with every key as one pixel, and changes by itself when you send another theme. Speed, hue and saturation are not used." }
            LabeledSlider { label: "Brightness"; value: { p.rev; return kbd.rgbValue("brightness") } onMoved: (v) => kbd.setRgb("brightness", v) }
            LabeledSlider { label: "Speed"; value: { p.rev; return kbd.rgbValue("speed") } onMoved: (v) => kbd.setRgb("speed", v) }
            LabeledSlider { label: "Saturation"; value: { p.rev; return kbd.rgbValue("sat") } onMoved: (v) => kbd.setRgb("sat", v) }
            Row { spacing: 12; height: 36
                Text { anchors.verticalCenter: parent.verticalCenter; width: 120; text: "Hue"; color: Theme.fg; font.pixelSize: Theme.fs(14) }
                Rectangle { id: hueBar; anchors.verticalCenter: parent.verticalCenter; width: 300; height: 16; radius: 8
                    gradient: Gradient { orientation: Gradient.Horizontal
                        GradientStop { position: 0.00; color: "#ff0000" } GradientStop { position: 0.17; color: "#ffff00" }
                        GradientStop { position: 0.33; color: "#00ff00" } GradientStop { position: 0.50; color: "#00ffff" }
                        GradientStop { position: 0.67; color: "#0000ff" } GradientStop { position: 0.83; color: "#ff00ff" }
                        GradientStop { position: 1.00; color: "#ff0000" } }
                    Rectangle { x: (parent.width - 8) * (p.rev, kbd.rgbValue("hue")) / 255; y: -3; width: 8; height: 22; radius: 4; color: Theme.fg; border.color: Theme.bg }
                    MouseArea { anchors.fill: parent; onPressed: (m) => kbd.setRgb("hue", Math.round(255 * Math.max(0, Math.min(1, m.x / width))))
                        onPositionChanged: (m) => { if (pressed) kbd.setRgb("hue", Math.round(255 * Math.max(0, Math.min(1, m.x / width)))) } } }
                Rectangle { anchors.verticalCenter: parent.verticalCenter; width: 36; height: 28; radius: 7; border.color: Theme.border
                    color: { p.rev; return kbd.hexColour(kbd.rgbValue("hue")) } } }
            SettingToggle { text: "Send system audio level (Audio pulse, Audio bars)"; enabled: kbd.connected && kbd.audioMissing === ""; checked: kbd.audioOn; onToggled: (v) => kbd.setAudio(v) }
            Text { visible: kbd.audioMissing !== "" || kbd.audioNote !== ""; width: parent.width; wrapMode: Text.WordWrap; color: Theme.dim; font.pixelSize: Theme.fs(12)
                text: kbd.audioMissing !== "" ? "Off: " + kbd.audioMissing : kbd.audioNote }
            Row { spacing: 12
                MorphButton { text: "Save lighting to keyboard"; width: 280; enabled: kbd.connected; onClicked: kbd.saveLighting() }
            }
        } }
}
