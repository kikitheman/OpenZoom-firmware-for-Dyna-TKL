import QtQuick
import QtQuick.Effects

// The page below, blurred, with a thin tint and a bright edge. A bit more than the pane is taken, so the blur has something at its rim.
Item {
    id: g
    property real radius: 12
    readonly property int m: 40
    function place() {
        if (!Theme.scene || width < 1) return
        var o = g.mapToItem(null, 0, 0), q = Qt.rect(o.x - m, o.y - m, width + 2 * m, height + 2 * m)
        if (q !== src.sourceRect) src.sourceRect = q
    }
    Component.onCompleted: place()
    Connections { target: Theme; function onFrame() { g.place() } }       // follows a list that opens, moves or scrolls
    ShaderEffectSource { id: src; anchors.fill: parent; anchors.margins: -g.m; sourceItem: Theme.scene; visible: false
        textureSize: Qt.size(Math.max(1, Math.ceil(width / 2)), Math.max(1, Math.ceil(height / 2))) }
    Item { id: form; anchors.fill: src; visible: false; layer.enabled: true
        Rectangle { anchors.fill: parent; anchors.margins: g.m; radius: g.radius } }
    MultiEffect { anchors.fill: src; source: src; autoPaddingEnabled: false; blurEnabled: true; blur: 1; blurMax: 32; saturation: 0.25
        maskEnabled: true; maskSource: form; maskThresholdMin: 0.5; maskSpreadAtMin: 1 }
    Sheet { anchors.fill: parent; radius: g.radius; color: Theme.light ? "#b3ffffff" : "#8c1a222c" }
}
