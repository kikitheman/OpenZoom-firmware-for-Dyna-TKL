import QtQuick

// Rises from the bottom when the keyboard would forget something (one Save, one Undo) or when there is something to say.
Item {
    id: f
    property string said: ""
    property bool ok: true
    readonly property bool waits: sync.waiting.length > 0
    readonly property bool open: waits || said !== ""
    property string shown: ""
    readonly property string text: said !== "" ? said : waits ? "Not saved on the keyboard yet: " + sync.waiting.join(", ") : ""
    onTextChanged: if (text !== "") shown = text
    width: Math.min(parent.width - 48, 920); height: 58; anchors.horizontalCenter: parent.horizontalCenter
    y: parent.height - (open ? 74 : -20); visible: y < parent.height
    Behavior on y { NumberAnimation { duration: f.open ? Ui.d(240) : Ui.quickOut; easing.type: f.open ? Easing.OutCubic : Easing.InQuad } }
    // what a key does is told next to the key itself
    Connections { target: kbd; function onMessage(t, good) { if (/^(Applied to keyboard|Not applied)/.test(t)) return; f.ok = good; f.said = t; gone.interval = good ? 3500 : 9000; gone.restart() } }
    Timer { id: gone; onTriggered: f.said = "" }
    Slab { anchors.fill: parent; radius: 13 }
    Ic { id: mark; visible: f.said !== ""; x: 20; anchors.verticalCenter: parent.verticalCenter; name: f.ok ? "check" : "warn"; c: f.ok ? Ui.good : Ui.bad }
    Lamp { visible: f.said === ""; x: 21; anchors.verticalCenter: parent.verticalCenter; fill: 0; s: 9 }
    Tx { objectName: "footText"; x: 46; width: parent.width - 60 - (btns.visible ? btns.width + 16 : 0); anchors.verticalCenter: parent.verticalCenter; text: f.shown; wrapMode: Text.WordWrap; maximumLineCount: 2; elide: Text.ElideRight; lineHeight: 0.95; color: f.said === "" ? Ui.ink : f.ok ? Ui.ink : Ui.bad }
    Row { id: btns; visible: f.waits; anchors.right: parent.right; anchors.rightMargin: 12; anchors.verticalCenter: parent.verticalCenter; spacing: 8
        Btn { objectName: "undoAll"; text: "Undo"; onClicked: sync.undo() }
        Btn { objectName: "saveAll"; text: "Save to keyboard"; kind: "main"; onClicked: sync.save() } }
}
