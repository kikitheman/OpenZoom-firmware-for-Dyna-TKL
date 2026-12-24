import QtQuick

// What this app does by itself.
Pad {
    id: p
    small: true
    titled: "Startup"
    lead: "What this app does by itself."
    property string said: ""
    property bool fine: true
    Connections { target: backend; function onNoticed(t, ok) { p.said = t; p.fine = ok } }
    Notice { visible: p.said !== ""; icon_: p.fine ? "check" : "warn"; c: p.fine ? Ui.good : Ui.bad; text: p.said }
    Two {
        a: Group { title: "Window"
            Opt { from: "app"; key: "start_last_tab"; text: "Open on the last used page" }
            Opt { from: "app"; key: "remember_window"; text: "Remember window size and position" }
            Opt { from: "app"; visible: backend.isWindows; key: "close_to_tray"; text: "Keep running in the tray when the window is closed"; sub: "Needed for live data, programs and games" }
            Opt { from: "app"; visible: backend.isWindows; key: "start_with_windows"; text: "Start with Windows"; sub: "Hidden in the tray" } }
        b: Group { title: "Keyboard"
            Opt { from: "app"; key: "auto_connect"; text: "Connect by itself" }
            Opt { from: "app"; key: "auto_save"; text: "Save changes by itself"; sub: "Off: a bar at the bottom asks. On: what you change is saved on the keyboard a moment later." } } }
}
