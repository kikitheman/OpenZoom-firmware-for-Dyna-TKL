import QtQuick

// The one next step of a page when it takes a while: it fills from left to right while the work goes on.
Btn {
    id: s
    property real part: -1
    kind: "main"
    Rectangle { parent: s.background; visible: s.part >= 0; radius: Ui.r; width: parent ? parent.width * Math.max(0.04, s.part) : 0; height: parent ? parent.height - 2 : 0; color: Ui.accentInk; opacity: 0.22
        Behavior on width { NumberAnimation { duration: Ui.quick } } }
    Accessible.description: part >= 0 ? Math.round(part * 100) + " percent" : ""
}
