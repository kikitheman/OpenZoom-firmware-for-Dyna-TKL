import QtQuick
import QtQuick.Controls as C

Page {
    id: p
    objectName: "macrosPage"
    title: "Macros"
    lead: "One key types a text or presses a row of keys. Put a macro on a key on the Keymap page."
    need: "macros"
    property int cur: 0
    property int rev: 0
    property var st: services.smart.state()
    Connections { target: kbd; function onMacrosChanged() { if (!ta.activeFocus) ta.text = kbd.macroText(p.cur); p.rev++ } function onEdited() { p.rev++ } }
    Connections { target: services.smart; function onChanged() { p.st = services.smart.state() } }
    Component.onCompleted: { ta.text = kbd.macroText(cur); kbd.macroRefresh(); services.smart.refresh() }
    onVisibleChanged: if (visible && reach.link === "usb") kbd.macroRefresh()          // Fn+M on the keyboard may have saved one
    function first(i) { var t = kbd.macroText(i).split("\n").filter(function (l) { return l.trim() !== "" && l.trim()[0] !== "#" }); return t.length ? t[0] : "" }
    Section { title: "Macro " + p.cur; note: kbd.macroNote; line: false
        Flow { width: parent.width; spacing: 5
            Repeater { model: kbd.macroCount
                Chip { objectName: "macro" + index; text: { p.rev; return index + (p.first(index) ? "  •" : "") } on: index === p.cur; onClicked: { p.cur = index; ta.text = kbd.macroText(index) } } } }
        Item { width: 1; height: 10 }
        Rectangle { width: parent.width; height: 230; radius: Theme.r; color: Theme.panel; border.width: ta.activeFocus ? 2 : 1; border.color: ta.activeFocus ? Theme.accent : Theme.border; clip: true
            Flickable { anchors.fill: parent; anchors.margins: 8; contentHeight: ta.height; clip: true
                C.TextArea.flickable: C.TextArea { id: ta; objectName: "macroText"; enabled: kbd.macroAvailable && kbd.connected; color: Theme.fg; font.family: "Consolas"; font.pixelSize: Theme.fs(13); selectionColor: Theme.accent; selectedTextColor: Theme.accentFg
                    placeholderText: "type Hello\ntap ENT"; placeholderTextColor: Theme.dim
                    background: null; wrapMode: C.TextArea.NoWrap
                    onTextChanged: if (activeFocus) { kbd.setMacroText(p.cur, text); p.rev++ } }
                C.ScrollBar.vertical: C.ScrollBar { } } }
        Item { width: 1; height: 8 }
        LinkText { text: "Read again from the keyboard"; enabled: reach.why.macros === ""; onClicked: { ta.focus = false; kbd.macroLoad() } }
        Item { width: 1; height: 8 }
        Fold { title: "Words you can use"
            body: Column { width: parent.width
                Repeater { model: [["type Hello", "Types the text. Plain keyboard characters only."], ["tap ENT", "Presses and lets go of a key (A, ENT, F5, LCTL ...)."], ["down LSFT", "Holds a key down."], ["up LSFT", "Lets it go."],
                        ["wait 100", "Waits, in milliseconds."], ["blank", "The macro stops there: type what belongs in it, Tab goes on, Esc ends it. Tab blinks while it waits."], ["# note", "A note for you; the keyboard skips it."]]
                    SetRow { text: modelData[0]; sub: modelData[1] } } } } }
    Section { title: "Save what you just typed"; note: "Fn+M turns the last keys (up to 64) into a macro, Fn+comma types it."
        SettingToggle { objectName: "retro"; text: "Remember the last keys, so that Fn+M can save them"; sub: "They wait in the keyboard's memory only, are wiped after a pause, and no program can read them. Do not press Fn+M right after a password."
            enabled: p.st.ok; checked: p.st.retro; onToggled: (v) => services.smart.set("retro", v ? 1 : 0) }
        SetRow { visible: p.st.retro; text: "Forget the keys after a pause of"; SpinField { from: 1; to: 30; value: p.st.retro_s; onEdited: (v) => services.smart.set("retro_s", v) } Txt { anchors.verticalCenter: parent.verticalCenter; text: "s"; color: Theme.dim } }
        SetRow { visible: p.st.retro; text: "Save it as"; sub: p.st.ok && p.st.retro_slot !== 15 ? "Fn+comma plays macro 15: change that key too." : ""
            Dropdown { width: 140; model: { var a = []; for (var i = 0; i < kbd.macroCount; i++) a.push("Macro " + i); return a }
                current: "Macro " + p.st.retro_slot; onPicked: (v) => services.smart.set("retro_slot", parseInt(v.slice(6))) } }
        Say { visible: p.st.retro; topPadding: 6; text: "M flashes green when it is saved, red when there was nothing to save or the place holds a macro you made yourself." }
        Say { visible: p.st.note !== "" && kbd.connected; text: p.st.note } }
}
