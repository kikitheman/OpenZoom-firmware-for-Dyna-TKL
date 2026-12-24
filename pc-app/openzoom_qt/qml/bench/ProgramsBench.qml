import QtQuick

// Other keys and lights while a program is in front. The keyboard shows the keys that change.
Pad {
    id: p
    property var cfg: services.profiles()
    property int cur: cfg.programs.length ? 0 : -1
    property string err: ""
    readonly property var prog: cur >= 0 && cur < cfg.programs.length ? cfg.programs[cur] : null
    Connections { target: services; function onProfilesChanged() { p.cfg = services.profiles() } }
    onCurChanged: err = ""
    function light(key, v) { var l = prog.light, d = {on: l.on, effect: l.effect, hue: l.hue, sat: l.sat, brightness: l.brightness}; d[key] = v; services.setProgramLight(cur, d) }
    tint: { var t = {}; if (prog && board.link === "on") board.numbers(prog.rules.map(function (r) { return r.src })).forEach(function (i) { if (i >= 0) t[i] = {c: Ui.accent, ink: Ui.accentInk} }); return t }
    over: prog && prog.light.on && board.link === "on" ? {effect: prog.light.effect, hue: prog.light.hue, sat: prog.light.sat, val: prog.light.brightness, speed: board.light.speed || 0, picture: board.light.picture || "", loop: board.light.loop || 0} : null
    Two { share: 0.44
        a: [Group { title: "Programs"; note: p.cfg.programs.length ? "" : "None yet. Type the program's file name, or press Detect and click on its window."
                Flow { width: parent.width; spacing: 6; visible: p.cfg.programs.length > 0; bottomPadding: 10
                    Repeater { model: p.cfg.programs; Chip { objectName: "program"; text: modelData.exe; on: index === p.cur; onClicked: p.cur = index } } }
                PickExe { width: parent.width; onAdd: (exe) => { services.addProgram(exe); var n = exe.trim().toLowerCase(); for (var i = 0; i < p.cfg.programs.length; i++) if (p.cfg.programs[i].exe === n) p.cur = i } } },
            Group { title: "Switching"; note: services.profileStatus
                LineFlip { objectName: "profilesOn"; text: "Change keys for the program in front"; sub: "In the keyboard's working memory only, on Base; ends when the app closes"; on: p.cfg.enabled; onToggled: (v) => services.setProfileSwitches(v, p.cfg.wireless) }
                LineFlip { text: "Also over Bluetooth and 2.4 GHz"; sub: "The app then types the replacement on this PC. Windows only."; on: p.cfg.wireless; onToggled: (v) => services.setProfileSwitches(p.cfg.enabled, v) } }]
        b: [Group { visible: p.prog !== null; title: p.prog ? "Keys in " + p.prog.exe : ""
                Repeater { model: p.prog ? p.prog.rules : []
                    Item { width: parent.width; height: 38
                        Rectangle { width: parent.width; height: 1; color: Ui.hair }
                        Row { spacing: 10; anchors.verticalCenter: parent.verticalCenter; Tx { text: modelData.src; font.weight: Font.DemiBold } Ic { name: "right"; s: 14; c: Ui.dim; anchors.verticalCenter: parent.verticalCenter } Tx { text: modelData.dst } }
                        Btn { anchors.right: parent.right; anchors.verticalCenter: parent.verticalCenter; kind: "text"; text: "Remove"; onClicked: services.removeRule(p.cur, index) } } }
                Item { width: 1; height: 8 }
                Row { spacing: 8; width: parent.width
                    Entry { id: src; objectName: "ruleKey"; width: 112; placeholderText: "Key: CAPS"; onAccepted: dst.forceActiveFocus() }
                    Ic { name: "right"; s: 14; c: Ui.dim; anchors.verticalCenter: parent.verticalCenter }
                    Entry { id: dst; objectName: "ruleSends"; width: parent.width - 112 - 14 - 24 - ar.width; placeholderText: "sends: Ctrl+Z"; onAccepted: ar.clicked() }
                    Btn { id: ar; objectName: "ruleAdd"; text: "Add"; enabled: src.text.trim() !== "" && dst.text.trim() !== ""; onClicked: { p.err = services.addRule(p.cur, src.text, dst.text); if (p.err === "") { src.text = ""; dst.text = "" } } } }
                Notice { visible: p.err !== ""; c: Ui.bad; text: p.err }
                Note { topPadding: 8; text: "Keys: CAPS, A, F5, ESC, SPC. Sends: A, Ctrl+Z, Ctrl+Shift+T, F13, MUTE." } },
            Group { visible: p.prog !== null; title: "Lights"
                LineFlip { text: "Change the lights too"; sub: "Only while the program is in front; not saved on the keyboard"; on: p.prog ? p.prog.light.on : false; onToggled: (v) => p.light("on", v) }
                Column { width: parent.width; visible: p.prog ? p.prog.light.on : false; spacing: 4
                    Line { text: "Effect"; Drop { width: 190; label: "Effect"; model: kbd.effects.map(function (e) { return e[1] }); current: { if (!p.prog) return ""; var e = kbd.effects.filter(function (x) { return x[0] === p.prog.light.effect }); return e.length ? e[0][1] : "" }
                            onPicked: (v) => p.light("effect", kbd.effects.filter(function (x) { return x[1] === v })[0][0]) } }
                    LineSlide { text: "Brightness"; percent: true; value: p.prog ? p.prog.light.brightness : 0; onFinished: (v) => p.light("brightness", v) }
                    Colour { width: parent.width; height: 96; hue: p.prog ? p.prog.light.hue : 0; sat: p.prog ? p.prog.light.sat : 0; onMoved: (h, s) => { hue = h; sat = s } onFinished: { var l = p.prog.light; services.setProgramLight(p.cur, {on: l.on, effect: l.effect, hue: hue, sat: sat, brightness: l.brightness}); hue = Qt.binding(function () { return p.prog ? p.prog.light.hue : 0 }); sat = Qt.binding(function () { return p.prog ? p.prog.light.sat : 0 }) } } } },
            Hold { visible: p.prog !== null; objectName: "dropProgram"; text: "Hold to remove this program"; onConfirmed: { services.removeProgram(p.cur); p.cur = p.cfg.programs.length ? 0 : -1 } }] }
}
