import QtQuick

// Games: what changes by itself, steering for racing games, key pairs. The keyboard shows the keys it is about.
Pad {
    id: p
    small: true
    readonly property string part: nav.page === "games" ? nav.part : was
    property string was: ""
    property var g: services.games
    property var cfg: g.state()
    property var opt: g.options()
    property var st: g.steering()
    property var sd: kbd.socdState()
    property string err: ""
    property bool present: true
    property int at2: 0
    readonly property bool on: board.link === "on"
    readonly property bool wheelOk: st.ok && (st.target === st.targets[0] || !st.own)
    Connections { target: p.g
        function onChanged() { p.cfg = p.g.state(); p.st = p.g.steering() }
        function onKeyboardChanged() { p.opt = p.g.options(); p.st = p.g.steering() }
        function onLivePresent(on) { p.present = on } }
    Connections { target: kbd; function onSocdChanged() { p.sd = kbd.socdState() } }
    readonly property bool pairsOpen: nav.page === "games" && nav.part === "pairs"
    onPairsOpenChanged: if (pairsOpen) kbd.socdLoad()       // its key may have switched it on or off meanwhile
    Connections { target: nav; function onChanged() { if (nav.page === "games") p.was = nav.part; if (nav.page !== "games" || nav.part !== "steer") p.g.setTesting(false) } }
    Component.onDestruction: if (services) services.games.setTesting(false)
    function steer(key, v) { err = g.setSteer(key, v); if (err !== "") st = g.steering() }
    function setPair(i, side, v) { var a = JSON.parse(JSON.stringify(sd.pairs)); a[i][side] = v; kbd.socdEdit(sd.enabled, sd.mode, a) }
    tint: { var t = {}, names = []; if (!on) return t
        if (part === "pairs" && sd.enabled) sd.pairs.forEach(function (q) { names = names.concat(q) })
        if (part === "steer" && st.ok) ["left", "right", "gas", "brake", "precise", "full"].forEach(function (k) { names.push(st[k]) })
        board.numbers(names.filter(function (n) { return n && n !== "(none)" })).forEach(function (i) { if (i >= 0) t[i] = {c: Ui.accent, ink: Ui.accentInk} }); return t }
    titled: part === "steer" ? "Steering" : part === "pairs" ? "Key pairs" : "Your games"
    lead: part === "steer" ? "Holding a key turns the wheel of an Xbox controller little by little. By cable only. Fn+J switches it by hand."
        : part === "pairs" ? "When both keys of a pair are held, left and right for example, the keyboard decides what the PC sees. Also called SOCD." : "What changes by itself while a game is in front. Fn+G switches game mode by hand: green flash on, red flash off."
    aside: Component { Item {
        // the wheel during one second of holding a key; while testing: what the PC gets now
        Item { visible: p.part === "steer" && p.st.ok === true && !p.g.testing; width: Math.min(parent.width, 330); height: Math.min(130, parent.height)
            Rectangle { y: parent.height - 18; width: parent.width; height: 1; color: Ui.groove }
            Canvas { width: parent.width; height: parent.height - 18; property var s: p.st; property color line: Ui.accentText; property color faint: Ui.dim
                onSChanged: requestPaint(); onLineChanged: requestPaint(); onFaintChanged: requestPaint()
                onPaint: { var c = getContext("2d"); c.reset(); if (!s.ok) return; var k = s.curve / 100, ms = Math.max(s.turn, 1), span = 1000
                    function f(a) { return (1 - k) * a + k * a * a }
                    function draw(top, rate, col) { c.strokeStyle = col; c.lineWidth = 2; c.beginPath()
                        for (var x = 0; x <= width; x++) { var a = Math.min(1, x / width * span / ms * rate), y = Math.min(f(a), top / 100) * (1 - s.skip / 100) + (x ? s.skip / 100 : 0)
                            if (x) c.lineTo(x, height - 1 - y * (height - 4)); else c.moveTo(x, height - 1 - y * (height - 4)) } c.stroke() }
                    draw(Math.min(s.max, s.precise_max), s.precise_max / 100, faint); draw(s.max, 1, line) } }
            Note { y: parent.height - 15; text: "One second of holding a key. Grey: with the precision key"; elide: Text.ElideRight; wrapMode: Text.NoWrap } }
        Column { visible: p.part === "steer" && p.g.testing; width: Math.min(parent.width, 330); spacing: 10
            Repeater { model: [["wheel", "Wheel"], ["gas", "Throttle"], ["brake", "Brake"]]
                Item { width: parent.width; height: 20; readonly property real v: Number(p.g.live[modelData[0]])
                    Tx { text: modelData[1]; color: Ui.dim; font.pixelSize: Ui.small; anchors.verticalCenter: parent.verticalCenter }
                    Rectangle { id: bar; x: 76; width: parent.width - 76; height: 8; radius: 4; color: Ui.groove; anchors.verticalCenter: parent.verticalCenter
                        Rectangle { height: 8; radius: 4; color: Ui.accentText; x: index === 0 ? Math.min(bar.width / 2, bar.width / 2 * (1 + parent.parent.v)) : 0; width: index === 0 ? Math.abs(parent.parent.v) * bar.width / 2 : parent.parent.v * bar.width }
                        Rectangle { visible: index === 0; x: parent.width / 2 - 1; y: -3; width: 2; height: 14; color: Ui.ink } } } }
            Note { text: "Buttons: " + (p.g.live.buttons.length ? p.g.live.buttons.join(", ") : "none") } } } }

    // ---- what a game changes, and which games
    Leaf { here: p.part === ""
        Two { share: 0.4
            a: Group { title: "Game mode"
                LineFlip { objectName: "autoGame"; text: "On by itself when a game is in front"; sub: p.g.status; on: p.cfg.auto; onToggled: (v) => p.g.setSwitches(v, p.cfg.find) }
                LineFlip { text: "Find games by itself"; sub: "From Windows' own list and the folders of game shops"; enabled: p.cfg.auto; on: p.cfg.find; onToggled: (v) => p.g.setSwitches(p.cfg.auto, v) }
                LineFlip { text: "The Windows key does nothing"; enabled: p.opt.ok === true; on: p.opt.win === true; onToggled: (v) => p.g.setOption("win", v) }
                LineFlip { text: "Combos and tap dance pause"; sub: "Tap dance keys send their single-tap key at once"; enabled: p.opt.ok === true; on: p.opt.plain === true; onToggled: (v) => p.g.setOption("plain", v) }
                LineFlip { text: "The 2.4 GHz link stays awake"; sub: "No delay on the first key after a pause; uses more battery"; enabled: p.opt.ok === true; on: p.opt.awake === true; onToggled: (v) => p.g.setOption("awake", v) } }
            b: Group { title: "Games that need something special"; note: "Counter-Strike 2 removes players from official matches for key pair help, so it is off there unless you change it."
                Item { visible: p.cfg.list.length > 0; width: parent.width; height: 24
                    Repeater { model: [["Game mode", 0.40], ["Key pairs", 0.56], ["Steering", 0.81]]; Tx { x: parent.width * modelData[1]; text: modelData[0]; color: Ui.dim; font.pixelSize: Ui.small } } }
                Repeater { model: p.cfg.list
                    Item { id: gr; width: parent.width; height: 42; property int gi: index
                        Rectangle { width: parent.width; height: 1; color: Ui.hair }
                        Tx { anchors.verticalCenter: parent.verticalCenter; width: parent.width * 0.38; elide: Text.ElideRight; text: modelData.exe }
                        Flip { x: parent.width * 0.40; anchors.verticalCenter: parent.verticalCenter; Accessible.name: "Game mode in " + modelData.exe; checked: modelData.game; onToggled: p.g.setEntry(gr.gi, "game", checked) }
                        Drop { x: parent.width * 0.56 - 8; width: parent.width * 0.23; plain: true; anchors.verticalCenter: parent.verticalCenter; label: "Key pairs in " + modelData.exe; model: p.g.socdNames; current: modelData.socdName; onPicked: (v) => p.g.setEntry(gr.gi, "socd", v) }
                        Flip { x: parent.width * 0.81; anchors.verticalCenter: parent.verticalCenter; Accessible.name: "Steering in " + modelData.exe; checked: modelData.steer; onToggled: p.g.setEntry(gr.gi, "steer", checked) }
                        Btn { anchors.right: parent.right; anchors.verticalCenter: parent.verticalCenter; kind: "text"; text: ""; icon_: "close"; Accessible.name: "Remove " + modelData.exe; onClicked: p.g.remove(gr.gi) } } }
                Rectangle { width: parent.width; height: 1; color: Ui.hair }
                Item { width: 1; height: 10 }
                PickExe { width: Math.min(parent.width, 420); hint: "game, e.g. cs2.exe"; onAdd: (exe) => p.g.add(exe) }
                Flow { width: parent.width; spacing: 6; visible: p.cfg.recent.length > 0; topPadding: 12
                    Tx { height: 33; rightPadding: 6; verticalAlignment: Text.AlignVCenter; text: "Found by itself"; color: Ui.dim; font.pixelSize: Ui.small }
                    Repeater { model: p.cfg.recent; Chip { text: "+  " + modelData; onClicked: p.g.add(modelData) } } } } } }

    // ---- racing games
    Leaf { here: p.part === "steer"
        Column { width: parent ? parent.width : 800; spacing: 0
            Notice { visible: !p.st.ok || !p.st.cable; icon_: !p.on || !p.st.cable ? "plug" : "warn"; c: !p.on || !p.st.cable ? Ui.ink : Ui.warn; text: !p.on || !p.st.cable ? reach.why.steering || "Connect the keyboard first." : "This keyboard firmware has no steering yet. Update it first." }
            Notice { visible: p.err !== ""; c: Ui.bad; text: p.err }
            Two { enabled: p.st.ok === true
                a: Column { width: parent.width
                    LineFlip { objectName: "padOn"; rule: false; text: "Be an Xbox controller too"; sub: "The keyboard reconnects for a moment"; on: p.st.pad === true; onToggled: (v) => p.steer("pad", v) }
                    Line { text: "Try it here"; sub: p.g.testing ? (p.present ? "Hold your driving keys. They do not type during the test." : "The PC does not see the controller yet. If this stays, unplug the cable and plug it in again.") : p.st.pad ? "Your driving keys move the bars above" : "Switch the controller on first"
                        Btn { objectName: "steerTest"; text: p.g.testing ? "Stop" : "Start the test"; enabled: p.st.pad === true && p.st.cable === true; onClicked: { p.present = true; p.g.setTesting(!p.g.testing) } } } }
                b: Column { width: parent.width
                    Line { rule: false; text: "Settings for"; Drop { width: 200; label: "Settings for"; model: p.st.targets; current: p.st.target; onPicked: (v) => { p.err = ""; p.g.setTarget(v) } } }
                    LineFlip { visible: p.st.target !== p.st.targets[0]; text: "Its own settings"; sub: p.st.own ? "Uses the settings for all games" : ""; on: !p.st.own; onToggled: (v) => p.g.setOwnSettings(v) } } }
            Item { width: parent.width; height: 48; Tabs { objectName: "steerParts"; y: 12; label: "Steering settings"; model: ["Wheel and pedals", "Driving keys", "Controller buttons", "High speed"]; gap: 26; current: p.at2; onPicked: (i) => p.at2 = i } }
            Leaf { here: p.at2 === 0
                Two { id: wp; enabled: p.wheelOk
                    component Way: LineSlide { property string key; words: 172; value: Number(p.st[key]) || 0; onMoved: (v) => p.steer(key, v) }
                    a: [Way { key: "turn"; text: "Middle to full lock"; from: 50; to: 1000; unit: " ms" }, Way { key: "curve"; text: "Gentle start"; to: 100; unit: " %" }, Way { key: "back"; text: "Back to the middle"; from: 20; to: 1000; unit: " ms" },
                        Way { key: "catch"; text: "Catching a slide"; from: 20; to: 500; unit: " ms" }, Way { key: "max"; text: "Largest angle"; from: 10; to: 100; unit: " %" }]
                    b: [Way { key: "precise_max"; text: "Angle with precision"; from: 10; to: 100; unit: " %" }, Way { key: "pedal"; text: "Pedal to the floor"; from: 10; to: 1000; unit: " ms" }, Way { key: "skip"; text: "Skip wheel dead zone"; to: 50; unit: " %" }, Way { key: "skip_pedal"; text: "Skip pedal dead zone"; to: 50; unit: " %" }] } }
            Leaf { here: p.at2 === 1
                Two { enabled: p.wheelOk
                    component Which: Line { id: wk; property string key; property bool must: false; Drop { width: 120; label: wk.text; model: wk.must ? kbd.socdKeys.slice(1) : kbd.socdKeys; current: String(p.st[wk.key] || ""); onPicked: (v) => p.steer(wk.key, v) } }
                    a: [Which { key: "left"; text: "Left"; must: true }, Which { key: "right"; text: "Right"; must: true }, Which { key: "gas"; text: "Throttle" }, Which { key: "brake"; text: "Brake" }]
                    b: [Which { key: "precise"; text: "Precision"; sub: "Held: the wheel turns slower, to a smaller angle, and stays there" }, Which { key: "full"; text: "Full pedal"; sub: "Held with throttle or brake: that pedal goes to the floor at once" }] } }
            Leaf { here: p.at2 === 2
                Two { id: bt; enabled: p.wheelOk; readonly property var all: p.st.buttons || []; readonly property int half: Math.ceil(all.length / 2)
                    component One: Line { id: ob; property int n: 0; property var b: ["", ""]; text: b[0]; Drop { width: 120; label: ob.text; model: kbd.socdKeys; current: ob.b[1]; onPicked: (v) => p.steer("button:" + ob.n, v) } }
                    a: Repeater { model: bt.half; One { n: index; b: bt.all[index] || ["", ""] } }
                    b: Repeater { model: bt.all.length - bt.half; One { n: bt.half + index; b: bt.all[bt.half + index] || ["", ""] } } } }
            Leaf { here: p.at2 === 3
                Two { enabled: p.wheelOk
                    a: [LineFlip { rule: false; text: "Turn less at high speed"; sub: "Only while this app runs, in games that share their speed"; on: p.st.speed === true; onToggled: (v) => p.steer("speed", v) },
                        LineSlide { rule: true; words: 190; enabled: p.wheelOk && p.st.speed === true; text: "Largest angle at 200 km/h"; from: 10; to: 100; unit: " %"; value: p.st.fast || 10; onMoved: (v) => p.steer("fast", v) }, Note { visible: text !== ""; text: p.g.speedText }]
                    b: Note { topPadding: 8; text: "Assetto Corsa, Competizione and EVO: nothing to set up.\nForza (Data Out), BeamNG.drive and Live for Speed (OutGauge), DiRT Rally 2.0 (UDP, extradata 3): switch it on in the game, address 127.0.0.1, port 20777." } } } } }

    // ---- both keys held
    Leaf { here: p.part === "pairs"
        Column { width: parent ? parent.width : 800
            Notice { visible: p.on && !kbd.socdAvailable; text: "This keyboard firmware has no key pairs. Update it first." }
            Notice { visible: !p.on; icon_: "plug"; c: Ui.ink; text: board.linkSays.text }
            Two { enabled: p.on && kbd.socdAvailable
                a: Column { width: parent.width
                    LineFlip { objectName: "socdOn"; rule: false; text: "Use key pairs"; on: p.sd.enabled; onToggled: (v) => { var none = p.sd.pairs.every(function (q) { return q[0] === "(none)" && q[1] === "(none)" }); kbd.socdEdit(v, p.sd.mode, v && none ? [["A", "D"], ["W", "S"], ["(none)", "(none)"], ["(none)", "(none)"]] : p.sd.pairs) } }
                    Line { text: "When both are held"; Drop { width: 220; label: "When both are held"; model: kbd.socdModes; current: p.sd.mode; onPicked: (v) => kbd.socdEdit(p.sd.enabled, v, p.sd.pairs) } }
                    Note { topPadding: 8; text: "A key can switch it too: Keymap, group OpenZoom." } }
                b: Repeater { model: kbd.socdPairCount
                    Line { id: pr; property int pi: index; rule: index > 0; text: "Pair " + (index + 1)
                        Drop { width: 108; label: pr.text + ", first key"; model: kbd.socdKeys; current: p.sd.pairs[pr.pi] ? p.sd.pairs[pr.pi][0] : "(none)"; onPicked: (v) => p.setPair(pr.pi, 0, v) }
                        Tx { anchors.verticalCenter: parent.verticalCenter; text: "and"; color: Ui.dim }
                        Drop { width: 108; label: pr.text + ", second key"; model: kbd.socdKeys; current: p.sd.pairs[pr.pi] ? p.sd.pairs[pr.pi][1] : "(none)"; onPicked: (v) => p.setPair(pr.pi, 1, v) } } } } } }
}
