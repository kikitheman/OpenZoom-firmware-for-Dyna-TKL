import QtQuick

PageScroll {
    id: p
    property int tab: Math.max(0, tabs.indexOf(kbd.wantTab))
    Component.onCompleted: kbd.wantTab = ""
    property var tabs: ["Keymap", "Lighting", "Layers", "Macros", "Advanced keys", "Per-key", "SOCD", "Program profiles", "Keyboard settings", "Firmware update"]
    Column { spacing: 16; width: parent.width
        Card { width: parent.width
            Row { spacing: 16
                Rectangle { anchors.verticalCenter: parent.verticalCenter; width: 12; height: 12; radius: 6; color: kbd.connected ? Theme.good : Theme.dim }
                Skeleton { anchors.verticalCenter: parent.verticalCenter; width: Math.max(200, p.width - 360); lines: [0.6]; loading: kbd.busy
                    Text { text: kbd.info; color: Theme.fg; font.pixelSize: Theme.fs(15) } }
                MorphButton { id: conn; anchors.verticalCenter: parent.verticalCenter; text: "Connect / refresh"; width: 240; enabled: !kbd.busy
                    onClicked: { begin(); progress = 0.5; kbd.connect() }
                    Connections { target: kbd; function onConnectionChanged() { if (conn.mode === "busy") { conn.progress = 1; conn.finish(kbd.connected ? "Connected" : "Not found", kbd.connected) } } } }
            } }
        Flickable { width: parent.width; height: 44; contentWidth: seg.width; clip: true; interactive: contentWidth > width
            Segmented { id: seg; model: p.tabs; current: p.tab; onPicked: (i) => p.tab = i } }
        Loader { width: parent.width; source: ["KeymapPanel.qml", "LightingPanel.qml", "LayerLightPanel.qml", "MacrosPanel.qml", "ExtrasPanel.qml", "PerKeyPanel.qml", "SocdPanel.qml", "ProfilesPanel.qml", "KeyboardSettingsPanel.qml", "UpdatePanel.qml"][p.tab] }
    }
}
