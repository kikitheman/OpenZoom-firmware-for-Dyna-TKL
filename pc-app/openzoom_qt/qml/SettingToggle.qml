import QtQuick

// A label with a switch on the right.
Item {
    id: t
    property string text: ""
    property bool checked: false
    signal toggled(bool value)
    width: parent ? parent.width : 300
    height: 38
    Text { anchors.verticalCenter: parent.verticalCenter; width: parent.width - 64; text: t.text; color: Theme.fg; font.family: Theme.family; font.pixelSize: Theme.fs(14); wrapMode: Text.WordWrap }
    Toggle { x: parent.width - 50; anchors.verticalCenter: parent.verticalCenter; checked: t.checked; onToggled: (v) => t.toggled(v) }
}
