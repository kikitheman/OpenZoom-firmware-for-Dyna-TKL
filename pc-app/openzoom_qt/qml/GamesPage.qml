import QtQuick

Page {
    id: p
    objectName: "gamesPage"
    title: "Games"
    lead: "What changes by itself while a game is in front."
    property var g: services.games
    property var cfg: g.state()
    property var opt: g.options()
    property var st: g.steering()
    property var sd: kbd.socdState()
    property string err: ""
    property bool present: true
    readonly property bool wheelOk: st.ok && (st.target === st.targets[0] || !st.own)
    Connections { target: p.g
        function onChanged() { p.cfg = p.g.state(); p.st = p.g.steering() }
        function onKeyboardChanged() { p.opt = p.g.options(); p.st = p.g.steering() }
        function onLivePresent(on) { p.present = on } }
    Connections { target: kbd; function onSocdChanged() { p.sd = kbd.socdState() } }
    Component.onDestruction: if (services) services.games.setTesting(false)
    onVisibleChanged: if (!visible) g.setTesting(false)
    function where() { if (nav.page === "games" && nav.part === "pairs") Qt.callLater(function () { p.show(pairs) }) }
    Component.onCompleted: where()
    Connections { target: nav; function onChanged() { p.where() } }
    function steer(key, v) { p.err = p.g.setSteer(key, v); if (p.err !== "") p.st = p.g.steering() }
    function setPair(i, side, v) { var a = JSON.parse(JSON.stringify(sd.pairs)); a[i][side] = v; kbd.socdEdit(sd.enabled, sd.mode, a) }
    component KeyPick: SetRow { id: kp; property string value; property bool must: false; signal picked(string v); line: true
        Dropdown { width: 120; popupHeight: 300; model: kp.must ? kbd.socdKeys.slice(1) : kbd.socdKeys; current: kp.value; onPicked: (v) => kp.picked(v) } }

    Section { title: "Game mode"; note: "Fn+G switches it by hand: green flash on, red flash off."; line: false
        SettingToggle { text: "On by itself when a game is in front"; sub: p.g.status; checked: p.cfg.auto; onToggled: (v) => p.g.setSwitches(v, p.cfg.find) }
        SettingToggle { text: "Find games by itself"; sub: "From Windows' own list and the folders of game shops"; enabled: p.cfg.auto; checked: p.cfg.find; onToggled: (v) => p.g.setSwitches(p.cfg.auto, v) }
        SettingToggle { text: "The Windows key does nothing"; enabled: p.opt.ok; checked: p.opt.win; onToggled: (v) => p.g.setOption("win", v) }
        SettingToggle { text: "Combos and tap dance pause"; sub: "Tap dance keys send their single-tap key at once"; enabled: p.opt.ok; checked: p.opt.plain; onToggled: (v) => p.g.setOption("plain", v) }
        SettingToggle { text: "The 2.4 GHz link stays awake"; sub: "No delay on the first key after a pause; uses more battery"; enabled: p.opt.ok; checked: p.opt.awake; onToggled: (v) => p.g.setOption("awake", v) } }
    Section { title: "Your games"; note: "Only games that need something special. Counter-Strike 2 removes players from official matches for key pair help, so it is off there unless you change it."; wide: true
        Say { visible: p.cfg.list.length === 0; text: "Nothing here yet." }
        Repeater { model: p.cfg.list
            SetRow { id: gr; property int gi: index; text: modelData.exe; line: index > 0
                Row { spacing: 14
                    Row { spacing: 6; anchors.verticalCenter: parent.verticalCenter; Say { width: implicitWidth; anchors.verticalCenter: parent.verticalCenter; text: "Game mode" } Toggle { label: "Game mode"; checked: modelData.game; onToggled: (v) => p.g.setEntry(gr.gi, "game", v) } }
                    Row { spacing: 6; anchors.verticalCenter: parent.verticalCenter; Say { width: implicitWidth; anchors.verticalCenter: parent.verticalCenter; text: "Key pairs" } Dropdown { width: 170; model: p.g.socdNames; current: modelData.socdName; onPicked: (v) => p.g.setEntry(gr.gi, "socd", v) } }
                    Row { spacing: 6; anchors.verticalCenter: parent.verticalCenter; Say { width: implicitWidth; anchors.verticalCenter: parent.verticalCenter; text: "Steering" } Toggle { label: "Steering"; checked: modelData.steer; onToggled: (v) => p.g.setEntry(gr.gi, "steer", v) } }
                    LinkText { anchors.verticalCenter: parent.verticalCenter; text: "Remove"; onClicked: p.g.remove(gr.gi) } } } }
        Item { width: 1; height: 10 }
        ProgramPicker { placeholder: "game file, e.g. cs2.exe"; onAdd: (exe) => p.g.add(exe) }
        Flow { width: parent.width; spacing: 5; visible: p.cfg.recent.length > 0; topPadding: 10
            Say { width: implicitWidth + 6; height: 30; verticalAlignment: Text.AlignVCenter; text: "Found by itself:" }
            Repeater { model: p.cfg.recent; Chip { text: "+  " + modelData; onClicked: p.g.add(modelData) } } } }
    Section { id: pairs; objectName: "pairs"; title: "Key pairs"; note: "Also called SOCD. When both keys of a pair are held, left and right for example, the keyboard decides what the PC sees. A key can switch it: Keymap, category OpenZoom."
        Bar { visible: kbd.connected && !kbd.socdAvailable; width: parent.width; text: "This keyboard firmware has no key pairs. Update it on the Updates page." }
        Column { width: parent.width; enabled: kbd.connected && kbd.socdAvailable
            SettingToggle { objectName: "socdOn"; text: "Use key pairs"; checked: p.sd.enabled; onToggled: (v) => { var none = p.sd.pairs.every(function (q) { return q[0] === "(none)" && q[1] === "(none)" }); kbd.socdEdit(v, p.sd.mode, v && none ? [["A", "D"], ["W", "S"], ["(none)", "(none)"], ["(none)", "(none)"]] : p.sd.pairs) } }
            SetRow { text: "When both are held"; Dropdown { width: 230; model: kbd.socdModes; current: p.sd.mode; onPicked: (v) => kbd.socdEdit(p.sd.enabled, v, p.sd.pairs) } }
            Repeater { model: kbd.socdPairCount
                SetRow { id: pr; property int pi: index; text: "Pair " + (index + 1); line: true
                    Dropdown { width: 110; model: kbd.socdKeys; popupHeight: 300; current: p.sd.pairs[pr.pi] ? p.sd.pairs[pr.pi][0] : "(none)"; onPicked: (v) => p.setPair(pr.pi, 0, v) }
                    Txt { anchors.verticalCenter: parent.verticalCenter; text: "and"; color: Theme.dim }
                    Dropdown { width: 110; model: kbd.socdKeys; popupHeight: 300; current: p.sd.pairs[pr.pi] ? p.sd.pairs[pr.pi][1] : "(none)"; onPicked: (v) => p.setPair(pr.pi, 1, v) } } } } }
    Section { title: "Smooth steering"; note: "For racing games, by cable only. Holding a key turns the wheel of an Xbox controller little by little. Fn+J switches it by hand."
        Bar { visible: !p.st.ok || !p.st.cable; width: parent.width; text: !kbd.connected || !p.st.cable ? reach.why.steering || "Connect the keyboard first." : "This keyboard firmware has no steering yet. Update it on the Updates page." }
        Column { width: parent.width; enabled: p.st.ok
            SettingToggle { text: "Show the keyboard as an Xbox controller too"; sub: "The keyboard reconnects for a moment"; checked: p.st.pad; onToggled: (v) => p.steer("pad", v) }
            SetRow { text: "Settings for"; Dropdown { width: 220; model: p.st.targets; current: p.st.target; onPicked: (v) => { p.err = ""; p.g.setTarget(v) } } }
            SettingToggle { visible: p.st.target !== p.st.targets[0]; text: "Its own settings"; sub: p.st.own ? "Uses the settings for all games" : ""; checked: !p.st.own; onToggled: (v) => p.g.setOwnSettings(v) }
            SetRow { text: "Try it here"; sub: p.g.testing ? (p.present ? "Hold your driving keys. They do not type during the test." : "The PC does not see the controller yet. If this stays, unplug the cable and plug it in again.") : p.st.pad ? "Moves the bars below with your driving keys." : "Switch the Xbox controller on first."
                MorphButton { text: p.g.testing ? "Stop the test" : "Start the test"; enabled: p.st.pad && p.st.cable; onClicked: { p.present = true; p.g.setTesting(!p.g.testing) } } }
            Column { visible: p.g.testing; width: parent.width; spacing: 6; bottomPadding: 10
                Repeater { model: [["wheel", "Wheel"], ["gas", "Throttle"], ["brake", "Brake"]]
                    Row { spacing: 12; height: 20
                        Say { width: 80; anchors.verticalCenter: parent.verticalCenter; text: modelData[1] }
                        Rectangle { id: bar; anchors.verticalCenter: parent.verticalCenter; width: 360; height: 8; radius: 4; color: Theme.trough
                            property real v: Number(p.g.live[modelData[0]])
                            Rectangle { height: parent.height; radius: 4; color: Theme.accent; x: index === 0 ? Math.min(bar.width / 2, bar.width / 2 * (1 + bar.v)) : 0; width: index === 0 ? Math.abs(bar.v) * bar.width / 2 : bar.v * bar.width }
                            Rectangle { visible: index === 0; x: parent.width / 2 - 1; y: -3; width: 2; height: parent.height + 6; color: Theme.fg } } } }
                Say { text: "Buttons: " + (p.g.live.buttons.length ? p.g.live.buttons.join(", ") : "–") } }
            Txt { visible: p.err !== ""; color: Theme.bad; text: p.err; width: parent.width; wrapMode: Text.WordWrap }
            Fold { title: "Driving keys"
                body: Column { enabled: p.wheelOk
                    Repeater { model: [["left", "Left"], ["right", "Right"], ["gas", "Throttle"], ["brake", "Brake"], ["precise", "Precision", "Held: the wheel only turns to its own smaller angle, slower, and stays there"], ["full", "Full pedal", "Held with throttle or brake: that pedal goes to the floor at once"]]
                        KeyPick { text: modelData[1]; sub: modelData[2] || ""; must: index < 2; value: p.st[modelData[0]]; onPicked: (v) => p.steer(modelData[0], v) } } } }
            Fold { title: "Wheel and pedals"; sub: "How fast and how far"
                body: Column { enabled: p.wheelOk
                    Rectangle { width: Math.min(parent.width, 420); height: 150; radius: Theme.r; color: Theme.panel; border.width: 1; border.color: Theme.border
                        Canvas { anchors.fill: parent; anchors.margins: 12; property var s: p.st; property color line: Theme.accent; property color dim: Theme.dim
                            onSChanged: requestPaint(); onLineChanged: requestPaint(); onDimChanged: requestPaint()
                            onPaint: { var c = getContext("2d"); c.reset(); var k = s.curve / 100, ms = Math.max(s.turn, 1), span = 1000
                                function f(a) { return (1 - k) * a + k * a * a }
                                function draw(top, rate, col) { c.strokeStyle = col; c.lineWidth = 2; c.beginPath()
                                    for (var x = 0; x <= width; x++) { var a = Math.min(1, x / width * span / ms * rate), y = Math.min(f(a), top / 100) * (1 - s.skip / 100) + (x ? s.skip / 100 : 0)
                                        if (x) c.lineTo(x, height - 1 - y * (height - 2)); else c.moveTo(x, height - 1 - y * (height - 2)) }
                                    c.stroke() }
                                draw(Math.min(s.max, s.precise_max), s.precise_max / 100, dim); draw(s.max, 1, line) } } }
                    Say { topPadding: 4; bottomPadding: 6; text: "The wheel during one second of holding a key; the grey line is with the precision key." }
                    Repeater { model: [["turn", "Middle to full lock", 50, 1000, " ms"], ["curve", "Gentle start", 0, 100, " %"], ["back", "Back to the middle", 20, 1000, " ms"], ["catch", "Catching a slide, to the middle", 20, 500, " ms"],
                            ["max", "Largest angle", 10, 100, " %"], ["precise_max", "Angle with the precision key", 10, 100, " %"], ["pedal", "Pedal to the floor", 10, 1000, " ms"], ["skip", "Skip the wheel's dead zone", 0, 50, " %"], ["skip_pedal", "Skip the pedals' dead zone", 0, 50, " %"]]
                        LabeledSlider { label: modelData[1]; from: modelData[2]; to: modelData[3]; unit: modelData[4]; line: true; value: p.st[modelData[0]]; onMoved: (v) => p.steer(modelData[0], v) } } } }
            Fold { title: "High speed"; sub: p.g.speedText !== "" ? p.g.speedText : "Turn less the faster you drive"
                body: Column { enabled: p.wheelOk
                    SettingToggle { text: "Turn less at high speed"; sub: "Only while this app runs, in games that share their speed"; checked: p.st.speed; onToggled: (v) => p.steer("speed", v) }
                    LabeledSlider { enabled: p.st.speed; label: "Largest angle at 200 km/h"; from: 10; to: 100; unit: " %"; value: p.st.fast; onMoved: (v) => p.steer("fast", v) }
                    Say { topPadding: 6; text: "Assetto Corsa, Competizione and EVO: nothing to set up. Forza (Data Out), BeamNG.drive and Live for Speed (OutGauge), DiRT Rally 2.0 (UDP, extradata 3): switch it on in the game, address 127.0.0.1, port 20777." } } }
            Fold { title: "Controller buttons"
                body: Column { enabled: p.wheelOk; Repeater { model: p.st.buttons; KeyPick { text: modelData[0]; value: modelData[1]; onPicked: (v) => p.steer("button:" + index, v) } } } } } }
}
