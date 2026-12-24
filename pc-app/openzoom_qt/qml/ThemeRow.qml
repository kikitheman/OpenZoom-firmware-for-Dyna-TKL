import QtQuick

// A row bound to one option of the screen theme (themeModel): kind "check", "spin", "pick" (list over `choices`, value = index),
// "text" or "colour" (swatch plus hex field).
SetRow {
    id: r
    property string key: ""
    property string label: ""
    property string kind: "check"
    property int from: 0
    property int to: 100
    property var choices: []
    property var value: themeModel.get(key)
    text: label
    Connections { target: themeModel; function onOptionsChanged() { r.value = themeModel.get(r.key) } }
    Loader { anchors.verticalCenter: parent.verticalCenter; sourceComponent: ({check: chk, spin: spn, pick: pck, text: txt, colour: col})[r.kind] }
    Component { id: chk; Toggle { checked: r.value === true; label: r.label; onToggled: (v) => themeModel.set(r.key, v) } }
    Component { id: spn; SpinField { from: r.from; to: r.to; value: Number(r.value); onEdited: (v) => themeModel.set(r.key, v) } }
    Component { id: pck; Dropdown { width: Math.max(130, Math.min(220, r.width * 0.5)); model: r.choices
        current: r.choices[Math.max(0, Math.min(r.choices.length - 1, Number(r.value)))]
        onPicked: (v) => themeModel.set(r.key, r.choices.indexOf(v)) } }
    Component { id: txt; Field { id: tf; width: Math.max(130, Math.min(260, r.width * 0.5)); text: String(r.value); onTextChanged: if (text !== String(r.value)) themeModel.set(r.key, text)
        Connections { target: r; function onValueChanged() { if (tf.text !== String(r.value)) tf.text = String(r.value) } } } }     // typing breaks the binding above
    Component { id: col; Row { spacing: 8
        Rectangle { width: 34; height: 34; radius: Theme.r; color: String(r.value); border.color: Theme.border }
        Field { id: cf; width: 96; text: String(r.value); onTextChanged: if (/^#[0-9a-fA-F]{6}$/.test(text) && text.toLowerCase() !== String(r.value).toLowerCase()) themeModel.set(r.key, text)
            Connections { target: r; function onValueChanged() { if (cf.text.toLowerCase() !== String(r.value).toLowerCase()) cf.text = String(r.value) } } } } }
}
