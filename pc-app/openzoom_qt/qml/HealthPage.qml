import QtQuick

Page {
    id: p
    objectName: "healthPage"
    title: "Switch health"
    lead: "Which switches wear out, and which keys you use most."
    need: "health"
    property var sm: services.smart
    property var st: sm.state()
    property var o: sm.overview()
    property var keys: sm.keys()
    property int sel: -1
    property bool use: false                    // colour by use instead of by condition
    Connections { target: p.sm; function onChanged() { p.st = p.sm.state() } function onHealthChanged() { p.o = p.sm.overview(); p.keys = p.sm.keys() } }
    Connections { target: kbd; function onDataChanged() { p.keys = p.sm.keys(); p.o = p.sm.overview() } }
    Component.onCompleted: sm.refresh()
    Timer { interval: 60000; running: p.visible; repeat: true; onTriggered: p.sm.refresh() }
    function mix(a, b, t) { return Qt.rgba(a.r + (b.r - a.r) * t, a.g + (b.g - a.g) * t, a.b + (b.b - a.b) * t, 1) }
    function look(k) {
        if (use) { var c = k.presses ? mix(Theme.solid, Theme.accent, 0.1 + 0.8 * k.part) : Theme.solid; return {fill: c, ink: c.r * 0.3 + c.g * 0.6 + c.b * 0.1 > 0.5 ? "#101418" : "#f4f6f8"} }
        return k.state === "worn" ? {line: Theme.bad, thick: true, mark: "!"} : k.state === "watch" ? {line: Theme.warn, thick: true, mark: "?"} : k.state === "good" ? {} : {ink: Theme.dim, fill: Theme.panel}
    }
    Item { width: parent.width; height: visible ? nt.height + 14 : 0; visible: p.st.note !== "" && kbd.connected; Bar { id: nt; width: parent.width; text: p.st.note } }
    Item { width: parent.width; height: 46
        Txt { anchors.verticalCenter: parent.verticalCenter; width: parent.width - how.width - 16; elide: Text.ElideRight; font.weight: Font.DemiBold; color: p.o.worn.length ? Theme.bad : p.o.watch.length ? Theme.warn : Theme.fg
            text: !p.o.read ? "No counts read yet" : p.o.worn.length ? "!  Clean or replace: " + p.o.worn.join(", ") : p.o.watch.length ? "?  Getting worn: " + p.o.watch.join(", ") : "No worn switches found" }
        Segmented { id: how; anchors.right: parent.right; model: ["Condition", "How much used"]; current: p.use ? 1 : 0; onPicked: (i) => p.use = i === 1 } }
    KeyboardView { objectName: "healthView"; width: Math.min(parent.width, 980); height: implicitHeight; keys: p.keys; sel: p.sel; look: p.look; onPicked: (i) => p.sel = p.sel === i ? -1 : i }
    Say { topPadding: 8; text: p.use ? "Darker or stronger colour: pressed more often." : "Red with ! is worn, amber with ? is getting worn, a faint key was never pressed." }
    Item { width: 1; height: 14 }
    Section { title: "This key"
        SetRow { text: p.sel >= 0 && p.keys[p.sel] ? p.keys[p.sel].text : "Click a key to see its counts."; HoldButton { visible: p.sel >= 0; enabled: p.st.ok && p.st.cable; text: "New switch in this key"; onConfirmed: p.sm.newSwitch(p.keys[p.sel].cells) } } }
    Section { visible: p.o.top.length > 0; title: "Most used"; note: p.o.total + " presses in all"
        Repeater { model: p.o.top
            Item { width: parent.width; height: 26
                Txt { width: 90; anchors.verticalCenter: parent.verticalCenter; elide: Text.ElideRight; text: modelData.name }
                Rectangle { x: 100; anchors.verticalCenter: parent.verticalCenter; height: 8; radius: 2; width: Math.max(4, (parent.width - 190) * modelData.part); color: Theme.accent }
                Txt { anchors.right: parent.right; anchors.verticalCenter: parent.verticalCenter; text: modelData.count; color: Theme.dim } } } }
    Section { visible: p.o.read; title: "Never used"; note: "Good places for macros and shortcuts."
        Txt { width: parent.width; topPadding: 10; wrapMode: Text.WordWrap; text: p.o.unused.length ? p.o.unused.join(",  ") : "None: every key was pressed at least once." } }
    Section { title: "Counting"; note: "The keyboard keeps numbers per key, never what you typed or in which order, and gives out new ones only once a minute. When a switch counts as getting worn is a first guess."
        SettingToggle { text: "Count presses and contact bounces"; enabled: p.st.ok; checked: p.st.count; onToggled: (v) => p.sm.set("count", v ? 1 : 0) }
        SettingToggle { text: "Filter a key by itself once it types double"; sub: "Waits a little before it reports a release; a press is never delayed"; enabled: p.st.ok; checked: p.st.filter; onToggled: (v) => p.sm.set("filter", v ? 1 : 0) }
        SetRow { text: "Start all counts again"; HoldButton { enabled: p.st.ok && p.st.cable; text: "Start again"; onConfirmed: p.sm.newSwitch([]) } } }
}
