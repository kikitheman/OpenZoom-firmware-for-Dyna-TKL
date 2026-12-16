import QtQuick

// Loading placeholders with a shimmer. While `loading` is true grey bars shimmer where the content will be; when it turns false
// the content is wiped in from the left (the bars are cut away along the way) instead of a hard swap.
Item {
    id: s
    property bool loading: true
    property var lines: [0.55, 0.9, 0.7]
    default property alias content: slot.data
    implicitHeight: Math.max(slot.childrenRect.height, lines.length * 24)
    property real reveal: loading ? 0 : 1
    Behavior on reveal { NumberAnimation { duration: Theme.d(380); easing.type: Easing.InOutCubic } }
    Item { id: slot; width: s.width * s.reveal; height: parent.height; clip: true }
    Item {
        x: s.width * s.reveal; width: s.width - x; height: s.height; clip: true
        visible: s.reveal < 0.999
        Repeater {
            model: s.lines
            Rectangle {
                x: -parent.x; y: index * 24 + 4; height: 13; radius: 6.5; width: s.width * modelData; color: Theme.soft; clip: true
                Rectangle {
                    id: sheen; width: 120; height: parent.height; y: 0
                    gradient: Gradient { orientation: Gradient.Horizontal
                        GradientStop { position: 0; color: "transparent" }
                        GradientStop { position: 0.5; color: Theme.btnHi }
                        GradientStop { position: 1; color: "transparent" } }
                    NumberAnimation on x { from: -120; to: s.width; duration: 1300; loops: Animation.Infinite; running: s.loading && Theme.motion > 0 }
                }
            }
        }
    }
}
