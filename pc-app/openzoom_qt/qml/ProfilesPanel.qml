import QtQuick

Column { id: p
    spacing: 14
    property var cfg: services.profiles()
    property int sel: -1
    property string err: ""
    Connections { target: services; function onProfilesChanged() { p.cfg = services.profiles() }
        function onDetectedChanged(exe) { if (exe) exeField.text = exe } }
    property var prog: sel >= 0 && sel < cfg.programs.length ? cfg.programs[sel] : null
    Card { width: parent.width
        Column { spacing: 8; width: parent.width
            Text { text: "Program profiles"; color: Theme.fg; font.pixelSize: Theme.fs(17); font.bold: true }
            Text { width: parent.width; wrapMode: Text.WordWrap; color: Theme.dim; font.pixelSize: Theme.fs(12)
                text: "Replace keys while a program is in front, for example Caps Lock sending Ctrl+Z in an editor. The app watches the active window (Windows) and sends the replacements to the keyboard; they are kept in the keyboard's RAM, nothing is written to its memory, and they end when the app closes or the keyboard is unplugged. Works on the base layer only (not while Fn is held). Built, not yet tested on hardware." }
            SettingToggle { text: "Change keys for the program in front"; checked: p.cfg.enabled; onToggled: (v) => services.setProfileSwitches(v, p.cfg.wireless) }
            SettingToggle { text: "Also work over Bluetooth and 2.4 GHz (the app types the replacement on this PC; Windows only)"; checked: p.cfg.wireless; height: 52; onToggled: (v) => services.setProfileSwitches(p.cfg.enabled, v) }
            Text { width: parent.width; wrapMode: Text.WordWrap; color: Theme.dim; font.pixelSize: Theme.fs(13); text: services.profileStatus }
        } }
    Card { width: parent.width
        Column { spacing: 8; width: parent.width
            Text { text: "Programs"; color: Theme.fg; font.pixelSize: Theme.fs(15); font.bold: true }
            Flow { width: parent.width; spacing: 6
                Repeater { model: p.cfg.programs
                    Rectangle { width: pt.implicitWidth + 24; height: 30; radius: 7; color: index === p.sel ? Theme.accent : Theme.soft
                        Text { id: pt; anchors.centerIn: parent; text: modelData.exe + "  (" + modelData.rules.length + ")"; font.pixelSize: Theme.fs(12); color: index === p.sel ? Theme.bg : Theme.fg }
                        MouseArea { anchors.fill: parent; onClicked: p.sel = index } } } }
            Row { spacing: 8; height: 38
                Field { id: exeField; anchors.verticalCenter: parent.verticalCenter; width: 220; placeholder: "program file, e.g. code.exe" }
                MorphButton { anchors.verticalCenter: parent.verticalCenter; text: "Add"; width: 90; onClicked: { services.addProgram(exeField.text); p.sel = p.cfg.programs.length - 1; exeField.text = "" } }
                MorphButton { anchors.verticalCenter: parent.verticalCenter; text: "Detect (3 s)"; width: 150; onClicked: services.detectProgram() }
                HoldButton { anchors.verticalCenter: parent.verticalCenter; text: "Remove program"; enabled: p.prog !== null; onConfirmed: { services.removeProgram(p.sel); p.sel = -1 } } }
        } }
    Card { width: parent.width; visible: p.prog !== null
        Column { spacing: 8; width: parent.width
            Text { text: p.prog ? "Keys in " + p.prog.exe : ""; color: Theme.fg; font.pixelSize: Theme.fs(15); font.bold: true }
            Repeater { model: p.prog ? p.prog.rules : []
                Row { spacing: 12; height: 30
                    Text { anchors.verticalCenter: parent.verticalCenter; text: modelData.src + "  becomes  " + modelData.dst; color: Theme.fg; font.pixelSize: Theme.fs(13); width: 300 }
                    Text { anchors.verticalCenter: parent.verticalCenter; text: "Remove"; color: Theme.bad; font.pixelSize: Theme.fs(13)
                        MouseArea { anchors.fill: parent; anchors.margins: -6; onClicked: services.removeRule(p.sel, index) } } } }
            Row { spacing: 8; height: 38
                Field { id: src; anchors.verticalCenter: parent.verticalCenter; width: 140; placeholder: "Key, e.g. CAPS" }
                Text { anchors.verticalCenter: parent.verticalCenter; text: "becomes"; color: Theme.dim; font.pixelSize: Theme.fs(13) }
                Field { id: dst; anchors.verticalCenter: parent.verticalCenter; width: 180; placeholder: "Sends, e.g. Ctrl+Z" }
                MorphButton { anchors.verticalCenter: parent.verticalCenter; text: "Add rule"; width: 130
                    onClicked: { p.err = services.addRule(p.sel, src.text, dst.text); if (p.err === "") { src.text = ""; dst.text = "" } } } }
            Text { visible: p.err !== ""; color: Theme.bad; font.pixelSize: Theme.fs(13); text: p.err; width: parent.width; wrapMode: Text.WordWrap }
            Text { width: parent.width; wrapMode: Text.WordWrap; color: Theme.dim; font.pixelSize: Theme.fs(12); text: "Key names: CAPS, A, F5, ESC, SPC ... Sends: A, Ctrl+Z, Ctrl+Shift+T, F13, MUTE ..." }
            SettingToggle { text: "Also change the lighting while this program is in front (not saved on the keyboard)"; height: 52
                checked: p.prog ? p.prog.light.on : false
                onToggled: (v) => { var l = p.prog.light; services.setProgramLight(p.sel, {on: v, effect: l.effect, hue: l.hue, sat: l.sat, brightness: l.brightness}) } }
            Row { spacing: 12; height: 38
                Text { anchors.verticalCenter: parent.verticalCenter; width: 120; text: "Effect"; color: Theme.fg; font.pixelSize: Theme.fs(14) }
                Dropdown { anchors.verticalCenter: parent.verticalCenter; width: 240; popupHeight: 340; model: kbd.effects.map(function (e) { return e[1] })
                    current: { if (!p.prog) return ""; var e = kbd.effects.filter(function (x) { return x[0] === p.prog.light.effect }); return e.length ? e[0][1] : "" }
                    onPicked: (v) => { var l = p.prog.light; services.setProgramLight(p.sel, {on: l.on, effect: kbd.effects.filter(function (x) { return x[1] === v })[0][0], hue: l.hue, sat: l.sat, brightness: l.brightness}) } } }
            Repeater { model: [["hue", "Hue"], ["sat", "Saturation"], ["brightness", "Brightness"]]
                LabeledSlider { label: modelData[1]; value: p.prog ? p.prog.light[modelData[0]] : 0
                    onMoved: (v) => { var l = p.prog.light; var d = {on: l.on, effect: l.effect, hue: l.hue, sat: l.sat, brightness: l.brightness}; d[modelData[0]] = v; services.setProgramLight(p.sel, d) } } }
        } }
}
