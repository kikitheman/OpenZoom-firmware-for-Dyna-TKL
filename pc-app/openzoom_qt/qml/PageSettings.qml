import QtQuick

Item {
    Column { spacing: 14; width: parent.width
        Card { width: parent.width
            Column { spacing: 14; width: parent.width
                Text { text: "Appearance"; color: Theme.fg; font.pixelSize: 17; font.bold: true }
                Row { spacing: 12
                    Repeater { model: backend.accents
                        Rectangle { width: 34; height: 34; radius: 17; color: modelData[1]
                            border.width: Qt.colorEqual(modelData[1], Theme.accent) ? 3 : 0; border.color: Theme.fg
                            scale: sw.containsMouse ? 1.1 : 1; Behavior on scale { NumberAnimation { duration: Theme.d(120) } }
                            MouseArea { id: sw; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: backend.setAccent(modelData[1]) } } } }
                Row { spacing: 14; Toggle { checked: backend.animations; onToggled: (v) => backend.setAnimations(v) }
                    Text { text: "Smooth animations"; color: Theme.fg; font.pixelSize: 15; anchors.verticalCenter: parent.verticalCenter } }
                HoldButton { text: "Reset to defaults"; onConfirmed: backend.resetSettings() }
            } }
    }
}
