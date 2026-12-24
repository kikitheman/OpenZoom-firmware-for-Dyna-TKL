import QtQuick

Page {
    id: page
    objectName: "startupPage"
    title: "Startup"
    lead: "What this app does by itself."
    property string said: ""
    Connections { target: backend; function onNoticed(t, ok) { page.said = t } }
    Item { width: parent.width; height: visible ? nt.height + 14 : 0; visible: page.said !== ""; Bar { id: nt; width: parent.width; text: page.said } }
    Section { title: "Window"; line: false
        SettingRow { key: "start_last_tab"; label: "Open on the last used page" }
        SettingRow { key: "remember_window"; label: "Remember window size and position" }
        SettingRow { visible: backend.isWindows; key: "close_to_tray"; label: "Keep running in the tray when the window is closed"; sub: "Needed for live data, programs and games" }
        SettingRow { visible: backend.isWindows; key: "start_with_windows"; label: "Start with Windows"; sub: "Hidden in the tray" } }
    Section { title: "Keyboard"
        SettingRow { key: "auto_connect"; label: "Connect by itself" }
        SettingRow { key: "auto_save"; label: "Save changes by itself"; sub: "Off: a bar at the bottom asks. On: what you change is saved on the keyboard a moment later." } }
}
