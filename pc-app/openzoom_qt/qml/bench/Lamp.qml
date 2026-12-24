import QtQuick

// The diamond of the keyboard's own lamps. Full = yes, empty = no; `fill` between the two = on its way.
Item {
    id: l
    property real s: 7
    property real fill: 1
    property color c: Ui.accentText
    property bool soft: true                    // false: `fill` moves by itself already
    width: s * 1.42; height: s * 1.42
    Rectangle { anchors.centerIn: parent; width: l.s; height: l.s; rotation: 45; radius: 1; antialiasing: true; color: "transparent"; border.width: 1.3; border.color: l.c; opacity: l.fill < 1 ? 0.75 : 0 }
    Rectangle { anchors.centerIn: parent; width: l.s; height: l.s; rotation: 45; radius: 1; antialiasing: true; color: l.c; opacity: l.fill; scale: 0.4 + 0.6 * l.fill
        Behavior on opacity { enabled: l.soft; NumberAnimation { duration: Ui.quickOut } }
        Behavior on scale { enabled: l.soft; NumberAnimation { duration: Ui.quickOut; easing.type: Ui.easeIn } } }
}
