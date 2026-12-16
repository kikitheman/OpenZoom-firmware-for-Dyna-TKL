import QtQuick

PageScroll {
    id: page
    property string summary: "Type a city name; the weather appears here by itself."
    property bool haveData: false
    Connections { target: backend
        function onWeatherResult(ok, text, icon) { sk.loading = false; page.summary = text; page.haveData = ok }
        function onSendResult(ok, text) { send.progress = 1; send.finish(ok ? "Sent" : "Not sent", ok); if (!ok) page.summary = text }
        function onTimeResult(ok, text) { sync.progress = 1; sync.finish(ok ? "Synced" : "Failed", ok); timeInfo.text = text }
    }
    Timer { id: debounce; interval: 800; onTriggered: if (city.text.trim() !== "") { page.summary = "Looking up " + city.text.trim() + "..."; sk.loading = true; backend.lookupWeather(city.text) } }
    Component.onCompleted: { city.text = backend.savedCity(); if (city.text !== "") debounce.start() }

    Column { width: parent.width; spacing: 14
        Card { width: parent.width
            Column { spacing: 12; width: parent.width
                Text { text: "Keyboard screen weather"; color: Theme.fg; font.pixelSize: Theme.fs(17); font.bold: true }
                Row { spacing: 12; height: 38
                    Text { anchors.verticalCenter: parent.verticalCenter; text: "City"; color: Theme.fg; font.pixelSize: Theme.fs(14); width: 50 }
                    Field { id: city; anchors.verticalCenter: parent.verticalCenter; width: Math.min(420, page.width - 160); placeholder: "e.g. Berlin"
                        onTextChanged: { page.haveData = false; if (text.trim() === "") { debounce.stop(); page.summary = "Type a city name; the weather appears here by itself." } else { page.summary = "Waiting for you to finish typing..."; debounce.restart() } } }
                }
                Skeleton { id: sk; width: parent.width; loading: false; lines: [0.55, 0.8]
                    Text { width: parent.width; text: page.summary; color: Theme.fg; font.pixelSize: Theme.fs(15); font.bold: true; wrapMode: Text.WordWrap } }
                Row { spacing: 12; height: 38
                    Text { anchors.verticalCenter: parent.verticalCenter; text: "Icon"; color: Theme.fg; font.pixelSize: Theme.fs(14); width: 50 }
                    Dropdown { id: icon; anchors.verticalCenter: parent.verticalCenter; width: 280; model: backend.iconNames; current: "Auto"; onPicked: (v) => icon.current = v }
                }
                SettingToggle { text: "Auto-refresh and send every few minutes while the app is open"; checked: services.weatherAuto; onToggled: (v) => services.setWeatherAuto(v) }
                MorphButton { id: send; text: "Send to keyboard"; width: 260; enabled: page.haveData
                    onClicked: { begin(); progress = 0.4; backend.sendWeather(icon.current === "Auto" ? 0 : parseInt(icon.current)) } }
            } }
        Card { width: parent.width
            Column { spacing: 10; width: parent.width
                Text { text: "Time and date"; color: Theme.fg; font.pixelSize: Theme.fs(17); font.bold: true }
                Text { width: parent.width; wrapMode: Text.WordWrap; color: Theme.dim; font.pixelSize: Theme.fs(13)
                    text: "Sets the keyboard screen clock from this PC's local time (24-hour; the screen has no 12-hour mode)." }
                MorphButton { id: sync; text: "Sync now"; width: 200; onClicked: { begin(); progress = 0.4; backend.syncTime() } }
                SettingRow { key: "time_autosync"; label: "Auto-sync: when the keyboard connects, then repeatedly" }
                Text { id: timeInfo; text: "Not synced yet."; color: Theme.fg; font.pixelSize: Theme.fs(14); wrapMode: Text.WordWrap; width: parent.width }
            } }
        Card { width: parent.width
            Column { spacing: 10; width: parent.width
                Text { text: "System monitor"; color: Theme.fg; font.pixelSize: Theme.fs(17); font.bold: true }
                Text { width: parent.width; wrapMode: Text.WordWrap; color: Theme.dim; font.pixelSize: Theme.fs(13)
                    text: "Sends CPU and GPU temperature, fan speed and network speed to the screen's system info page while the app is open and the keyboard is connected by USB." }
                SettingRow { key: "sysinfo_enabled"; label: "Send system information to the screen" }
                SettingRow { kind: "spin"; key: "sysinfo_interval_s"; label: "Update every"; from: 1; to: 600; unit: "s" }
                Text { width: parent.width; wrapMode: Text.WordWrap; color: Theme.fg; font.pixelSize: Theme.fs(13); text: services.monitorText }
            } }
    }
}
