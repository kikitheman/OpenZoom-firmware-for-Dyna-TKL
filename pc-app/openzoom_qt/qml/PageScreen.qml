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
        Card { width: parent.width
            Column { spacing: 8; width: parent.width
                Text { text: "Live PC data"; color: Theme.fg; font.pixelSize: 17; font.bold: true }
                ThemeRow { key: "page_system"; label: "Add a system monitor page (temperatures, loads, memory, fans, network, ping)"; height: 52 }
                ThemeRow { key: "live_feed"; label: "Send live values to the screen once a second (needs the USB cable)"; height: 52 }
                ThemeRow { kind: "text"; key: "feed_host"; label: "Ping target" }
                Text { width: parent.width; wrapMode: Text.WordWrap; color: Theme.dim; font.pixelSize: 13; text: themeModel.feedNote }
                Text { text: "Data for those pages (needs the live feed)"; color: Theme.fg; font.pixelSize: 14 }
                ThemeRow { key: "x_weather"; label: "Weather" }
                ThemeRow { kind: "text"; key: "x_city"; label: "Weather city (blank = the Screen page's city)" }
                ThemeRow { key: "x_notif"; label: "Notifications (the Windows notification pane; starts a small PowerShell helper)"; height: 52 }
                ThemeRow { key: "x_media"; label: "Now playing (Windows media session; starts a small PowerShell helper)"; height: 52 }
                Text { text: "Banners the screen shows by itself"; color: Theme.fg; font.pixelSize: 14 }
                ThemeRow { key: "toast_layer"; label: "Layer change" }
                ThemeRow { key: "toast_battery"; label: "Low battery" }
            } }
        Card { width: parent.width
            Column { spacing: 8; width: parent.width
                Text { text: "Now playing page"; color: Theme.fg; font.pixelSize: 17; font.bold: true }
                ThemeRow { key: "np_cover"; label: "Album cover" }
                ThemeRow { key: "np_artist"; label: "Artist" }
                ThemeRow { key: "np_elapsed"; label: "Elapsed time" }
                ThemeRow { key: "np_left"; label: "Time left (-2:31)" }
                ThemeRow { key: "np_bar"; label: "Progress line" }
                ThemeRow { key: "np_rows"; label: "Song name on several rows (off: one row, scrolling)" }
                Row { spacing: 12; height: 38
                    Text { anchors.verticalCenter: parent.verticalCenter; width: 110; text: "Time size"; color: Theme.fg; font.pixelSize: 14 }
                    Dropdown { anchors.verticalCenter: parent.verticalCenter; width: 160; model: ["Small", "Medium", "Large"]
                        current: ["", "", "Small", "Medium", "Large"][themeModel.get("np_time_size")] || "Medium"
                        onPicked: (v) => themeModel.set("np_time_size", model.indexOf(v) + 2) } }
                ThemeRow { kind: "colour"; key: "np_c1"; label: "Artist colour" }
                ThemeRow { kind: "colour"; key: "np_c2"; label: "Song name colour" }
                ThemeRow { kind: "colour"; key: "np_c3"; label: "Elapsed time colour" }
                ThemeRow { kind: "colour"; key: "np_c5"; label: "Time left colour" }
                ThemeRow { kind: "colour"; key: "np_c4"; label: "Time bar colour" }
                ThemeRow { kind: "colour"; key: "np_c6"; label: "Bar, empty part" }
                ThemeRow { kind: "colour"; key: "np_bg"; label: "Background" }
            } }
        Card { width: parent.width
            Column { spacing: 8; width: parent.width
                Text { text: "Notifications page"; color: Theme.fg; font.pixelSize: 17; font.bold: true }
                Row { spacing: 12; height: 38
                    Text { anchors.verticalCenter: parent.verticalCenter; width: 110; text: "Show"; color: Theme.fg; font.pixelSize: 14 }
                    Dropdown { id: ns; anchors.verticalCenter: parent.verticalCenter; width: 260; model: themeModel.notificationShows; current: model[themeModel.notificationShowIndex()]
                        onPicked: (v) => { themeModel.setNotificationShow(model.indexOf(v)); ns.current = v } } }
                ThemeRow { kind: "text"; key: "nt_hide"; label: "Leave out (apps, comma separated)" }
                Text { width: parent.width; wrapMode: Text.WordWrap; color: Theme.dim; font.pixelSize: 12
                    text: "The page shows what is in the Windows notification pane; clear a notification there and it leaves the screen. Anyone who sees the keyboard can read what the screen shows. The texts go to the screen only and are not saved." }
            } }
        Card { width: parent.width
            Column { spacing: 8; width: parent.width
                Text { text: "Screen extras"; color: Theme.fg; font.pixelSize: 17; font.bold: true }
                Row { spacing: 8
                    MorphButton { text: "Stopwatch"; width: 130; onClicked: themeModel.timer("stopwatch") }
                    MorphButton { text: "Pause / resume"; width: 160; onClicked: themeModel.timer("pause") }
                    MorphButton { text: "Stop"; width: 100; onClicked: themeModel.timer("stop") }
                    MorphButton { text: "Pomodoro 25/5"; width: 160; onClicked: themeModel.timer("pomodoro") } }
                Row { spacing: 8; height: 38
                    Field { id: mins; anchors.verticalCenter: parent.verticalCenter; width: 70; text: "5" }
                    MorphButton { anchors.verticalCenter: parent.verticalCenter; text: "Minute countdown"; width: 200; onClicked: themeModel.countdown(mins.text) } }
                Row { spacing: 8; height: 38
                    Field { id: bn; anchors.verticalCenter: parent.verticalCenter; width: 260; text: "Hello from the PC" }
                    MorphButton { anchors.verticalCenter: parent.verticalCenter; text: "Show banner"; width: 170; onClicked: themeModel.banner(bn.text) } }
                MorphButton { text: "Set keyboard lighting to the theme's accent colour"; width: 400; onClicked: themeModel.syncLighting() }
                Text { text: "Screen brightness"; color: Theme.fg; font.pixelSize: 14 }
                Connections { target: themeModel; function onExtrasChanged() { br.value = themeModel.brightness } }
                LabeledSlider { id: br; label: "Level"; from: themeModel.brightnessMin; to: 100; value: themeModel.brightness; onMoved: (v) => brt.restart() ; Timer { id: brt; interval: 250; onTriggered: themeModel.setBrightness(br.value) } }
                Row { spacing: 8
                    Repeater { model: [25, 50, 75, 100]; MorphButton { text: modelData + " %"; width: 80; onClicked: { themeModel.setBrightness(modelData); br.value = modelData } } }
                    MorphButton { text: "Read from screen"; width: 190; onClicked: themeModel.readBrightness() } }
                Text { width: parent.width; wrapMode: Text.WordWrap; color: Theme.dim; font.pixelSize: 13; text: themeModel.extrasMessage }
            } }
    }
}
