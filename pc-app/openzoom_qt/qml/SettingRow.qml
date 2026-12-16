import QtQuick

// Rows bound to one app setting by key: kind "check" (switch), "spin" (number), "choice" (segmented) or "text".
Item {
    id: r
    property string key: ""
    property string label: ""
    property string kind: "check"
    property string unit: ""
    property int from: 0
    property int to: 100
    property int step: 1
    property var choices: []
    property var value: backend.get(key)
    implicitHeight: 38
    width: parent ? parent.width : 300
    Connections { target: backend; function onSettingChanged(k) { if (k === r.key) r.value = backend.get(r.key) } }
    Text { id: lab; anchors.verticalCenter: parent.verticalCenter; width: kind === "check" ? parent.width - 64 : Math.max(120, parent.width * 0.4)
        text: label; color: Theme.fg; font.family: Theme.family; font.pixelSize: Theme.fs(14); wrapMode: Text.WordWrap }
    Loader {
        anchors.verticalCenter: parent.verticalCenter
        x: kind === "check" ? parent.width - 50 : lab.width + 8
        sourceComponent: kind === "check" ? chk : kind === "spin" ? spn : seg
    }
    Text { visible: kind === "spin" && unit !== ""; x: lab.width + 8 + 128; anchors.verticalCenter: parent.verticalCenter; text: unit; color: Theme.dim; font.pixelSize: Theme.fs(13) }
    Component { id: chk; Toggle { checked: r.value === true; onToggled: (v) => backend.set(r.key, v) } }
    Component { id: spn; SpinField { from: r.from; to: r.to; step: r.step; value: Number(r.value); onEdited: (v) => backend.set(r.key, v) } }
    Component { id: seg; Segmented { model: r.choices; current: Math.max(0, r.choices.indexOf(r.value)); onPicked: (i) => backend.set(r.key, r.choices[i]) } }
}
