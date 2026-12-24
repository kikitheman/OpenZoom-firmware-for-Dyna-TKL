import QtQuick

// A number field with - and + buttons. The value is kept inside from..to. Edits only ask (edited): the owner sets `value`,
// so the field keeps following it (preset chosen, settings reset); a value it does not take is shown back as it was.
Item {
    id: f
    property int from: 0
    property int to: 100
    property int step: 1
    property int value: 0
    signal edited(int value)
    implicitWidth: 112
    implicitHeight: 34
    opacity: enabled ? 1 : 0.5
    function commit(v) { v = Math.max(from, Math.min(to, Math.round(v))); if (v !== value) edited(v); input.text = String(value) }
    Rectangle { anchors.fill: parent; radius: Theme.r; color: Theme.panel; border.width: 1; border.color: input.activeFocus ? Theme.accent : Theme.border }
    Repeater {
        model: 2
        Item {
            x: index === 0 ? 0 : f.width - 32; width: 32; height: f.height
            Text { anchors.centerIn: parent; text: index === 0 ? "−" : "+"; color: ma.containsMouse ? Theme.fg : Theme.dim; font.pixelSize: Theme.fs(18) }
            MouseArea { id: ma; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor
                onClicked: f.commit(f.value + (index === 0 ? -f.step : f.step)) }
        }
    }
    TextInput { id: input; x: 32; width: parent.width - 64; anchors.verticalCenter: parent.verticalCenter; horizontalAlignment: TextInput.AlignHCenter
        text: String(f.value); color: Theme.fg; font.family: Theme.family; font.pixelSize: Theme.fs(14); selectionColor: Theme.accent; clip: true
        validator: IntValidator { bottom: f.from; top: f.to }
        onEditingFinished: f.commit(parseInt(text === "" ? f.value : text))
        Connections { target: f; function onValueChanged() { input.text = String(f.value) } } }
}
