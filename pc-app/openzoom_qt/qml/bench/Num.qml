import QtQuick

// A number that is typed, or stepped with the buttons or the arrow keys. edited(v) asks; the field shows `value`.
Item {
    id: f
    property int from: 0
    property int to: 100
    property int step: 1
    property int value: 0
    property string unit: ""
    property string label: ""
    signal edited(int value)
    implicitWidth: 104 + (unit ? u.width + 8 : 0); implicitHeight: Ui.ctl; opacity: enabled ? 1 : 0.42
    function put(v) { v = Math.max(from, Math.min(to, Math.round(v))); if (v !== value) edited(v); Qt.callLater(function () { if (f) t.text = String(f.value) }) }
    onValueChanged: t.text = String(value)
    Rectangle { width: 104; height: parent.height; radius: Ui.r; color: Ui.field; border.width: t.activeFocus ? 2 : 1; border.color: t.activeFocus ? Ui.accentText : Ui.light && !Ui.glass ? "#a9b0ae" : Ui.groove }
    TextInput { id: t; x: 30; width: 44; height: parent.height; horizontalAlignment: TextInput.AlignHCenter; verticalAlignment: TextInput.AlignVCenter; text: String(f.value); clip: true; selectByMouse: true; activeFocusOnTab: true
        color: Ui.ink; font.family: Ui.family; font.pixelSize: Ui.body; font.features: ({"tnum": 1}); selectionColor: Ui.accent; selectedTextColor: Ui.accentInk
        validator: IntValidator { bottom: Math.min(0, f.from); top: f.to }
        onEditingFinished: f.put(text === "" ? f.value : parseInt(text)); onActiveFocusChanged: if (activeFocus) selectAll(); else if (!acceptableInput) text = String(f.value)      // left empty: the old number
        Keys.onUpPressed: f.put(f.value + f.step); Keys.onDownPressed: f.put(f.value - f.step)
        Accessible.role: Accessible.SpinBox; Accessible.name: f.label + (f.unit ? ", " + f.unit : "") }
    Repeater { model: 2
        Item { x: index * 74; width: 30; height: f.height; readonly property bool can: index ? f.value < f.to : f.value > f.from
            Rectangle { anchors.fill: parent; anchors.margins: 3; radius: Ui.r - 2; color: ma.pressed ? Ui.groove : ma.containsMouse && parent.can ? Ui.hover : "transparent" }
            Ic { anchors.centerIn: parent; s: 14; name: index ? "plus" : "minus"; c: parent.can ? Ui.ink : Ui.groove }
            Timer { id: rep; interval: 70; repeat: true; running: false; onTriggered: f.put(f.value + (index ? f.step : -f.step)) }
            Timer { id: hold; interval: 380; onTriggered: rep.start() }
            MouseArea { id: ma; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor
                onPressed: { t.focus = false; f.put(f.value + (index ? f.step : -f.step)); hold.start() } onReleased: { hold.stop(); rep.stop() } onCanceled: { hold.stop(); rep.stop() } } } }
    Tx { id: u; visible: f.unit !== ""; x: 112; anchors.verticalCenter: parent.verticalCenter; text: f.unit; color: Ui.dim; Accessible.ignored: true }
}
