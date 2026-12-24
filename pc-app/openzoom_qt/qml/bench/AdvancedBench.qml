import QtQuick

// Keys that do something else when tapped twice, held, or pressed together.
Pad {
    id: p
    need: "advanced"
    property int rev: 0
    property var st: services.smart.state()
    property var taps: services.smart.tapKeys()
    readonly property var secs: kbd.extraSections
    side: secs.map(function (s) { return s.title }).concat(["Tap or hold"])
    readonly property var sec: secs[Math.min(at, secs.length - 1)]
    Connections { target: kbd; function onExtrasChanged() { p.rev++ } }
    Connections { target: services.smart; function onChanged() { p.st = services.smart.state() } function onTapChanged() { p.taps = services.smart.tapKeys() } }
    Component.onCompleted: services.smart.refresh()

    Column { width: parent.width; visible: p.at < p.secs.length; spacing: 6
        Note { text: p.sec.note }
        Notice { visible: !kbd.extrasAvailable && kbd.connected; text: kbd.extrasNote }
        Item { width: 1; height: 2 }
        Column { id: tab; spacing: 5; width: parent.width
            readonly property real cw: Math.min(210, (width - 34 - 8 * (p.sec.cols.length - 1)) / p.sec.cols.length)
            Row { spacing: 8; Item { width: 24; height: 1 } Repeater { model: p.sec.cols; Tx { width: tab.cw; elide: Text.ElideRight; text: modelData; font.pixelSize: Ui.small; color: Ui.dim } } }
            Repeater { model: kbd.extraRowCount
                Row { spacing: 8; property int ri: index
                    Tx { width: 24; anchors.verticalCenter: parent.verticalCenter; text: index; color: Ui.dim }
                    Repeater { model: p.sec.cols.length
                        Entry { id: ef; objectName: "extra_" + parent.ri + "_" + index; width: tab.cw; enabled: kbd.connected && kbd.extrasAvailable; Accessible.name: p.sec.title + " " + parent.ri + ", " + p.sec.cols[index]
                            function cell() { return kbd.extraRow(p.sec.table, parent.ri)[index] || "" }
                            Component.onCompleted: text = cell()
                            onTextEdited: if (text !== cell()) kbd.setExtra(p.sec.table, parent.ri, index, text)
                            Connections { target: p; function onSecChanged() { ef.text = ef.cell() } function onRevChanged() { if (ef.text !== ef.cell()) ef.text = ef.cell() } } } } } } }
        Note { topPadding: 6; text: "Write keys by name (A, ENT, F5), with modifiers (Ctrl+Shift+A), Macro 3, TD 0, or a code (0x1234). An empty row is off." }
        Btn { kind: "text"; text: "Read from the keyboard"; enabled: kbd.connected; onClicked: kbd.extrasLoad() } }

    Column { width: parent.width; visible: p.at >= p.secs.length
        Note { text: "One key, two jobs: it types its letter when tapped and is Ctrl, Shift or a layer while held. Make one under Keymap: choose a key, then \"Hold\"."; bottomPadding: 10 }
        LineFlip { objectName: "learn"; text: "Learn how I type"; sub: "Each key learns how long your taps and holds last. In fast typing it is always the letter at once, except for Shift. A Backspace right after counts as a hint that it guessed wrong. Off: a fixed 200 ms."; enabled: p.st.ok === true; on: p.st.tap === 1; onToggled: (v) => services.smart.set("tap", v ? 1 : 0) }
        Column { width: parent.width; visible: p.taps.length > 0; topPadding: 6
            Row { Repeater { model: ["Key", "Your tap", "Held after", "With another key", "Presses", "Wrong per 1000"]; Tx { width: p.view.width * 0.94 * [0.2, 0.13, 0.14, 0.2, 0.13, 0.18][index]; height: 24; text: modelData; color: Ui.dim; font.pixelSize: Ui.small } } }
            Repeater { model: p.taps
                Row { id: tr; property var t: modelData
                    Repeater { model: [tr.t.name, tr.t.tap + " ms", tr.t.wait + " ms", tr.t.withKey + " ms", tr.t.count, tr.t.wrong]
                        Tx { width: p.view.width * 0.94 * [0.2, 0.13, 0.14, 0.2, 0.13, 0.18][index]; height: 28; text: modelData; elide: Text.ElideRight; font.weight: index === 0 ? Font.DemiBold : Font.Normal } } } }
            Item { width: 1; height: 8 }
            Hold { text: "Hold to forget what it learned"; enabled: kbd.connected; onConfirmed: services.smart.forgetTaps() } }
        Note { visible: p.st.ok === true && p.taps.length === 0; topPadding: 8; text: "No such key was used yet." } }
}
