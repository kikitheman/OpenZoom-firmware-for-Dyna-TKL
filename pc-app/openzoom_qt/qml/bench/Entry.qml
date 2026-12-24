import QtQuick
import QtQuick.Templates as C

// A line to type in.
C.TextField {
    id: t
    property string icon_: ""
    property bool wrong: false
    property bool clear: false                  // a cross that empties it
    property string show: ""
    implicitHeight: Ui.ctl; implicitWidth: 200
    leftPadding: icon_ ? 33 : 12; rightPadding: clear && text ? 32 : 12; verticalAlignment: TextInput.AlignVCenter
    font.family: Ui.family; font.pixelSize: Ui.body; font.features: ({"tnum": 1})
    color: Ui.ink; selectionColor: Ui.accent; selectedTextColor: Ui.accentInk; placeholderTextColor: Ui.dim
    opacity: enabled ? 1 : 0.42; selectByMouse: true; hoverEnabled: true
    readonly property bool live: activeFocus || show === "focus"
    background: Rectangle { radius: Ui.r; color: Ui.field; border.width: t.live || t.wrong ? 2 : 1; border.color: t.wrong ? Ui.bad : t.live ? Ui.accentText : t.hovered || t.show === "hover" ? Ui.dim : Ui.light && !Ui.glass ? "#a9b0ae" : Ui.groove
        Behavior on border.color { ColorAnimation { duration: Ui.press } } }
    Tx { visible: t.text === "" && t.preeditText === ""; x: t.leftPadding; anchors.verticalCenter: parent.verticalCenter; text: t.placeholderText; color: Ui.dim; Accessible.ignored: true }
    Ic { visible: t.icon_ !== ""; name: t.icon_; x: 11; anchors.verticalCenter: parent.verticalCenter; c: Ui.dim }
    Ic { visible: t.clear && t.text !== ""; name: "close"; s: 14; anchors.right: parent.right; anchors.rightMargin: 10; anchors.verticalCenter: parent.verticalCenter; c: Ui.dim
        TapHandler { onTapped: { t.clear_() } } HoverHandler { cursorShape: Qt.PointingHandCursor } }
    function clear_() { t.text = ""; t.forceActiveFocus() }
    Accessible.name: placeholderText
}
