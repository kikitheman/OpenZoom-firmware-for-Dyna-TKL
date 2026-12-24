import QtQuick

Page {
    id: page
    objectName: "pagesPage"
    title: "Screen pages"
    lead: "Which pages the keyboard's screen has and what they show. The status page and the picture always stay."
    readonly property bool side: grid.width >= 860
    readonly property int inset: Theme.glass ? 16 : 0
    property int rev: 0
    Connections { target: themeModel; function onOptionsChanged() { page.rev++ } }
    component Colours: Column { id: cs; property var sets; property string now; property var rows; signal chosen(int i)
        width: parent ? parent.width : 300
        SetRow { text: "Colour set"; line: true; Dropdown { width: 170; model: cs.sets; current: cs.now; onPicked: (v) => cs.chosen(model.indexOf(v)) } }
        Repeater { model: cs.rows; ThemeRow { kind: "colour"; key: modelData[0]; label: modelData[1]; line: true } } }

    Item { id: grid; width: parent.width; height: page.side ? Math.max(list.height, right.height) : list.height + right.height + 24
        Sheet { around: list }
        Sheet { around: right }
        Column { id: list; x: page.inset; width: parent.width - (page.side ? 360 + (Theme.glass ? 38 : 0) : 2 * page.inset)
            // the system monitor exists twice: the screen's own page and one inside the theme
            PageRow { id: sys; objectName: "row_system"; text: "System information"; sub: services.monitorText
                extra: Segmented { objectName: "system"; model: ["Off", "Screen's own", "In the theme"]; current: (page.rev, themeModel.get("page_system") ? 2 : themeModel.get("bp_system") ? 1 : 0)
                    onPicked: (i) => { themeModel.set("page_system", i === 2); themeModel.set("bp_system", i === 1) } }
                body: Column {
                    SettingRow { key: "sysinfo_enabled"; label: "Send temperatures, fan and download speed" }
                    SettingRow { kind: "spin"; key: "sysinfo_interval_s"; label: "Update every"; from: 1; to: 600; unit: "s" }
                    SetRow { text: "Full hardware sensors"; sub: backend.sensorText
                        MorphButton { text: backend.sensorButton; enabled: backend.sensorCanSetup; onClicked: backend.sensorsSetup() }
                        MorphButton { text: "Remove"; visible: backend.sensorCanRemove; onClicked: backend.sensorsRemove() } }
                    Colours { sets: themeModel.sysSets; now: (page.rev, themeModel.sysSetNow()); onChosen: (i) => themeModel.setSysSet(i)
                        rows: [["sys_bg", "Background"], ["sys_label", "Row names (CPU, GPU ...)"], ["sys_text", "Numbers"], ["sys_good", "Normal"], ["sys_warn", "Getting high"], ["sys_bad", "Too high"], ["sys_track", "Empty part of the bars"]] } } }
            PageRow { id: wx; objectName: "row_weather"; key: "bp_weather"; text: "Weather"; sub: said
                property string said: "Open the settings to choose a city."
                property bool have: false
                Component.onCompleted: { var c = backend.savedCity(); if (c !== "") { said = "Looking up " + c + "..."; backend.lookupWeather(c) } }
                Connections { target: backend; function onWeatherResult(ok, text, icon) { wx.said = text; wx.have = ok } function onSendResult(ok, text) { if (!ok) wx.said = text } }
                body: Column {
                    Timer { id: later; interval: 800; onTriggered: if (city.text.trim() !== "") { wx.said = "Looking up " + city.text.trim() + "..."; backend.lookupWeather(city.text) } }
                    SetRow { text: "City"; Field { id: city; objectName: "city"; width: 200; placeholder: "e.g. Berlin"; Component.onCompleted: text = backend.savedCity(); onTextChanged: if (activeFocus || text !== backend.savedCity()) { wx.have = false; later.restart() } } }
                    SetRow { text: "Picture"; Dropdown { id: icon; width: 200; model: backend.iconNames; current: "Auto"; onPicked: (v) => icon.current = v } }
                    SetRow { text: "Send it now"; MorphButton { id: send; text: "Send"; enabled: wx.have; onClicked: { begin(); progress = 0.4; backend.sendWeather(icon.current === "Auto" ? 0 : parseInt(icon.current)) }
                        Connections { target: backend; function onSendResult(ok, text) { send.progress = 1; send.finish(ok ? "Sent" : "Not sent", ok) } } } }
                    SettingToggle { text: "Refresh and send by itself"; checked: services.weatherAuto; onToggled: (v) => services.setWeatherAuto(v) }
                    SettingRow { kind: "spin"; key: "weather_interval_min"; label: "Refresh every"; from: 5; to: 720; unit: "min" }
                    SettingRow { kind: "choice"; key: "weather_units"; label: "Temperature in this app"; sub: "The screen always gets Celsius"; choices: ["C", "F"] }
                    ThemeRow { key: "x_weather"; label: "Send it with the live data too" }
                    ThemeRow { kind: "text"; key: "x_city"; label: "Another city for the live data"; sub: "Empty: the city above" } } }
            PageRow { key: "bp_notif"; text: "Notifications"; sub: "What is in the Windows notification pane"
                body: Column {
                    ThemeRow { key: "x_notif"; label: "Send the notifications"; sub: "Starts a small PowerShell helper" }
                    ThemeRow { key: "x_notif_banner"; label: "Show a new one as a banner on any page" }
                    SetRow { text: "Show"; Dropdown { width: 220; model: themeModel.notificationShows; current: (page.rev, model[themeModel.notificationShowIndex()]); onPicked: (v) => themeModel.setNotificationShow(model.indexOf(v)) } }
                    ThemeRow { kind: "text"; key: "nt_hide"; label: "Leave out"; sub: "Apps, comma separated" }
                    Say { topPadding: 6; text: "Clear a notification in Windows and it leaves the screen. Anyone who sees the keyboard can read what the screen shows. The texts go to the screen only and are not saved." } } }
            PageRow { key: "bp_media"; text: "Now playing"; sub: "Song, artist and album cover from Windows"
                body: Column {
                    ThemeRow { key: "x_media"; label: "Send what is playing"; sub: "Starts a small PowerShell helper" }
                    ThemeRow { key: "np_cover"; label: "Album cover" }
                    ThemeRow { key: "np_artist"; label: "Artist" }
                    ThemeRow { key: "np_elapsed"; label: "Elapsed time" }
                    ThemeRow { key: "np_left"; label: "Time left" }
                    ThemeRow { key: "np_bar"; label: "Progress line" }
                    ThemeRow { key: "np_rows"; label: "Song name on several rows"; sub: "Off: one row that scrolls" }
                    SetRow { text: "Time size"; Segmented { model: ["Small", "Medium", "Large"]; current: (page.rev, Math.max(0, Math.min(2, Number(themeModel.get("np_time_size")) - 2))); onPicked: (i) => themeModel.set("np_time_size", i + 2) } }
                    Colours { sets: themeModel.nowSets; now: (page.rev, themeModel.nowSetNow()); onChosen: (i) => themeModel.setNowSet(i)
                        rows: [["np_c1", "Artist"], ["np_c2", "Song name"], ["np_c3", "Elapsed time"], ["np_c5", "Time left"], ["np_c4", "Time bar"], ["np_c6", "Bar, empty part"], ["np_bg", "Background"]] } } }
            PageRow { key: "bp_timer"; text: "Timer and Pomodoro"; preview: "Timer"; sub: "Also with keys: Keymap, category OpenZoom"
                body: Column {
                    SetRow { text: "Start"; MorphButton { text: "Stopwatch"; onClicked: themeModel.timer("stopwatch") } MorphButton { text: "Pomodoro 25/5"; onClicked: themeModel.timer("pomodoro") } }
                    SetRow { text: "Countdown (minutes)"; Field { id: mins; width: 60; text: "5" } MorphButton { text: "Start"; onClicked: themeModel.countdown(mins.text) } }
                    SetRow { text: "Running timer"; MorphButton { text: "Pause / resume"; onClicked: themeModel.timer("pause") } MorphButton { text: "Stop"; onClicked: themeModel.timer("stop") } } } }
            PageRow { key: "bp_pet"; text: "Typing pet"; sub: "Reacts to your typing" }
            PageRow { key: "bp_spectrum"; text: "Audio spectrum"; sub: "Bars that follow the sound of this PC"
                body: Colours { sets: themeModel.spectrumSets; now: (page.rev, themeModel.spectrumSetNow()); onChosen: (i) => themeModel.setSpectrumSet(i); rows: [["sp_c1", "Low"], ["sp_c2", "Middle"], ["sp_c3", "Top"]] } }
            PageRow { key: "bp_calendar"; text: "Calendar"; sub: "The date" }
            PageRow { key: "bp_layers"; text: "Layers"; sub: "Shows the active one" }
            PageRow { key: "bp_links"; text: "Connections"; sub: "USB, Bluetooth 1 to 3, 2.4 GHz" }
            SetRow { text: "Look of the pages"; sub: "Glass and Calm need the newest screen firmware"; line: true; Segmented { model: ["Classic", "Glass", "Calm"]; current: (page.rev, themeModel.get("bp_look")); onPicked: (i) => themeModel.set("bp_look", i) } }
            SetRow { text: "Page menu"; sub: "Opens on the screen with Fn + knob"; line: true; Segmented { model: ["List", "Knob"]; current: (page.rev, themeModel.get("bp_menu")); onPicked: (i) => themeModel.set("bp_menu", i) } }
            SetRow { text: "Icons in the page menu"; line: true; Segmented { model: ["Lines", "Colour", "Glass", "None", "Tiles"]; current: (page.rev, themeModel.get("bp_icons")); onPicked: (i) => themeModel.set("bp_icons", i) } }
            Say { visible: themeModel.extrasMessage !== ""; topPadding: 10; text: themeModel.extrasMessage }
        }

        Column { id: right; x: page.side ? parent.width - width - page.inset : page.inset; y: page.side ? Math.max(0, Math.min(page.contentY - page.start, grid.height - height)) : list.height + 24; width: page.side ? 320 : parent.width - 2 * page.inset; spacing: 4
            ThemePreview { }
            Item { width: 1; height: 8 }
            ThemeRow { key: "live_feed"; label: "Live data"; sub: "Sends values once a second while this app is open, by cable or paired Bluetooth"; strong: true; line: true }
            Say { visible: themeModel.feedNote !== ""; text: themeModel.feedNote }
            Fold { title: "Clock from this PC"; sub: timeInfo; property string timeInfo: "Not set yet by this app run."
                id: clock; open: true
                Connections { target: backend; function onTimeResult(ok, text) { clock.timeInfo = text } }
                body: Column {
                    SetRow { text: "Set it now"; MorphButton { id: sync2; text: "Set"; onClicked: { begin(); progress = 0.4; backend.syncTime() }
                        Connections { target: backend; function onTimeResult(ok, text) { sync2.progress = 1; sync2.finish(ok ? "Set" : "Failed", ok) } } } }
                    SettingRow { key: "time_autosync"; label: "Set it by itself" }
                    SettingRow { kind: "spin"; key: "time_interval_min"; label: "Every"; from: 5; to: 720; unit: "min" }
                    SettingRow { key: "time_via_bluetooth"; label: "Over Bluetooth without the cable"; sub: "Close the phone app first" } } }
            Fold { title: "Show a message"
                body: Column { spacing: 8
                    Field { id: bn; width: parent.width; text: "Hello from the PC" }
                    MorphButton { text: "Show it on the screen"; onClicked: themeModel.banner(bn.text) } } }
            Fold { title: "Banners by itself"
                body: Column { ThemeRow { key: "toast_layer"; label: "Layer change" } ThemeRow { key: "toast_battery"; label: "Low battery" } } } }
    }
}
