import QtQuick
import QtQuick.Window
import "../openzoom_qt/qml/bench"

// Development only: the hand on the stand-in keyboard, and the page with every control in every state.
Window {
    id: w
    width: 300; height: 250; visible: true; title: "Stand-in keyboard"; color: Ui.bench0; flags: Qt.Tool
    component Line: Item { property alias text: t.text; default property alias more: r.data; width: 268; height: 40
        Tx { id: t; anchors.verticalCenter: parent.verticalCenter } Row { id: r; anchors.right: parent.right; anchors.verticalCenter: parent.verticalCenter; spacing: 8 } }
    Column { x: 16; y: 10
        Line { text: "Plugged in"; Flip { checked: pretend.now.plugged; onToggled: pretend.set("plugged", checked) } }
        Line { text: "Refuses everything"; Flip { checked: pretend.now.refuse; onToggled: pretend.set("refuse", checked) } }
        Line { text: "Answers after"; Drop { width: 110; model: ["at once", "300 ms", "2000 ms"]; current: pretend.now.delay ? pretend.now.delay + " ms" : "at once"; onPicked: (v) => pretend.set("delay", parseInt(v) || 0) } }
        Line { text: "Look"; Drop { width: 130; model: ["light", "dark"]; current: backend.light ? "light" : "dark"; onPicked: (v) => backend.set("theme", v) } }
        Line { text: "Glass"; Flip { checked: backend.glass; onToggled: backend.set("style", checked ? "glass" : "flat") } }
        Btn { text: "Every control"; onClicked: g.active = true } }
    Loader { id: g; active: false; sourceComponent: Window { width: 1120; height: 860; visible: true; title: "Every control in every state"; onClosing: g.active = false; Gallery { anchors.fill: parent } } }
}
