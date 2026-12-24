import QtQuick

Page {
    id: p
    objectName: "advancedPage"
    title: "Advanced keys"
    lead: "Keys that do something else when tapped twice, held, or pressed together."
    need: "advanced"
    property int sec: 0
    property int rev: 0
    property var st: services.smart.state()
    property var taps: services.smart.tapKeys()
    readonly property var section: kbd.extraSections[sec]
    Connections { target: kbd; function onExtrasChanged() { p.rev++ } }
    Connections { target: services.smart; function onChanged() { p.st = services.smart.state() } function onTapChanged() { p.taps = services.smart.tapKeys() } }
    Component.onCompleted: services.smart.refresh()
    Section { wide: true; line: false
        Segmented { model: kbd.extraSections.map(function (s) { return s.title }); current: p.sec; onPicked: (i) => p.sec = i }
        Item { width: 1; height: 10 }
        Say { text: p.section.note + " Write keys by name (A, ENT, F5), with modifiers (Ctrl+Shift+A), Macro 3, TD 0, or a hex code (0x1234). An empty row is off." }
        Txt { visible: !kbd.extrasAvailable && kbd.connected; color: Theme.bad; text: kbd.extrasNote; width: parent.width; wrapMode: Text.WordWrap; topPadding: 6 }
        Item { width: 1; height: 12 }
        Column { id: tab; spacing: 6; width: parent.width
            readonly property real cw: Math.min(190, (width - 32 - 8 * (p.section.cols.length - 1)) / p.section.cols.length)
            Row { spacing: 8; Item { width: 24; height: 1 }
                Repeater { model: p.section.cols; Say { width: tab.cw; text: modelData } } }
            Repeater { model: kbd.extraRowCount
                Row { spacing: 8; property int ri: index
                    Txt { width: 24; anchors.verticalCenter: parent.verticalCenter; text: index; color: Theme.dim }
                    Repeater { model: p.section.cols.length
                        Field { id: ef; objectName: "extra_" + parent.ri + "_" + index; width: tab.cw; enabled: kbd.connected && kbd.extrasAvailable
                            function cell() { return kbd.extraRow(p.section.table, parent.ri)[index] || "" }
                            Component.onCompleted: text = cell()
                            onTextChanged: if (text !== cell()) kbd.setExtra(p.section.table, parent.ri, index, text)
                            Connections { target: p; function onSectionChanged() { ef.text = ef.cell() } function onRevChanged() { if (ef.text !== ef.cell()) ef.text = ef.cell() } } } } } } }
        Item { width: 1; height: 10 }
        LinkText { text: "Read again from the keyboard"; enabled: kbd.connected; onClicked: kbd.extrasLoad() } }
    Section { title: "Two jobs on one key"; note: "Types its letter when tapped, is Ctrl, Shift or a layer while held. Make one on the Keymap page: pick a key, then \"While held\"."
        SettingToggle { text: "Learn how I type"; sub: "Each key learns how long your taps and holds last. In fast typing it is always the letter at once, except for Shift. A Backspace right after counts as a hint that it guessed wrong. Off: a fixed 200 ms."
            enabled: p.st.ok; checked: p.st.tap === 1; onToggled: (v) => services.smart.set("tap", v ? 1 : 0) }
        Column { width: parent.width; visible: p.taps.length > 0; topPadding: 8; spacing: 6
            Row { Repeater { model: ["Key", "Your tap", "Held after", "With another key", "Presses", "Wrong per 1000"]; Say { width: parent.parent.width * [0.2, 0.13, 0.14, 0.2, 0.13, 0.18][index]; text: modelData } } }
            Repeater { model: p.taps
                Row { id: tr; property var t: modelData
                    Repeater { model: [tr.t.name, tr.t.tap + " ms", tr.t.wait + " ms", tr.t.withKey + " ms", tr.t.count, tr.t.wrong]
                        Txt { width: tr.parent.width * [0.2, 0.13, 0.14, 0.2, 0.13, 0.18][index]; text: modelData; elide: Text.ElideRight; font.pixelSize: Theme.fs(13); font.weight: index === 0 ? Font.DemiBold : Font.Normal } } } }
            HoldButton { text: "Forget what it learned"; enabled: kbd.connected; onConfirmed: services.smart.forgetTaps() } }
        Say { visible: p.st.ok && p.taps.length === 0; topPadding: 6; text: "No such key was used yet." } }
}
