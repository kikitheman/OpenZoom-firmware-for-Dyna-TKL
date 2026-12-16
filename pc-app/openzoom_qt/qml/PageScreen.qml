import QtQuick

Item {
    Card { width: parent.width; height: 220
        Column { spacing: 8; width: parent.width
            Text { text: "Weather"; color: Theme.fg; font.pixelSize: 17; font.bold: true }
            Skeleton { id: sk; width: parent.width; lines: [0.5, 0.8]
                Text { text: "Berlin, 14 °C, partly cloudy\nScreen icon 3"; color: Theme.fg; font.pixelSize: 15 } }
            MorphButton { text: "Look up again"; width: 220; onClicked: { sk.loading = true; begin(); progress = 0.3; t.restart() }
                Timer { id: t; interval: 1600; onTriggered: { sk.loading = false; parent.progress = 1; parent.finish("Done", true) } } }
        } }
}
