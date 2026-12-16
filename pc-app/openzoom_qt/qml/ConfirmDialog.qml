import QtQuick

// A modal in-window question with a safe default answer (Enter and Esc both choose it) and a riskier second one.
// Call open(); react to accepted() (the risky button) or rejected() (the safe one).
Item {
    id: dlg
    property string title: ""
    property string message: ""
    property string safeText: "Keep writing"
    property string riskText: "Stop and close"
    signal accepted()
    signal rejected()

    function open() { visible = true; safeBtn.forceActiveFocus() }
    function close() { visible = false }
    function _pick(risky) { close(); if (risky) accepted(); else rejected() }

    visible: false
    anchors.fill: parent
    z: 1000
    Accessible.role: Accessible.Dialog
    Accessible.name: title
    Accessible.description: message
    Keys.onEscapePressed: dlg._pick(false)

    Rectangle { anchors.fill: parent; color: "#000000"; opacity: 0.55 }
    MouseArea { anchors.fill: parent; hoverEnabled: true; onClicked: safeBtn.forceActiveFocus() }   // modal: swallow clicks

    component DlgButton: Rectangle {
        id: b
        property string label: ""
        property bool risky: false
        property Item other: null
        width: Math.max(120, lbl.implicitWidth + 36); height: 38; radius: 10
        color: risky ? (ma.pressed ? Qt.darker(Theme.bad, 1.2) : Theme.bad) : (ma.pressed ? Theme.accentLo : Theme.accent)
        border.width: activeFocus ? 2 : 0
        border.color: Theme.fg
        activeFocusOnTab: true
        Accessible.role: Accessible.Button
        Accessible.name: label
        Accessible.onPressAction: dlg._pick(risky)
        Keys.onReturnPressed: dlg._pick(risky)
        Keys.onEnterPressed: dlg._pick(risky)
        Keys.onSpacePressed: dlg._pick(risky)
        Keys.onLeftPressed: if (other) other.forceActiveFocus()
        Keys.onRightPressed: if (other) other.forceActiveFocus()
        Text { id: lbl; anchors.centerIn: parent; text: b.label; font.pixelSize: Theme.fs(14); font.bold: true; color: b.risky ? "#ffffff" : Theme.accentFg }
        MouseArea { id: ma; anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: dlg._pick(b.risky) }
    }

    Rectangle {
        anchors.centerIn: parent
        width: Math.min(460, dlg.width - 48)
        height: col.height + 44
        radius: 14
        color: Theme.panel
        border.color: Theme.border
        border.width: 1
        Column {
            id: col
            x: 22; y: 22; width: parent.width - 44; spacing: 14
            Text { width: parent.width; text: dlg.title; color: Theme.fg; font.pixelSize: Theme.fs(18); font.bold: true; wrapMode: Text.WordWrap }
            Text { width: parent.width; text: dlg.message; color: Theme.dim; font.pixelSize: Theme.fs(13); wrapMode: Text.WordWrap }
            Row {
                spacing: 10
                layoutDirection: Qt.RightToLeft
                anchors.right: parent.right
                DlgButton { id: safeBtn; objectName: "safeBtn"; label: dlg.safeText; other: riskBtn }
                DlgButton { id: riskBtn; objectName: "riskBtn"; label: dlg.riskText; risky: true; other: safeBtn }
            }
        }
    }
}
