import QtQuick

// A line that has to be noticed: what is missing and what to do. Buttons go inside, at the right.
Rectangle {
    id: b
    property string text: ""
    property bool bad: false
    default property alias buttons: act.data
    implicitHeight: Math.max(t.height, act.height) + 18
    radius: Theme.r
    color: bad ? Theme.badWash : Theme.warnWash
    Txt { id: t; x: 14; anchors.verticalCenter: parent.verticalCenter; width: parent.width - act.width - 42; wrapMode: Text.WordWrap; text: b.text; color: b.bad ? Theme.bad : Theme.warn }
    Row { id: act; anchors.right: parent.right; anchors.rightMargin: 14; anchors.verticalCenter: parent.verticalCenter; spacing: 8 }
}
