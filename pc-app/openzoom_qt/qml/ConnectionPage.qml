import QtQuick

Page {
    id: p
    objectName: "connectionPage"
    title: "Connection"
    lead: "Two links: the one you type over, and the one this app uses to change settings."
    property var bat: services.battery.summary()
    Connections { target: services.battery; function onChanged() { p.bat = services.battery.summary() } }
    Section { title: "Now"; line: false
        SetRow { text: "You type over"; sub: p.bat.typing ? "Switched on the keyboard, not from here." : "Not known: the keyboard tells it when the app reaches it."; Txt { anchors.verticalCenter: parent.verticalCenter; text: p.bat.typing || "–"; font.weight: Font.DemiBold } }
        SetRow { text: "This app uses"; sub: kbd.info; Txt { anchors.verticalCenter: parent.verticalCenter; text: reach.name; font.weight: Font.DemiBold } }
        SetRow { text: "Look again"; MorphButton { id: conn; objectName: "connect"; text: "Connect"; enabled: !kbd.busy; onClicked: { begin(); progress = 0.5; kbd.connect() }
            Connections { target: kbd; function onConnectionChanged() { if (conn.mode === "busy") { conn.progress = 1; conn.finish(kbd.connected ? "Connected" : "Not found", kbd.connected) } } } } } }
    Section { title: "This app without the cable"; note: "Over the Bluetooth of the keyboard's screen. The 2.4 GHz receiver only carries typing."
        SettingRow { key: "screen_bluetooth"; label: "Use Bluetooth when the cable is not in"; sub: "Pair once first" }
        SetRow { text: "Pair with the screen"; sub: updater.pairText !== "" ? updater.pairText : "Once, with the cable in"; MorphButton { text: "Pair"; enabled: !updater.busy; onClicked: updater.pairBluetooth() } }
        SetRow { text: "Needs the cable"; sub: "Macros, switch counts, Lock now, pictures, steering, updates" }
        SetRow { text: "Works over both"; sub: "Keymap, lights, theme, screen pages, clock, weather, speed, sleep times, battery" } }
    Section { title: "Switch on the keyboard"; note: "Hold for 3 seconds to pair a new device."
        Repeater { model: [["Fn + Z, X, C", "Bluetooth 1, 2, 3"], ["Fn + V", "2.4 GHz receiver"], ["Fn + Space", "USB cable"]]
            SetRow { text: modelData[1]; Txt { anchors.verticalCenter: parent.verticalCenter; text: modelData[0]; font.weight: Font.DemiBold } } } }
}
