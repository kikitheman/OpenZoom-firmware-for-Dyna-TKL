import QtQuick

// The keyboard at the bottom of the menu: how the app reaches it and its battery. A click opens Connection.
Item {
    id: d
    property var bat: services.battery.summary()
    Connections { target: services.battery; function onChanged() { d.bat = services.battery.summary() } }
    implicitHeight: c.height + 16
    activeFocusOnTab: true
    Accessible.role: Accessible.Button; Accessible.name: "Zoom TKL Dyna, " + reach.name; Accessible.onPressAction: nav.go("connection")
    Keys.onReturnPressed: nav.go("connection")
    Rectangle { width: parent.width; height: 1; color: Theme.border }
    Rectangle { anchors.fill: parent; anchors.topMargin: 5; radius: Theme.r; color: "transparent"; border.width: 2; border.color: Theme.accent; visible: d.activeFocus }
    Column { id: c; x: 10; y: 12; width: parent.width - 16; spacing: 1
        Txt { text: "Zoom TKL Dyna"; font.weight: Font.DemiBold }
        Row { spacing: 7; width: parent.width
            Rectangle { width: 8; height: 8; radius: 4; y: lt.y + (Theme.fs(13) * 1.3 - 8) / 2 + 1; color: reach.link === "none" ? "transparent" : Theme.good; border.width: 1; border.color: reach.link === "none" ? Theme.dim : Theme.good }
            Say { id: lt; width: parent.width - 16; text: kbd.busy && reach.link === "none" ? "Connecting..." : reach.name } }
        Say { visible: reach.link !== "none" && d.bat.percent >= 0; text: "Battery " + d.bat.percent + " %" + (d.bat.charging ? ", charging" : "") } }
    MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: nav.go("connection") }
}
