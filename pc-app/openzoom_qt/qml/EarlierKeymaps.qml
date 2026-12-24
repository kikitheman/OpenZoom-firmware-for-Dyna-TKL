import QtQuick

// Earlier versions of the keymap, kept on this PC. A click shows what putting one back would change.
Column { id: p
    property int few: 5
    property var sm: services.smart
    property var vers: sm.versions()
    property int open: -1
    property bool all: false
    width: parent ? parent.width : 300
    Connections { target: p.sm; function onHistoryChanged() { p.vers = p.sm.versions(); p.open = -1 } }
    Connections { target: kbd; function onConnectionChanged() { p.vers = p.sm.versions(); p.open = -1 } }
    Say { visible: p.vers.length === 0; text: "None yet. The first one is kept when the keyboard connects." }
    Repeater { model: p.all ? p.vers : p.vers.slice(0, p.few)
        Column { width: p.width
            Item { width: parent.width; height: 40
                Rectangle { visible: index > 0; width: parent.width; height: 1; color: Theme.border }
                Rectangle { anchors.fill: parent; anchors.topMargin: 2; anchors.bottomMargin: 1; radius: Theme.r; color: ma.containsMouse || p.open === index ? Theme.wash : "transparent" }
                Txt { id: w; x: 8; anchors.verticalCenter: parent.verticalCenter; text: modelData.when; font.weight: index === 0 ? Font.DemiBold : Font.Normal }
                Say { anchors.left: w.right; anchors.leftMargin: 14; width: parent.width - x - 8; anchors.verticalCenter: parent.verticalCenter; wrapMode: Text.NoWrap; elide: Text.ElideRight; text: (index === 0 ? "Now.  " : "") + modelData.what }
                MouseArea { id: ma; anchors.fill: parent; hoverEnabled: true; enabled: index > 0; cursorShape: Qt.PointingHandCursor; onClicked: p.open = p.open === index ? -1 : index } }
            Column { visible: p.open === index && index > 0; x: 8; width: parent.width - 16; spacing: 4; topPadding: 6; bottomPadding: 12
                Repeater { model: p.open === index ? p.sm.changesBack(index) : []
                    Txt { width: parent.width; wrapMode: Text.WordWrap; text: modelData; font.pixelSize: Theme.fs(13) } }
                Item { width: 1; height: 4 }
                HoldButton { text: "Put this keymap back"; enabled: kbd.connected; onConfirmed: p.sm.restoreVersion(index) } } } }
    Item { width: 1; height: 10; visible: more.visible }
    LinkText { id: more; visible: p.vers.length > p.few; text: p.all ? "Show fewer" : "Show all " + p.vers.length; onClicked: p.all = !p.all }
}
