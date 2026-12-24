import QtQuick
import QtQuick.Templates as C

// A question over the window.
C.Popup {
    id: q
    property string title: ""
    property string text: ""
    property string yes: "OK"
    property string no: "Cancel"
    property bool bad: false
    signal accepted()
    parent: C.Overlay.overlay; anchors.centerIn: parent; modal: true; focus: true; padding: 24; width: Math.min(420, parent ? parent.width - 48 : 420); height: contentItem.implicitHeight + 48
    enter: Transition { NumberAnimation { property: "opacity"; from: 0; to: 1; duration: Ui.d(120) } NumberAnimation { property: "scale"; from: 0.95; to: 1; duration: Ui.quick; easing.type: Ui.easeIn } }
    exit: Transition { NumberAnimation { property: "opacity"; to: 0; duration: Ui.quickOut } }
    background: Slab { radius: 14 }
    onAboutToShow: Ui.veiled = true
    onAboutToHide: Ui.veiled = false
    C.Overlay.modal: Rectangle { color: Ui.veil; Behavior on opacity { NumberAnimation { duration: Ui.quickOut } } }
    contentItem: Column { spacing: 10
        Tx { width: parent.width; text: q.title; font.pixelSize: Ui.head; font.weight: Font.DemiBold; wrapMode: Text.WordWrap }
        Tx { width: parent.width; text: q.text; color: Ui.dim; wrapMode: Text.WordWrap; lineHeight: 1.15 }
        Item { width: 1; height: 6 }
        Row { anchors.right: parent.right; spacing: 10
            Btn { text: q.no; focus: true; onClicked: q.close() }
            Btn { text: q.yes; kind: q.bad ? "" : "main"; bad: q.bad; onClicked: { q.accepted(); q.close() } } } }
}
