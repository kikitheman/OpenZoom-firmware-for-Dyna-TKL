import QtQuick

Page {
    id: p
    objectName: "lockPage"
    title: "Key lock"
    lead: "Stop the keys for a cat, for cleaning or after a spill. Hold both Shift keys for one second to unlock."
    property var sm: services.smart
    property var st: sm.state()
    Connections { target: p.sm; function onChanged() { p.st = p.sm.state() } }
    Component.onCompleted: { sm.refresh(); sm.readLock() }
    Timer { interval: 1500; running: p.visible && p.st.ok; repeat: true; triggeredOnStart: true; onTriggered: p.sm.readLock() }
    Item { width: parent.width; height: visible ? nt.height + 16 : 0; visible: p.st.note !== ""; Bar { id: nt; width: parent.width; text: p.st.note } }
    Section { title: "Cat mode"; note: "Locks by itself when a paw lands on the keys."; line: false
        SetRow { text: "How careful"; sub: p.st.cat === 0 ? "Off: the keys never lock by themselves." : "A paw is " + [6, 6, 5, 4][p.st.cat] + " or more keys next to each other, over more than one row, down at the same time."
            Segmented { objectName: "cat"; enabled: p.st.ok; model: ["Off", "Careful", "Normal", "Sensitive"]; current: p.st.cat; onPicked: (i) => p.sm.set("cat", i) } }
        Say { topPadding: 6; text: "The keyboard turns red and both Shift keys glow white. The first few keys can still get through. Never in game mode." } }
    Section { title: "Lock now"; note: "Fn+B does the same on the keyboard."
        SetRow { text: p.sm.locked ? "The keyboard is locked" : "The keyboard is not locked"; sub: reach.why.lock
            MorphButton { text: p.sm.locked ? "Unlock" : "Lock now"; enabled: p.st.ok && p.st.cable; onClicked: p.sm.lock(!p.sm.locked) } } }
}
