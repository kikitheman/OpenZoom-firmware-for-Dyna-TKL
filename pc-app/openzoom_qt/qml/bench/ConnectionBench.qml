import QtQuick

// The two links: the one that carries the typing, and the one this app uses. The keys that switch are marked on the keyboard.
Pad {
    id: p
    small: true
    titled: "Connection"
    lead: "One link carries your typing, another lets this app change settings. They can differ."
    property var bat: services.battery.summary()
    property bool asked: false
    property string found: ""
    Connections { target: services.battery; function onChanged() { p.bat = services.battery.summary() } }
    Connections { target: kbd; function onConnectionChanged() { if (p.asked && !kbd.busy) { p.asked = false; p.found = kbd.connected ? "Connected" : "Not found"; gone.restart() } } function onBusyChanged() { if (p.asked && !kbd.busy) { p.asked = false; p.found = kbd.connected ? "Connected" : "Not found"; gone.restart() } } }
    Timer { id: gone; interval: 2500; onTriggered: p.found = "" }
    readonly property var ways: [["Z", "Bluetooth 1"], ["X", "Bluetooth 2"], ["C", "Bluetooth 3"], ["V", "2.4 GHz receiver"], ["SPC", "USB cable"]]
    tint: { var t = {}; if (board.link !== "on") return t
        board.numbers(ways.map(function (w) { return w[0] })).concat(board.carrying(board.fnCode).filter(function (k) { return k.layer === 0 }).map(function (k) { return k.i }))
            .forEach(function (i) { if (i >= 0) t[i] = {c: Ui.accent, ink: Ui.accentInk} }); return t }
    aside: Component { Row { spacing: 40
        Column { spacing: 1; Note { width: implicitWidth; text: "You type over" } Tx { text: p.bat.typing || "Not known"; font.pixelSize: Ui.head; font.weight: Font.DemiBold } }
        Column { spacing: 1; Note { width: implicitWidth; text: "This app uses" } Tx { objectName: "linkName"; text: reach.name; font.pixelSize: Ui.head; font.weight: Font.DemiBold } } } }
    Two {
        a: [Group { title: "Switch on the keyboard"; note: "The marked keys. Hold for 3 seconds to pair a new device."
                Repeater { model: [["Fn + Z, X, C", "Bluetooth 1, 2, 3"], ["Fn + V", "2.4 GHz receiver"], ["Fn + Space", "USB cable"]]
                    Line { text: modelData[1]; Tx { anchors.verticalCenter: parent.verticalCenter; text: modelData[0]; font.weight: Font.DemiBold } } } },
            Group { title: "What needs the cable"
                Note { text: "Macros, switch counts, Lock now, pictures, steering and updates.\nEverything else works over Bluetooth too: keymap, lights, theme, screen pages, clock, weather, speed, sleep times, battery." } }]
        b: Group { title: "This app"; note: "Without the cable it uses the Bluetooth of the keyboard's screen. The 2.4 GHz receiver only carries typing."
            Line { text: "Look for the keyboard again"; sub: kbd.info; Btn { objectName: "connect"; text: p.found !== "" ? p.found : "Connect"; busy: kbd.busy; onClicked: if (!kbd.busy) { p.found = ""; p.asked = true; kbd.connect() } } }
            Opt { from: "app"; key: "screen_bluetooth"; text: "Use Bluetooth when the cable is not in"; sub: "Pair once first" }
            Line { text: "Pair with the screen"; sub: updater.pairText !== "" ? updater.pairText : "Once, with the cable in"; Btn { text: "Pair"; property bool mine: false; busy: mine && updater.busy; enabled: !updater.busy || mine; onBusyChanged: if (!busy) mine = false; onClicked: if (!updater.busy) { mine = true; updater.pairBluetooth() } } } } }
}
