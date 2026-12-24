import QtQuick

// One page of the keyboard's screen: a switch, and its settings when the row is opened.
Column {
    id: r
    property string key: ""
    property string text: ""
    property string sub: ""
    property string preview: text
    property bool open: false
    property Component body: null
    property real part: open ? 1 : 0             // how far it is open
    Behavior on part { NumberAnimation { duration: Theme.d(180); easing.type: Easing.OutCubic } }
    property alias extra: row.control
    width: parent ? parent.width : 300
    onOpenChanged: if (open) { ld.active = true; if (themeModel.pages.indexOf(preview) >= 0) themeModel.setState("page", preview) }
    property bool on: key !== "" && themeModel.get(key) === true
    Connections { target: themeModel; function onOptionsChanged() { if (r.key !== "") r.on = themeModel.get(r.key) === true } }
    SetRow { id: row; line: r.y > 1; text: r.text; sub: r.sub
        RowButton { objectName: "open_" + r.key; visible: r.body !== null; anchors.verticalCenter: parent.verticalCenter; text: "Settings"; label: r.text + " settings"; open: r.open; onClicked: r.open = !r.open }
        Toggle { visible: r.key !== ""; anchors.verticalCenter: parent.verticalCenter; label: r.text; checked: r.on; onToggled: (v) => themeModel.set(r.key, v) } }
    Item { width: parent.width; height: (ld.height + 26) * r.part; visible: r.part > 0; opacity: r.part; clip: r.part < 1
        Rectangle { x: 6; y: 4; width: 2; height: parent.height - 14; color: Theme.border }
        Loader { id: ld; x: 22; y: 4; width: parent.width - 22; active: false; sourceComponent: r.body } }
}
