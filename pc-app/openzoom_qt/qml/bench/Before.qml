import QtQuick

// Earlier keymaps, kept on this PC. One opens to say what putting it back would change.
Column {
    id: p
    property int few: 6
    property var sm: services.smart
    property var vers: sm.versions()
    property int open: -1
    property bool all: false
    width: parent ? parent.width : 300
    Connections { target: p.sm; function onHistoryChanged() { p.vers = p.sm.versions(); p.open = -1 } }
    Connections { target: kbd; function onConnectionChanged() { p.vers = p.sm.versions(); p.open = -1 } }
    Note { visible: p.vers.length === 0; text: "None yet. The first one is kept when the keyboard connects." }
    Repeater { model: p.all ? p.vers : p.vers.slice(0, p.few)
        Column { id: v; width: p.width; readonly property bool here: p.open === index && index > 0
            Item { width: parent.width; height: 38; activeFocusOnTab: index > 0; enabled: index > 0; opacity: 1
                Accessible.role: Accessible.Button; Accessible.name: modelData.when + ". " + modelData.what; Accessible.onPressAction: turn()
                function turn() { p.open = v.here ? -1 : index }
                Keys.onReturnPressed: turn(); Keys.onSpacePressed: turn()
                Rectangle { width: parent.width; height: 1; color: Ui.hair }
                Rectangle { anchors.fill: parent; anchors.leftMargin: -8; anchors.rightMargin: -8; anchors.topMargin: 2; anchors.bottomMargin: 1; radius: Ui.r; color: Ui.hover; visible: ma.containsMouse || v.here }
                Tx { id: w; anchors.verticalCenter: parent.verticalCenter; text: index === 0 ? "Now" : modelData.when; font.weight: index === 0 || v.here ? Font.DemiBold : Font.Normal; Accessible.ignored: true }
                Tx { x: 130; width: parent.width - x - 24; anchors.verticalCenter: parent.verticalCenter; elide: Text.ElideRight; color: Ui.dim; font.pixelSize: Ui.small; text: modelData.what; Accessible.ignored: true }
                Ic { visible: index > 0; anchors.right: parent.right; anchors.verticalCenter: parent.verticalCenter; name: "down"; c: Ui.dim; rotation: v.here ? 180 : 0; Behavior on rotation { NumberAnimation { duration: Ui.quick; easing.type: Easing.OutCubic } } }
                MouseArea { id: ma; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: parent.turn() }
                Ring { on: parent.activeFocus; gap: 1 } }
            Item { width: parent.width; clip: true; height: v.here ? body.height : 0; visible: height > 0; Behavior on height { NumberAnimation { duration: v.here ? Ui.quick : Ui.quickOut; easing.type: Easing.OutCubic } }
                Column { id: body; width: parent.width; spacing: 4; topPadding: 4; bottomPadding: 14
                    Repeater { model: p.open === index ? p.sm.changesBack(index) : []; Tx { width: body.width; wrapMode: Text.WordWrap; text: modelData; font.pixelSize: Ui.small } }
                    Item { width: 1; height: 4 }
                    Hold { bad: false; text: "Hold to put this keymap back"; enabled: kbd.connected; onConfirmed: p.sm.restoreVersion(index) } } } } }
    Item { width: 1; height: 8; visible: more.visible }
    Btn { id: more; kind: "text"; visible: p.vers.length > p.few; text: p.all ? "Show fewer" : "Show all " + p.vers.length; onClicked: p.all = !p.all }
}
