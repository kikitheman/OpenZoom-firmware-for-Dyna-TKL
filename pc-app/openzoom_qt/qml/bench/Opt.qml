import QtQuick

// A row bound to one setting by its key: of the app (from: "app") or of the screen's theme. kind: check, spin, pick (one of `choices`;
// the theme keeps its number, the app one of `values`), text, colour.
Line {
    id: r
    property string from: "theme"
    readonly property bool app: from === "app"
    property string key: ""
    property string kind: "check"
    property int low: 0
    property int high: 100
    property int step: 1
    property string unit: ""
    property var choices: []
    property var values: choices
    property int wide: 176
    property var value: app ? backend.get(key) : themeModel.get(key)
    function put(v) { if (app) backend.set(key, v); else themeModel.set(key, v); value = app ? backend.get(key) : themeModel.get(key) }
    Connections { target: themeModel; enabled: !r.app; function onOptionsChanged() { r.value = themeModel.get(r.key) } }
    Connections { target: backend; enabled: r.app; function onSettingChanged(k) { if (k === r.key) r.value = backend.get(r.key) } }
    Loader { anchors.verticalCenter: parent.verticalCenter; sourceComponent: ({check: chk, spin: spn, pick: pck, text: txt, colour: col})[r.kind] }
    Component { id: chk; Flip { id: f; checked: r.value === true; Accessible.name: r.text; onToggled: { r.put(checked); Qt.callLater(function () { if (f) f.checked = Qt.binding(function () { return r.value === true }) }) } } }
    Component { id: spn; Num { from: r.low; to: r.high; step: r.step; unit: r.unit; label: r.text; value: Number(r.value); onEdited: (v) => r.put(v) } }
    Component { id: pck; Drop { width: r.wide; model: r.choices; label: r.text; current: r.choices[r.app ? Math.max(0, r.values.indexOf(r.value)) : Math.max(0, Math.min(r.choices.length - 1, Number(r.value)))]; onPicked: (v) => { var i = r.choices.indexOf(v); r.put(r.app ? r.values[i] : i) } } }
    Component { id: txt; Entry { id: tf; width: r.wide; text: String(r.value); Accessible.name: r.text; onTextEdited: r.put(text); Connections { target: r; function onValueChanged() { if (tf.text !== String(r.value)) tf.text = String(r.value) } } } }
    Component { id: col; Dye { colour: String(r.value); label: r.text; onPicked: (c) => r.put(c) } }
}
