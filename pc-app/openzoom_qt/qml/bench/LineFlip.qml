import QtQuick

// A setting that is on or off. toggled(on) asks; what `on` says afterwards is what the switch shows.
Line {
    id: l
    property bool on: false
    signal toggled(bool on)
    Flip { id: f; anchors.verticalCenter: parent.verticalCenter; checked: l.on; Accessible.name: l.text; Accessible.description: l.sub
        onToggled: { l.toggled(checked); Qt.callLater(function () { if (f) f.checked = Qt.binding(function () { return l.on }) }) } }
}
