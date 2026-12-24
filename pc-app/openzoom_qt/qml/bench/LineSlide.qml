import QtQuick

// A setting with a slider and its value. moved: while it is dragged; finished: when it is let go.
Item {
    id: l
    property string text: ""
    property string sub: ""
    property real from: 0
    property real to: 255
    property real value: 0
    property string unit: ""
    property bool percent: false                // 0 to 255 shown as 0 to 100 %
    property bool rule: false
    property int words: Math.min(190, width * 0.36)
    signal moved(int v)
    signal finished(int v)
    width: parent ? parent.width : 300; implicitHeight: Math.max(40, t.height + 12)
    Rectangle { visible: l.rule; width: parent.width; height: 1; color: Ui.hair }
    Column { id: t; width: l.words; anchors.verticalCenter: parent.verticalCenter; opacity: l.enabled ? 1 : 0.5
        Tx { width: parent.width; text: l.text; wrapMode: Text.WordWrap } Note { visible: text !== ""; text: l.sub } }
    Slide { id: s; x: l.words + 10; width: parent.width - x - Ui.fs(62); anchors.verticalCenter: parent.verticalCenter; from: l.from; to: l.to; value: l.value; stepSize: 1; enabled: l.enabled
        Accessible.name: l.text; onMoved: l.moved(Math.round(value)); onFinished: (v) => l.finished(Math.round(v)) }
    Tx { anchors.right: parent.right; anchors.verticalCenter: parent.verticalCenter; color: Ui.dim; opacity: l.enabled ? 1 : 0.5; Accessible.ignored: true
        text: l.percent ? Math.round(s.value * 100 / 255) + " %" : Math.round(s.value) + l.unit }
}
