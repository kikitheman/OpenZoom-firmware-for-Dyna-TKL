import QtQuick
import QtQuick.Layouts

PageScroll {
    id: page
    property bool restart: false
    Connections { target: backend; function onRestartNeeded() { page.restart = true }
        function onNoticed(t, ok) { warn.show(t, ok) } }

    GridLayout {
        id: grid
        width: parent.width
        columns: width < 900 ? 1 : 2
        columnSpacing: 14; rowSpacing: 14

        Card { Layout.fillWidth: true; Layout.alignment: Qt.AlignTop
            Column { spacing: 8; width: parent.width
                Text { text: "Appearance"; color: Theme.fg; font.pixelSize: Theme.fs(17); font.bold: true }
                SettingRow { kind: "spin"; key: "font_size"; label: "Font size (applies at once)"; from: 9; to: 24; unit: "px" }
                SettingRow { kind: "spin"; key: "ui_scale"; label: "UI scale"; from: 75; to: 200; step: 5; unit: "%" }
                SettingRow { kind: "choice"; key: "theme"; label: "Theme (applies at once)"; choices: ["dark", "light", "system"] }
                Text { text: "Accent colour"; color: Theme.fg; font.pixelSize: Theme.fs(14) }
                Row { spacing: 10
                    Repeater { model: backend.accents
                        Rectangle { width: 30; height: 30; radius: 15; color: modelData[1]
                            border.width: Qt.colorEqual(modelData[1], Theme.accent) ? 3 : 0; border.color: Theme.fg
                            scale: sw.containsMouse ? 1.1 : 1; Behavior on scale { NumberAnimation { duration: Theme.d(120) } }
                            MouseArea { id: sw; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: backend.set("accent", modelData[1]) } } } }
                Row { spacing: 8; height: 38
                    Text { anchors.verticalCenter: parent.verticalCenter; width: 120; text: "Other colour"; color: Theme.fg; font.pixelSize: Theme.fs(14) }
                    Field { id: accHex; anchors.verticalCenter: parent.verticalCenter; width: 110; text: backend.accent; placeholder: "#rrggbb" }
                    MorphButton { anchors.verticalCenter: parent.verticalCenter; text: "Use"; width: 80
                        onClicked: { var v = accHex.text.trim(); if (/^#[0-9a-fA-F]{6}$/.test(v)) backend.set("accent", v.toLowerCase()) } } }
                Row { spacing: 12; height: 38
                    Text { anchors.verticalCenter: parent.verticalCenter; width: 120; text: "Typeface"; color: Theme.fg; font.pixelSize: Theme.fs(14) }
                    Dropdown { anchors.verticalCenter: parent.verticalCenter; width: 220; model: backend.fontFamilies; popupHeight: 320
                        current: backend.get("ui_font") === "" ? "(system default)" : backend.get("ui_font")
                        onPicked: (v) => backend.set("ui_font", v === "(system default)" ? "" : v) }
                }
                Text { visible: page.restart; width: parent.width; wrapMode: Text.WordWrap; color: Theme.accent; font.pixelSize: Theme.fs(13)
                    text: "UI scale applies after restarting the app. Accent, typeface and animations apply at once." }
                MorphButton { visible: page.restart; text: "Restart now to apply"; width: 240; onClicked: shell.restart() }
            } }

        Card { Layout.fillWidth: true; Layout.alignment: Qt.AlignTop
            Column { spacing: 8; width: parent.width
                Text { text: "Startup"; color: Theme.fg; font.pixelSize: Theme.fs(17); font.bold: true }
                SettingRow { key: "start_last_tab"; label: "Open on the last used page" }
                SettingRow { key: "remember_window"; label: "Remember window size and position" }
                SettingRow { key: "auto_connect"; label: "Connect to the keyboard automatically (USB)" }
                SettingRow { visible: backend.isWindows; height: visible ? 38 : 0; key: "close_to_tray"; label: "Keep running in the tray when the window is closed" }
                SettingRow { visible: backend.isWindows; height: visible ? 38 : 0; key: "start_with_windows"; label: "Start with Windows (hidden in the tray)" }
                SettingRow { key: "animations"; label: "Smooth animations (menu, tabs, buttons)" }
                Notice { id: warn; width: parent.width }
            } }

        Card { Layout.fillWidth: true; Layout.alignment: Qt.AlignTop
            Column { spacing: 8; width: parent.width
                Text { text: "Defaults"; color: Theme.fg; font.pixelSize: Theme.fs(17); font.bold: true }
                SettingRow { kind: "spin"; key: "default_gif_speed"; label: "Default GIF speed (0 = last used)"; from: 0; to: gifModel.speedLevels }
                SettingRow { kind: "spin"; key: "weather_interval_min"; label: "Weather refresh"; from: 5; to: 720; unit: "min" }
                SettingRow { kind: "choice"; key: "weather_units"; label: "Temperature units"; choices: ["C", "F"] }
                Text { width: parent.width; wrapMode: Text.WordWrap; color: Theme.dim; font.pixelSize: Theme.fs(12)
                    text: "Units change what the app shows; the keyboard screen always gets Celsius." }
                SettingRow { key: "auto_save"; label: "Save changes to the keyboard automatically (Advanced keys, Macros, SOCD)"; height: 52 }
            } }

        Card { Layout.fillWidth: true; Layout.alignment: Qt.AlignTop
            Column { spacing: 8; width: parent.width
                Text { text: "Screen time"; color: Theme.fg; font.pixelSize: Theme.fs(17); font.bold: true }
                SettingRow { key: "time_autosync"; label: "Set the screen clock from this PC automatically (when the keyboard connects, then repeatedly)"; height: 52 }
                SettingRow { kind: "spin"; key: "time_interval_min"; label: "Repeat every"; from: 5; to: 720; unit: "min" }
                SettingRow { key: "time_via_bluetooth"; label: "Without the USB cable, set the clock over Bluetooth (close the phone app first; weather needs the cable)"; height: 64 }
            } }

        Card { Layout.fillWidth: true; Layout.alignment: Qt.AlignTop
            Column { spacing: 8; width: parent.width
                Text { text: "System monitor"; color: Theme.fg; font.pixelSize: Theme.fs(17); font.bold: true }
                Text { width: parent.width; wrapMode: Text.WordWrap; color: Theme.dim; font.pixelSize: Theme.fs(12)
                    text: "Sends CPU and GPU temperature, fan speed and the internet download speed (of the main network adapter) to the screen's system info page while the app is open and the keyboard is connected by USB." }
                SettingRow { key: "sysinfo_enabled"; label: "Send CPU/GPU temperature, fan and download speed to the screen"; height: 52 }
                SettingRow { kind: "spin"; key: "sysinfo_interval_s"; label: "Update every"; from: 1; to: 600; unit: "s" }
                Text { width: parent.width; wrapMode: Text.WordWrap; color: Theme.fg; font.pixelSize: Theme.fs(13); text: services.monitorText }
                Text { text: "Full hardware sensors"; color: Theme.fg; font.pixelSize: Theme.fs(14); font.bold: true; topPadding: 6 }
                Text { width: parent.width; wrapMode: Text.WordWrap; color: Theme.dim; font.pixelSize: Theme.fs(13); text: backend.sensorText }
                Row { spacing: 8
                    MorphButton { text: backend.sensorButton; width: 220; enabled: backend.sensorCanSetup; onClicked: backend.sensorsSetup() }
                    MorphButton { text: "Remove"; width: 120; enabled: backend.sensorCanRemove; onClicked: backend.sensorsRemove() } }
            } }

        Card { Layout.fillWidth: true; Layout.alignment: Qt.AlignTop
            Column { spacing: 8; width: parent.width
                Text { text: "About"; color: Theme.fg; font.pixelSize: Theme.fs(17); font.bold: true }
                Text { text: "OpenZoomTKL Toolbox " + backend.version; color: Theme.fg; font.pixelSize: Theme.fs(15); font.bold: true }
                Text { width: parent.width; wrapMode: Text.WordWrap; color: Theme.dim; font.pixelSize: Theme.fs(13)
                    text: "Open-source companion app for the Meletrix Zoom TKL Dyna.\nLicence: GPL-3.0\nNo data leaves this PC except the weather lookup you start.\nWeather data by Open-Meteo.com (CC BY 4.0)." }
                HoldButton { text: "Reset to defaults"; onConfirmed: backend.resetSettings() }
            } }
    }
}
