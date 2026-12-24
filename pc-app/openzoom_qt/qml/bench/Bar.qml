import QtQuick
import QtQuick.Templates as C

// The scroll bar: a thin line that gets wider under the pointer.
C.ScrollBar {
    id: s
    implicitWidth: 12; minimumSize: 0.08; policy: C.ScrollBar.AlwaysOn; visible: size > 0 && size < 0.995
    contentItem: Item { implicitWidth: 12
        Rectangle { anchors.right: parent.right; anchors.rightMargin: 2; height: parent.height; width: s.hovered || s.pressed ? 7 : 4; radius: width / 2; color: s.pressed ? Ui.dim : Ui.groove
            Behavior on width { NumberAnimation { duration: Ui.press } } } }
}
