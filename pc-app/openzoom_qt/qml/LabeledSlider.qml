import QtQuick

// A row with a slider and its value.
SetRow {
    id: r
    property string label: ""
    property real from: 0
    property real to: 255
    property real value: 0
    property string unit: ""
    property bool percent: false                 // show 0 to 255 as 0 to 100 %
    signal moved(int value)
    text: label
    GradSlider { id: gs; anchors.verticalCenter: parent.verticalCenter; width: Math.max(110, Math.min(220, r.width * 0.36)); from: r.from; to: r.to; value: r.value; label: r.label
        onMoved: (v) => r.moved(Math.round(v)) }
    Txt { anchors.verticalCenter: parent.verticalCenter; width: Theme.fs(54); horizontalAlignment: Text.AlignRight; color: Theme.dim
        text: r.percent ? Math.round(gs.shown * 100 / 255) + " %" : Math.round(gs.shown) + r.unit }
}
