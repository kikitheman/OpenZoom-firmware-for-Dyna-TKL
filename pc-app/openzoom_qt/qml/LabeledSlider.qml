import QtQuick

// label + gradient slider + number, for 0..255 style values
Row {
    id: r
    property string label: ""
    property real from: 0
    property real to: 255
    property real value: 0
    property int labelWidth: 120
    signal moved(int value)
    spacing: 12
    height: 36
    Text { anchors.verticalCenter: parent.verticalCenter; width: r.labelWidth; text: r.label; color: Theme.fg; font.family: Theme.family; font.pixelSize: Theme.fs(14) }
    GradSlider { id: gs; anchors.verticalCenter: parent.verticalCenter; width: Math.max(120, Math.min(300, r.parent ? r.parent.width - r.labelWidth - 90 : 240)); from: r.from; to: r.to; value: r.value
        onMoved: (v) => r.moved(Math.round(v)) }
    Text { anchors.verticalCenter: parent.verticalCenter; width: 36; text: Math.round(gs.shown); color: Theme.dim; font.pixelSize: Theme.fs(13) }
}
