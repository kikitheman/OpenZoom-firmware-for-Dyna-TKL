import QtQuick
import QtQuick.Templates as C

// A colour as a small cap; a press opens the picker, which grows out of it. picked("#rrggbb"): about 15 times a second while dragging.
C.AbstractButton {
    id: d
    property string colour: "#000000"
    property string label: "Colour"
    signal picked(string c)
    property real hh: 0
    property real ss: 0
    property real vv: 0
    property bool waits: false
    readonly property string own: hex(Qt.hsva(hh, ss, vv, 1))
    function hex(c) { return ("#" + [c.r, c.g, c.b].map(function (x) { return ("0" + Math.round(x * 255).toString(16)).slice(-2) }).join("")).toLowerCase() }
    function take(c) { var q = Qt.color(c); if (q.hsvHue >= 0) hh = q.hsvHue; ss = q.hsvSaturation; vv = q.hsvValue }
    function say(now) { if (now) { lim.stop(); waits = false; picked(own) } else if (lim.running) waits = true; else { picked(own); lim.start() } }
    Timer { id: lim; interval: 66; onTriggered: if (d.waits) { d.waits = false; d.picked(d.own); start() } }
    implicitWidth: 104; implicitHeight: Ui.ctl; hoverEnabled: true; focusPolicy: Qt.StrongFocus; opacity: enabled ? 1 : 0.42
    Accessible.role: Accessible.Button; Accessible.name: label + ", " + colour
    HoverHandler { cursorShape: Qt.PointingHandCursor }
    onClicked: pop.visible ? pop.close() : pop.open()
    background: Rectangle { radius: Ui.r; color: d.hovered || pop.visible ? Ui.hover : "transparent" }
    contentItem: Item {
        Rectangle { x: 6; width: 24; height: 24; radius: 6; anchors.verticalCenter: parent.verticalCenter; color: d.colour; border.width: 1; border.color: Ui.light ? "#50000000" : "#60ffffff" }
        Tx { x: 38; anchors.verticalCenter: parent.verticalCenter; text: String(d.colour).toUpperCase(); font.pixelSize: Ui.small; color: Ui.dim; Accessible.ignored: true } }
    Ring { on: d.visualFocus && !pop.visible }
    C.Popup { id: pop; closePolicy: C.Popup.CloseOnEscape | C.Popup.CloseOnPressOutsideParent; width: 300; height: contentItem.implicitHeight + 32; padding: 16; y: d.height + 4; x: d.width - width; margins: 8; focus: true; transformOrigin: y < 0 ? C.Popup.BottomRight : C.Popup.TopRight
        onAboutToShow: { d.take(d.colour); hx.text = d.colour }
        onClosed: if (lim.running && d.waits) d.say(true)
        enter: Transition { NumberAnimation { property: "opacity"; from: 0; to: 1; duration: Ui.d(110) } NumberAnimation { property: "scale"; from: 0.9; to: 1; duration: Ui.quick; easing.type: Ui.easeIn } }
        exit: Transition { NumberAnimation { property: "opacity"; to: 0; duration: Ui.d(90) } }
        background: Slab {}
        contentItem: Column { spacing: 12
            Colour { id: cf; width: parent.width; focus: true; hue: Math.min(255, Math.round(d.hh * 256)); sat: Math.round(d.ss * 255); onMoved: (h, s) => { d.hh = h / 256; d.ss = s / 255; if (d.vv < 0.02) d.vv = 1; hx.text = d.own; d.say(false) } onFinished: d.say(true) }
            Slide { width: parent.width; from: 0; to: 1; value: d.vv; bead: d.own; Accessible.name: "Brightness"; onMoved: { d.vv = value; hx.text = d.own; d.say(false) } onFinished: d.say(true)
                strip: Gradient { orientation: Gradient.Horizontal; GradientStop { position: 0; color: "#000000" } GradientStop { position: 1; color: Qt.hsva(d.hh, d.ss, 1, 1) } } }
            Row { spacing: 10
                Rectangle { width: 34; height: 34; radius: Ui.r; color: d.own; border.width: 1; border.color: "#50808080" }
                Entry { id: hx; width: 110; placeholderText: "#rrggbb"; wrong: text !== "" && !/^#?[0-9a-fA-F]{0,6}$/.test(text)
                    onTextEdited: { var m = /^#?([0-9a-fA-F]{6})$/.exec(text.trim()); if (m) { d.take("#" + m[1]); d.picked("#" + m[1].toLowerCase()) } } onAccepted: pop.close() } } } }
}
