import QtQuick

// Says what the keyboard would forget, with one Save and one Undo; also shows the last message for a moment.
Item {
    id: b
    property string said: ""
    property bool ok: true
    readonly property bool waiting: sync.waiting.length > 0
    readonly property bool open: waiting || said !== ""
    height: open ? (Theme.glass ? 74 : 58) : 0
    clip: true
    // Glass: a sheet that floats over the page
    readonly property int gap: Theme.glass ? 16 : 0
    Behavior on height { NumberAnimation { duration: Theme.d(150) } }
    Connections { target: kbd; function onMessage(t, good) { b.said = t; b.ok = good; gone.interval = good ? 3500 : 9000; gone.restart() } }
    Timer { id: gone; onTriggered: b.said = "" }
    Rectangle { visible: !Theme.glass; anchors.fill: parent; color: Theme.panel }
    Rectangle { visible: !Theme.glass; width: parent.width; height: 1; color: Theme.border }
    Raised { visible: Theme.glass; x: 20; width: parent.width - 40; height: 58; radius: Theme.rCard }
    Txt { objectName: "saveText"; x: 36; anchors.verticalCenter: parent.verticalCenter; anchors.verticalCenterOffset: -b.gap / 2; width: parent.width - (b.waiting ? btns.width : 0) - 88; elide: Text.ElideRight; maximumLineCount: 2; wrapMode: Text.WordWrap
        text: b.said !== "" ? b.said : b.waiting ? "Not saved on the keyboard: " + sync.waiting.join(", ") : ""
        color: b.said === "" ? Theme.fg : b.ok ? Theme.good : Theme.bad }
    Row { id: btns; visible: b.waiting; anchors.right: parent.right; anchors.rightMargin: 36; anchors.verticalCenter: parent.verticalCenter; anchors.verticalCenterOffset: -b.gap / 2; spacing: 8
        MorphButton { objectName: "undoAll"; text: "Undo"; onClicked: sync.undo() }
        MorphButton { objectName: "saveAll"; text: "Save to keyboard"; primary: true; onClicked: sync.save() } }
}
