import QtQuick

Page {
    id: p
    objectName: "programsPage"
    title: "Programs"
    lead: "Other keys and lights while a program is in front, for example Caps Lock as Ctrl+Z in an editor."
    property var cfg: services.profiles()
    property int sel: cfg.programs.length ? 0 : -1
    property string err: ""
    readonly property var prog: sel >= 0 && sel < cfg.programs.length ? cfg.programs[sel] : null
    Connections { target: services; function onProfilesChanged() { p.cfg = services.profiles() } }
    onSelChanged: err = ""
    function light(key, v) { var l = prog.light, d = {on: l.on, effect: l.effect, hue: l.hue, sat: l.sat, brightness: l.brightness}; d[key] = v; services.setProgramLight(sel, d) }
    Section { line: false; title: "Switch"; note: services.profileStatus
        SettingToggle { text: "Change keys for the program in front"; sub: "Kept in the keyboard's working memory only; it ends when the app closes. Works on the Base layer."; checked: p.cfg.enabled; onToggled: (v) => services.setProfileSwitches(v, p.cfg.wireless) }
        SettingToggle { text: "Also over Bluetooth and 2.4 GHz"; sub: "The app then types the replacement on this PC. Windows only."; checked: p.cfg.wireless; onToggled: (v) => services.setProfileSwitches(p.cfg.enabled, v) } }
    Section { title: "Programs"
        Flow { width: parent.width; spacing: 5; visible: p.cfg.programs.length > 0
            Repeater { model: p.cfg.programs
                Chip { text: modelData.exe + "  (" + modelData.rules.length + ")"; on: index === p.sel; onClicked: p.sel = index } } }
        Say { visible: p.cfg.programs.length === 0; text: "None yet. Type the program's file name, or press Detect and click on the program's window within three seconds." }
        Item { width: 1; height: 10 }
        ProgramPicker { onAdd: (exe) => { services.addProgram(exe); var n = exe.trim().toLowerCase(); for (var i = 0; i < p.cfg.programs.length; i++) if (p.cfg.programs[i].exe === n) p.sel = i } } }
    Section { visible: p.prog !== null; title: p.prog ? "Keys in " + p.prog.exe : ""; note: "Key names: CAPS, A, F5, ESC, SPC. Sends: A, Ctrl+Z, Ctrl+Shift+T, F13, MUTE."
        Repeater { model: p.prog ? p.prog.rules : []
            SetRow { text: modelData.src + "  becomes  " + modelData.dst; LinkText { anchors.verticalCenter: parent.verticalCenter; text: "Remove"; onClicked: services.removeRule(p.sel, index) } } }
        Item { width: 1; height: 6 }
        Flow { width: parent.width; spacing: 8
            Field { id: src; width: 130; placeholder: "Key, e.g. CAPS" }
            Item { width: bt.width; height: 34; Txt { id: bt; anchors.verticalCenter: parent.verticalCenter; text: "becomes"; color: Theme.dim } }
            Field { id: dst; width: 160; placeholder: "e.g. Ctrl+Z"; onAccepted: ar.clicked() }
            MorphButton { id: ar; text: "Add"; onClicked: { p.err = services.addRule(p.sel, src.text, dst.text); if (p.err === "") { src.text = ""; dst.text = "" } } } }
        Txt { visible: p.err !== ""; topPadding: 6; color: Theme.bad; text: p.err; width: parent.width; wrapMode: Text.WordWrap }
        Item { width: 1; height: 12 }
        HoldButton { text: "Remove this program"; onConfirmed: { services.removeProgram(p.sel); p.sel = p.cfg.programs.length ? 0 : -1 } } }
    Section { visible: p.prog !== null; title: "Lights"; note: "Only while the program is in front. Not saved on the keyboard."
        SettingToggle { text: "Change the lights too"; checked: p.prog ? p.prog.light.on : false; onToggled: (v) => p.light("on", v) }
        Column { width: parent.width; visible: p.prog ? p.prog.light.on : false
            SetRow { text: "Effect"
                Dropdown { width: 200; popupHeight: 340; model: kbd.effects.map(function (e) { return e[1] })
                    current: { if (!p.prog) return ""; var e = kbd.effects.filter(function (x) { return x[0] === p.prog.light.effect }); return e.length ? e[0][1] : "" }
                    onPicked: (v) => p.light("effect", kbd.effects.filter(function (x) { return x[1] === v })[0][0]) } }
            Repeater { model: [["hue", "Hue"], ["sat", "Saturation"], ["brightness", "Brightness"]]
                LabeledSlider { label: modelData[1]; percent: index > 0; value: p.prog ? p.prog.light[modelData[0]] : 0; onMoved: (v) => p.light(modelData[0], v) } } } }
}
