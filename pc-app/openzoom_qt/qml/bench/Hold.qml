import QtQuick

// For what cannot be undone: press and keep pressing until it is full.
Btn {
    id: h
    property real part: 0
    signal confirmed()
    bad: true
    Rectangle { parent: h.background; radius: Ui.r; width: parent ? parent.width * h.part : 0; height: parent ? parent.height : 0; color: h.kind === "main" ? Ui.accentInk : h.bad ? Ui.bad : Ui.accentText; opacity: 0.25 }
    onPressedChanged: { run.stop(); run.to = pressed ? 1 : 0; run.duration = pressed ? 900 * (1 - part) : Ui.quickOut; run.start() }
    NumberAnimation { id: run; target: h; property: "part"; onFinished: if (h.part === 1 && h.pressed) { h.confirmed(); h.part = 0 } }
    Accessible.description: "Keep pressing to confirm"
}
