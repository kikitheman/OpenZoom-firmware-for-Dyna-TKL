import QtQuick
import QtQuick.Templates as C

// A short hint next to what the pointer rests on: Tip { text: "..."; on: area.containsMouse }
C.ToolTip {
    id: t
    property bool on: false
    delay: 500; visible: on && text !== ""; implicitWidth: contentItem.implicitWidth + 20; implicitHeight: contentItem.implicitHeight + 14; padding: 7; leftPadding: 10; rightPadding: 10; margins: 6
    enter: Transition { NumberAnimation { property: "opacity"; from: 0; to: 1; duration: Ui.quickOut } }
    exit: Transition { NumberAnimation { property: "opacity"; to: 0; duration: Ui.press } }
    background: Rectangle { radius: 6; color: Ui.light ? "#2a2e30" : "#e6eaea" }
    contentItem: Tx { text: t.text; font.pixelSize: Ui.small; color: Ui.light ? "#f3f5f4" : "#1b1f20" }
}
