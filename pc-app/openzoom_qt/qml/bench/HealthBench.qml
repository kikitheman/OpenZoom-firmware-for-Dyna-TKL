import QtQuick

// Which switches wear out and which keys are used most, on the keyboard itself.
Pad {
    id: p
    need: "health"
    pick: true
    property var sm: services.smart
    property var st: sm.state()
    property var o: sm.overview()
    property var keys: sm.keys()
    property bool use: false                    // colour by use instead of by condition
    readonly property bool can: p.st.ok && p.st.cable
    // the counts of the keyboard's own keys, by the number of the key on the picture
    readonly property var byKey: { var t = {}; keys.forEach(function (k) { if (!k.knob) { var i = board.byCell(k.cells[0]); if (i >= 0) t[i] = k } }); return t }
    readonly property var one: sel >= 0 ? byKey[sel] || null : null
    Connections { target: p.sm; function onChanged() { p.st = p.sm.state() } function onHealthChanged() { p.o = p.sm.overview(); p.keys = p.sm.keys() } }
    Connections { target: kbd; function onDataChanged() { p.keys = p.sm.keys(); p.o = p.sm.overview() } }
    Component.onCompleted: sm.refresh()
    Timer { interval: 60000; running: p.visible && kbd.connected; repeat: true; onTriggered: p.sm.refresh() }
    onPicked: (i) => sel = sel === i ? -1 : i
    over: ({effect: 0})
    tint: { var t = {}; if (!o.read) return t
        for (var i in byKey) { var k = byKey[i]
            if (use) { var c = Ui.mix(Ui.light ? Qt.color("#f2f3f1") : Qt.color("#2f3336"), Ui.accent, k.presses ? 0.08 + 0.92 * k.part : 0); t[i] = {c: c, ink: Ui.shine(c) > 0.3 ? "#14201c" : "#f4f6f5"} }
            else if (k.state === "worn") t[i] = {line: Ui.bad, mark: "!", c: Ui.light ? "#f6d5d1" : "#6b2a25", ink: Ui.light ? "#5a130d" : "#ffe3e0"}
            else if (k.state === "watch") t[i] = {line: Ui.warn, mark: "?", c: Ui.light ? "#f5e3c3" : "#5c4420", ink: Ui.light ? "#4a2f06" : "#ffeccb"}
            else if (k.state !== "good") t[i] = {c: Ui.light ? "#cfd3d2" : "#26292b", ink: Ui.light ? "#4b5356" : "#a5adaf"} }
        return t }

    Notice { visible: p.st.note !== "" && kbd.connected; text: p.st.note }
    Two { share: 0.46
        a: [Column { width: parent.width; bottomPadding: 22; spacing: 3
                Tx { width: parent.width; elide: Text.ElideRight; font.pixelSize: Ui.head; font.weight: Font.DemiBold; color: p.o.worn.length ? Ui.bad : p.o.watch.length ? Ui.warn : Ui.ink
                    text: p.one ? p.one.cap || "This key" : !p.o.read ? "No counts read yet" : p.o.worn.length ? "Clean or replace: " + p.o.worn.join(", ") : p.o.watch.length ? "Getting worn: " + p.o.watch.join(", ") : "No worn switches found" }
                Note { text: p.one ? p.one.text : p.use ? "The stronger the colour, the more a key was pressed." : "! is worn, ? is getting worn, a faint key was never pressed." }
                Item { width: 1; height: 5; visible: act.visible }
                Row { id: act; visible: !!p.one; spacing: 8; Hold { objectName: "newSwitch"; enabled: p.can; text: "Hold: new switch in this key"; onConfirmed: p.sm.newSwitch(p.one.cells) } Btn { text: "Close"; onClicked: p.sel = -1 } }
                Note { visible: !p.one; text: "Choose a key above for its counts." } },
            Group { title: "Counting"; note: "The keyboard keeps numbers per key, never what you typed or in which order, and gives out new ones only once a minute. When a switch counts as getting worn is a first guess."
                LineFlip { text: "Count presses and contact bounces"; enabled: p.st.ok; on: p.st.count; onToggled: (v) => p.sm.set("count", v ? 1 : 0) }
                LineFlip { text: "Filter a key by itself once it types double"; sub: "Waits a little before it reports a release; a press is never delayed"; enabled: p.st.ok; on: p.st.filter; onToggled: (v) => p.sm.set("filter", v ? 1 : 0) }
                Line { text: "All counts"; Hold { enabled: p.can; text: "Hold to start again"; onConfirmed: p.sm.newSwitch([]) } } }]
        b: [Item { width: parent.width; height: 44
                Tx { text: "Colour the keys by"; color: Ui.dim } Tabs { objectName: "healthLook"; anchors.right: parent.right; label: "Colour the keys by"; model: ["Condition", "How much used"]; gap: 22; current: p.use ? 1 : 0; onPicked: (i) => p.use = i === 1 } },
            Group { visible: p.o.top.length > 0; title: "Most used"; note: p.o.total + " presses in all"
                Repeater { model: p.o.top
                    Item { width: parent.width; height: 26
                        Tx { width: 92; anchors.verticalCenter: parent.verticalCenter; elide: Text.ElideRight; text: modelData.name }
                        Rectangle { x: 100; anchors.verticalCenter: parent.verticalCenter; height: 6; radius: 3; width: Math.max(4, (parent.width - 180) * modelData.part); color: Ui.accentText }
                        Tx { anchors.right: parent.right; anchors.verticalCenter: parent.verticalCenter; text: modelData.count; color: Ui.dim } } } },
            Group { visible: p.o.read; title: "Never used"; note: "Good places for macros and shortcuts."
                Tx { width: parent.width; wrapMode: Text.WordWrap; lineHeight: 1.2; text: p.o.unused.length ? p.o.unused.join(",  ") : "None: every key was pressed at least once." } }] }
}
