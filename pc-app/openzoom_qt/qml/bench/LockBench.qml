import QtQuick

// Stop the keys: for a cat, for cleaning, after a spill. The keyboard shows it as the real one does: red, both Shift keys white.
Pad {
    id: p
    property var sm: services.smart
    property var st: sm.state()
    readonly property var shifts: board.link === "on" ? board.numbers(["LSFT", "RSFT"]) : []
    over: sm.locked && board.link === "on" ? {effect: 1, hue: 0, sat: 255, val: 200, speed: 0, picture: "", loop: 0} : null
    tint: { var t = {}; if (sm.locked) shifts.forEach(function (i) { if (i >= 0) t[i] = {c: "#ffffff", ink: "#20262a"} }); return t }
    Connections { target: p.sm; function onChanged() { p.st = p.sm.state() } }
    Component.onCompleted: { sm.refresh(); sm.readLock() }
    Timer { interval: 1500; running: p.visible && p.st.ok === true; repeat: true; triggeredOnStart: true; onTriggered: p.sm.readLock() }
    Notice { visible: text !== ""; text: board.link !== "on" ? board.linkSays.text : p.st.note || ""; icon_: board.link !== "on" ? "plug" : "warn"; c: board.link !== "on" ? Ui.ink : Ui.warn }
    Two { a: Group { title: p.sm.locked ? "The keyboard is locked" : "Lock the keys"; note: "For cleaning or after a spill. Hold both Shift keys for one second to unlock; Fn+B locks and unlocks too."
            Row { spacing: 16; topPadding: 6
                Btn { objectName: "lockNow"; kind: p.sm.locked ? "main" : ""; text: p.sm.locked ? "Unlock" : "Lock now"; enabled: p.st.ok === true && p.st.cable === true; onClicked: p.sm.lock(!p.sm.locked) }
                Note { width: 230; anchors.verticalCenter: parent.verticalCenter; visible: text !== "" && board.link === "on"; text: reach.why.lock } } }
        b: Group { title: "Cat mode"; note: "Locks by itself when a paw lands on the keys. Never in game mode."
            Tabs { objectName: "cat"; label: "Cat mode"; enabled: p.st.ok === true; opacity: enabled ? 1 : 0.42; model: ["Off", "Careful", "Normal", "Sensitive"]; gap: 24; current: p.st.cat || 0; onPicked: (i) => p.sm.set("cat", i) }
            Note { topPadding: 12; text: !p.st.cat ? "The keys never lock by themselves." : "A paw is " + [6, 6, 5, 4][p.st.cat] + " or more keys next to each other, over more than one row, down at the same time. The keyboard turns red and both Shift keys glow white. The first few keys can still get through." } } }
}
