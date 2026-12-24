import QtQuick

// A row bound to one app setting by key: kind "check" (switch), "spin" (number) or "choice" (buttons; `names` = what they say).
SetRow {
    id: r
    property string key: ""
    property string label: ""
    property string kind: "check"
    property string unit: ""
    property int from: 0
    property int to: 100
    property int step: 1
    property var choices: []
    property var names: choices
    property var value: backend.get(key)
    text: label
    Connections { target: backend; function onSettingChanged(k) { if (k === r.key) r.value = backend.get(r.key) } }
    Loader { anchors.verticalCenter: parent.verticalCenter; sourceComponent: r.kind === "check" ? chk : r.kind === "spin" ? spn : seg }
    Txt { visible: r.kind === "spin" && r.unit !== ""; anchors.verticalCenter: parent.verticalCenter; text: r.unit; color: Theme.dim; width: Theme.fs(26) }
    Component { id: chk; Toggle { checked: r.value === true; label: r.label; onToggled: (v) => backend.set(r.key, v) } }
    Component { id: spn; SpinField { from: r.from; to: r.to; step: r.step; value: Number(r.value); onEdited: (v) => backend.set(r.key, v) } }
    Component { id: seg; Segmented { model: r.names; current: Math.max(0, r.choices.indexOf(r.value)); onPicked: (i) => backend.set(r.key, r.choices[i]) } }
}
