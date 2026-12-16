import QtQuick

PageScroll {
    id: p
    property int tab: 0
    showBar: tab !== 5                                  // the Per Key RGB tab has no scrollbar (the wheel still scrolls)
    Component.onCompleted: { var i = tabs.indexOf(kbd.wantTab); if (i >= 0) tab = i; kbd.wantTab = "" }          // another page asked for a tab
    Connections { target: kbd; function onWantTabChanged() { var i = p.tabs.indexOf(kbd.wantTab); if (i >= 0) p.tab = i } }
    property var tabs: ["Keymap", "Lighting", "Layers", "Macros", "Advanced keys", "Per Key RGB", "SOCD", "Program profiles", "Keyboard settings", "Firmware update"]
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
        Flickable { id: tabFlick; width: parent.width; height: 44; contentWidth: seg.width; clip: true; interactive: contentWidth > width
            boundsBehavior: Flickable.StopAtBounds
            Behavior on contentX { enabled: !tabFlick.moving; NumberAnimation { duration: Theme.d(200); easing.type: Easing.OutCubic } }
            // keep the chosen tab in view; the mouse wheel scrolls the strip sideways
            function reveal() { var r = seg.tabRect(p.tab); if (r.x < contentX) contentX = Math.max(0, r.x - 8); else if (r.x + r.w > contentX + width) contentX = Math.min(contentWidth - width, r.x + r.w - width + 8) }
            Connections { target: p; function onTabChanged() { tabFlick.reveal() } }
            WheelHandler { acceptedDevices: PointerDevice.Mouse | PointerDevice.TouchPad; onWheel: (e) => tabFlick.contentX = Math.max(0, Math.min(tabFlick.contentWidth - tabFlick.width, tabFlick.contentX - (e.angleDelta.y !== 0 ? e.angleDelta.y : e.angleDelta.x) * 0.6)) }
            Segmented { id: seg; model: p.tabs; current: p.tab; onPicked: (i) => p.tab = i } }
        Loader { width: parent.width; source: ["KeymapPanel.qml", "LightingPanel.qml", "LayerLightPanel.qml", "MacrosPanel.qml", "ExtrasPanel.qml", "PerKeyPanel.qml", "SocdPanel.qml", "ProfilesPanel.qml", "KeyboardSettingsPanel.qml", "UpdatePanel.qml"][p.tab] }
    }
}
