import QtQuick

// The menu: five areas, each with its own colour; the open one shows its pages below it. One mark glides to the page that is shown,
// and an area opens while the other one closes, both in the same time, so nothing jumps.
Item {
    id: m
    property int open: nav.area
    readonly property int headH: 36
    readonly property int rowH: 31
    readonly property int rowGap: 3              // so that the row under the mouse and the mark never touch
    readonly property int gap: 2
    readonly property int time: Theme.d(190)
    readonly property var here: { for (var i = 0; i < nav.areas.length; i++) for (var k = 0; k < nav.areas[i].pages.length; k++) if (nav.areas[i].pages[k].key === nav.page) return [i, k]
        return [0, 0] }
    implicitHeight: list.height
    Connections { target: nav; function onChanged() { m.open = nav.area } }

    // the mark: its place is where the row will be once the areas have settled (only one is open, so the ones above it are closed)
    Rectangle { id: mark; objectName: "navMark"; width: m.width; height: m.rowH; radius: Theme.r
        readonly property bool shown: m.open === m.here[0]
        y: m.here[0] * (m.headH + m.gap) + m.headH + m.here[1] * (m.rowH + m.rowGap)
        color: Theme.areaWash(m.here[0])
        opacity: shown ? 1 : 0
        Behavior on y { enabled: mark.opacity > 0.5; NumberAnimation { duration: m.time; easing.type: Easing.OutCubic } }        // out of sight it goes straight there
        Behavior on color { ColorAnimation { duration: m.time } }
        Behavior on opacity { NumberAnimation { duration: Theme.d(120) } }
        Rectangle { y: 6; width: 3; height: parent.height - 12; radius: 1.5; color: Theme.area(m.here[0])
            Behavior on color { ColorAnimation { duration: m.time } } } }

    Column { id: list; width: m.width; spacing: m.gap
        Repeater { model: nav.areas
            Column { id: a; property int ai: index; property var area: modelData; width: m.width
                Item { width: parent.width; height: m.headH; activeFocusOnTab: true
                    Accessible.role: Accessible.Button; Accessible.name: a.area.name; Accessible.onPressAction: m.open = a.ai
                    Keys.onReturnPressed: m.open = a.ai
                    Keys.onSpacePressed: m.open = a.ai
                    Rectangle { anchors.fill: parent; radius: Theme.r; color: "transparent"; border.width: 2; border.color: Theme.accent; visible: parent.activeFocus }
                    Rectangle { x: 10; anchors.verticalCenter: parent.verticalCenter; width: 10; height: 10; radius: 3; color: Theme.area(a.ai)
                        scale: m.open === a.ai ? 1.15 : 1; Behavior on scale { NumberAnimation { duration: m.time; easing.type: Easing.OutCubic } } }
                    Txt { x: 28; width: parent.width - 30; elide: Text.ElideRight; anchors.verticalCenter: parent.verticalCenter; text: a.area.name; font.weight: Font.DemiBold
                        color: m.open === a.ai ? Theme.area(a.ai) : am.containsMouse ? Theme.fg : Theme.dim
                        Behavior on color { ColorAnimation { duration: Theme.d(120) } } }
                    MouseArea { id: am; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: m.open = a.ai } }
                Item { width: parent.width; height: a.area.pages.length * (m.rowH + m.rowGap) * part; clip: true; visible: part > 0; enabled: m.open === a.ai; opacity: part
                    property real part: m.open === a.ai ? 1 : 0
                    Behavior on part { NumberAnimation { duration: m.time; easing.type: Easing.OutCubic } }
                    Column { width: parent.width; spacing: m.rowGap
                        Repeater { model: a.area.pages
                            Rectangle { objectName: "nav_" + modelData.key; width: a.width; height: m.rowH; radius: Theme.r; activeFocusOnTab: true
                                readonly property bool on: nav.page === modelData.key
                                color: pm.containsMouse && !on ? Theme.soft : Theme.a(Theme.soft, 0)
                                Behavior on color { ColorAnimation { duration: Theme.d(110) } }
                                border.width: activeFocus ? 2 : 0; border.color: Theme.accent
                                Accessible.role: Accessible.Button; Accessible.name: modelData.name; Accessible.onPressAction: nav.go(modelData.key)
                                Keys.onReturnPressed: nav.go(modelData.key)
                                Keys.onSpacePressed: nav.go(modelData.key)
                                Txt { x: 28; width: parent.width - 30; elide: Text.ElideRight; anchors.verticalCenter: parent.verticalCenter; text: modelData.name; font.weight: parent.on ? Font.DemiBold : Font.Normal
                                    color: parent.on || pm.containsMouse ? Theme.fg : Theme.dim
                                    Behavior on color { ColorAnimation { duration: Theme.d(110) } } }
                                MouseArea { id: pm; anchors.fill: parent; anchors.topMargin: -1; anchors.bottomMargin: -2; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: nav.go(modelData.key) } } } } } } } }
}
