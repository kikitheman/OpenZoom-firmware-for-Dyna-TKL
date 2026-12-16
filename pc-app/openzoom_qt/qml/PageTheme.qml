import QtQuick

Item {
    Card { width: parent.width; height: 280
        Column { spacing: 16; width: parent.width
            SearchField { width: parent.width; title: "Key codes" }
            Row { spacing: 14; Toggle { id: a; checked: true } Text { text: "Show the clock"; color: Theme.fg; font.pixelSize: 15; anchors.verticalCenter: parent.verticalCenter } }
            Row { spacing: 14; Toggle { checked: false } Text { text: "Show the battery"; color: Theme.fg; font.pixelSize: 15; anchors.verticalCenter: parent.verticalCenter } }
            Row { spacing: 14; GradSlider { id: sl; width: 320; value: 60 }
                Text { text: Math.round(sl.value) + " %"; color: Theme.dim; font.pixelSize: 14; anchors.verticalCenter: parent.verticalCenter } }
        } }
}
