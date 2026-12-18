import QtQuick

// A row bound to one option of the screen theme (themeModel): kind "check", "spin", "pick" (dropdown over `choices`, value = index),
// "text" or "colour" (swatch plus hex field).
Item {
    id: r
    property string key: ""
    property string label: ""
    property string kind: "check"
    property int from: 0
    property int to: 100
    property var choices: []
    property var value: themeModel.get(key)
    implicitHeight: 38
    width: parent ? parent.width : 300
    Connections { target: themeModel; function onOptionsChanged() { r.value = themeModel.get(r.key) } }
    Text { id: lab; anchors.verticalCenter: parent.verticalCenter; width: kind === "check" ? parent.width - 64 : Math.max(110, parent.width * 0.38)
        text: label; color: Theme.fg; font.family: Theme.family; font.pixelSize: Theme.fs(14); wrapMode: Text.WordWrap }
    Loader { anchors.verticalCenter: parent.verticalCenter; x: kind === "check" ? parent.width - 50 : lab.width + 8
        sourceComponent: ({check: chk, spin: spn, pick: pck, text: txt, colour: col})[kind] }
    Component { id: chk; Toggle { id: sw; checked: r.value === true; onToggled: (v) => themeModel.set(r.key, v)
        Connections { target: r; function onValueChanged() { sw.checked = r.value === true } } } }     // a click breaks the binding above
    Component { id: spn; SpinField { from: r.from; to: r.to; value: Number(r.value); onEdited: (v) => themeModel.set(r.key, v) } }
    Component { id: pck; Dropdown { width: Math.max(160, r.width - lab.width - 16); model: r.choices
        current: r.choices[Math.max(0, Math.min(r.choices.length - 1, Number(r.value)))]
        onPicked: (v) => themeModel.set(r.key, r.choices.indexOf(v)) } }
    Component { id: txt; Field { id: tf; width: Math.max(140, r.width - lab.width - 16); text: String(r.value); onTextChanged: if (text !== String(r.value)) themeModel.set(r.key, text)
        Connections { target: r; function onValueChanged() { if (tf.text !== String(r.value)) tf.text = String(r.value) } } } }     // typing breaks the binding above
    Component { id: col; Row { spacing: 8
        Rectangle { width: 36; height: 36; radius: 9; color: String(r.value); border.color: Theme.border }
        Field { id: cf; width: 110; text: String(r.value); onTextChanged: if (/^#[0-9a-fA-F]{6}$/.test(text) && text.toLowerCase() !== String(r.value).toLowerCase()) themeModel.set(r.key, text)
            Connections { target: r; function onValueChanged() { if (cf.text.toLowerCase() !== String(r.value).toLowerCase()) cf.text = String(r.value) } } } } }
}
