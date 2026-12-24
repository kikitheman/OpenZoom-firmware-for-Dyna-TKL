import QtQuick

// An effect with its brightness, speed and colour: for the whole keyboard, for a layer, for a program.
Item {
    id: q
    property int effect: 0
    property int val: 0
    property int hue: 0
    property int sat: 0
    property int speed: -1                      // -1: has none of its own
    property alias extra: ex.data               // below the effects
    readonly property bool theme: effect === 12
    property var names: kbd.effects
    Connections { target: kbd; function onDataChanged() { var n = kbd.effects; if (n.length !== q.names.length) q.names = n } }
    Component.onCompleted: names = kbd.effects                  // a copy: the list is asked for again only when it got longer or shorter
    signal put(string key, int v)
    width: parent ? parent.width : 800; implicitHeight: Math.max(le.height, ri.height)
    Column { id: le; width: Math.round((parent.width - 56) * 0.46); spacing: 0
        Tx { text: "Effect"; font.weight: Font.DemiBold; bottomPadding: 7; Accessible.role: Accessible.Heading }
        Tabs { objectName: "effects"; label: "Effect"; column: true; across: 2; gap: 34; rowH: 27; opacity: enabled ? 1 : 0.42; model: q.names.map(function (e) { return e[1] })
            current: q.names.findIndex(function (e) { return e[0] === q.effect }); onPicked: (i) => q.put("effect", q.names[i][0]) }
        Item { width: 1; height: 10 }
        Column { id: ex; width: parent.width } }
    Column { id: ri; x: le.width + 56; width: parent.width - x
        LineSlide { objectName: "brightness"; text: "Brightness"; percent: true; value: q.val; onMoved: (v) => q.put("brightness", v) }
        LineSlide { visible: q.speed >= 0; text: "Speed"; percent: true; enabled: q.enabled && !q.theme; value: Math.max(0, q.speed); onMoved: (v) => q.put("speed", v) }
        Item { width: 1; height: 8 }
        Item { width: parent.width; height: 120; enabled: q.enabled && !q.theme
            Column { width: Math.min(190, parent.width * 0.36); opacity: parent.enabled ? 1 : 0.5
                Tx { text: "Colour" }
                Note { text: "Left to right: colour\nUp to down: strong to white" } }
            Colour { objectName: "colour"; x: Math.min(190, parent.width * 0.36) + 10; width: parent.width - x; height: 116; hue: q.hue; sat: q.sat
                onMoved: (h, s) => { if (h !== q.hue) q.put("hue", h); if (s !== q.sat) q.put("sat", s) } } }
        Note { visible: q.theme; topPadding: 8; text: "Every key is one pixel of the screen's theme. It changes by itself when you send another theme; speed and colour are not used." }
        Note { visible: q.effect === 7 || ((q.effect === 10 || q.effect === 11) && !kbd.audioOn); topPadding: 8
            text: q.effect === 7 ? "The drawing shows an example. On the keyboard each key lights up when you press it." : "The drawing shows an example beat. The keyboard stays dark until the app follows the sound of this PC." } }
}
