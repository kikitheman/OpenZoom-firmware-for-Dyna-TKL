import QtQuick

// One of several contents of the same place; made the first time it is needed, comes in with a short move.
Item {
    id: f
    property bool here: false
    default property Component body: null
    property bool made: here
    onHereChanged: if (here) { made = true; if (Ui.moves) { inn.stop(); shift.y = 10; ld.opacity = 0; inn.start() } }
    width: parent ? parent.width : 300; visible: here; implicitHeight: ld.height
    readonly property alias item: ld.item
    Loader { id: ld; width: parent.width; active: f.made; sourceComponent: f.body; transform: Translate { id: shift } }
    ParallelAnimation { id: inn
        NumberAnimation { target: shift; property: "y"; to: 0; duration: Ui.quick; easing.type: Easing.OutCubic }
        NumberAnimation { target: ld; property: "opacity"; to: 1; duration: Ui.quick } }
}
