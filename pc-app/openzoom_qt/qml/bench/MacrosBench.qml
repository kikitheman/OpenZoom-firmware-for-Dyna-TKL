import QtQuick
import QtQuick.Controls.Basic as C

// The macros: which one, what it does, and what else belongs to them. The keyboard shows the keys that play the chosen one.
Pad {
    id: p
    need: "macros"
    property int cur: 0
    property int rev: 0
    property int tab: 0
    property var st: services.smart.state()
    property var on: { rev; return kbd.macroAvailable ? board.carrying(board.macroCode(cur)) : [] }
    tint: { var t = {}; on.forEach(function (x) { if (x.layer === board.layer) t[x.i] = {c: Ui.accent, ink: Ui.accentInk} }); return t }
    readonly property bool can: kbd.macroAvailable && kbd.connected
    Connections { target: kbd; function onMacrosChanged() { if (!ta.activeFocus) ta.text = kbd.macroText(p.cur); p.rev++ } function onEdited() { p.rev++ } }
    Connections { target: board; function onKeysChanged() { p.rev++ } }
    Connections { target: services.smart; function onChanged() { p.st = services.smart.state() } }
    Component.onCompleted: { ta.text = kbd.macroText(cur); kbd.macroRefresh(); services.smart.refresh() }
    onVisibleChanged: if (visible && reach.link === "usb") kbd.macroRefresh()          // Fn+M on the keyboard may have saved one
    function first(i) { var t = kbd.macroText(i).split("\n").filter(function (l) { return l.trim() !== "" && l.trim()[0] !== "#" }); return t.length ? t[0] : "" }
    function choose(i) { ta.focus = false; cur = i; ta.text = kbd.macroText(i) }

    Item { width: parent.width; height: Math.max(236, rig.height)
        Tabs { id: list; objectName: "macros"; label: "Macros"; column: true; across: 2; gap: 40; rowH: 28; current: p.cur; onPicked: (i) => p.choose(i)
            model: { var a = []; for (var i = 0; i < kbd.macroCount; i++) a.push(String(i)); return a }
            marks: { p.rev; var a = []; for (var i = 0; i < kbd.macroCount; i++) a.push(p.first(i) !== ""); return a } }
        Item { id: mid; x: 142; width: Math.round((parent.width - x - 48) * 0.5); height: 236
            Tx { id: tt; objectName: "macroTitle"; text: "Macro " + p.cur; font.weight: Font.DemiBold; Accessible.role: Accessible.Heading }
            Tx { anchors.right: parent.right; width: parent.width - tt.width - 16; horizontalAlignment: Text.AlignRight; elide: Text.ElideRight; color: Ui.dim; font.pixelSize: Ui.small; anchors.baseline: tt.baseline
                text: p.on.length ? "On " + p.on.map(function (x) { return x.says }).join(", ") : "On no key yet" }
            Rectangle { y: 28; width: parent.width; height: 172; radius: Ui.r; color: Ui.field; clip: true; border.width: ta.activeFocus ? 2 : 1; border.color: ta.activeFocus ? Ui.accentText : Ui.light && !Ui.glass ? "#a9b0ae" : Ui.groove; opacity: p.can ? 1 : 0.5
                Flickable { id: tf; anchors.fill: parent; anchors.margins: 4; contentHeight: ta.height; clip: true; boundsBehavior: Flickable.StopAtBounds
                    C.ScrollBar.vertical: Bar {}
                    C.TextArea.flickable: C.TextArea { id: ta; Keys.onTabPressed: nextItemInFocusChain().forceActiveFocus(Qt.TabFocusReason); Keys.onBacktabPressed: nextItemInFocusChain(false).forceActiveFocus(Qt.BacktabFocusReason); objectName: "macroText"; enabled: p.can; color: Ui.ink; font.family: "Consolas"; font.pixelSize: Ui.fs(14); selectionColor: Ui.accent; selectedTextColor: Ui.accentInk
                        placeholderText: "type Hello\ntap ENT"; placeholderTextColor: Ui.dim; background: null; wrapMode: C.TextArea.NoWrap; Accessible.name: "What macro " + p.cur + " does"
                        onTextChanged: if (activeFocus) { kbd.setMacroText(p.cur, text); p.rev++ } } } }
            Row { y: 208; spacing: 18
                Btn { height: 26; kind: "text"; text: "Put it on a key"; icon2: "right"; onClicked: { nav.go("keymap"); board.look("Macro " + p.cur) } }
                Btn { height: 26; kind: "text"; text: "Read from the keyboard"; enabled: reach.why.macros === ""; onClicked: { ta.focus = false; kbd.macroLoad() } } }
            Note { y: 240; text: kbd.macroNote } }
        Column { id: rig; x: mid.x + mid.width + 48; width: parent.width - x
            Tabs { objectName: "macroHelp"; label: "More"; model: ["Words", "Save what you just typed"]; px: Ui.fs(14); gap: 22; current: p.tab; onPicked: (i) => p.tab = i }
            Item { width: 1; height: 6 }
            Leaf { here: p.tab === 0
                Column { width: parent ? parent.width : 300; spacing: 5
                    Repeater { model: [["type Hello", "types the text (plain characters)"], ["tap ENT", "presses a key and lets go: A, ENT, F5"], ["down LSFT", "holds a key down"], ["up LSFT", "lets it go"], ["wait 100", "waits, in milliseconds"],
                            ["blank", "stops for you to type here. Tab goes on, Esc ends"], ["# note", "a note, the keyboard skips it"]]
                        Item { width: parent.width; height: Math.max(20, w.height); Tx { text: modelData[0]; font.family: "Consolas"; font.pixelSize: Ui.small } Note { id: w; x: 96; width: parent.width - 96; text: modelData[1] } } } } }
            Leaf { here: p.tab === 1
                Column { width: parent ? parent.width : 300
                    LineFlip { objectName: "retro"; rule: false; text: "Remember the last keys"; sub: "Fn+M turns up to 64 of them into a macro. They stay in the keyboard, no program can read them, and a pause wipes them. Not right after a password!"; enabled: p.st.ok === true; on: p.st.retro === true; onToggled: (v) => services.smart.set("retro", v ? 1 : 0) }
                    Column { width: parent.width; visible: p.st.retro === true
                        Line { text: "Forget them after a pause of"; Num { label: "Forget them after a pause of"; from: 1; to: 30; unit: "s"; value: p.st.retro_s || 1; onEdited: (v) => services.smart.set("retro_s", v) } }
                        Line { text: "Save it as"; sub: p.st.ok && p.st.retro_slot !== 15 ? "Fn+comma plays macro 15: change that key too" : "Fn+comma plays it"
                            Drop { width: 124; label: "Save it as"; model: { var a = []; for (var i = 0; i < kbd.macroCount; i++) a.push("Macro " + i); return a } current: "Macro " + p.st.retro_slot; onPicked: (v) => services.smart.set("retro_slot", parseInt(v.slice(6))) } }
                        Note { text: "M flashes green when it is saved, red when there was nothing to save or the place holds a macro you made yourself." } }
                    Note { visible: text !== "" && kbd.connected; text: p.st.note || "" } } } } }
}
