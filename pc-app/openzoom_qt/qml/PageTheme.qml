import QtQuick
import QtQuick.Layouts

PageScroll {
    id: page
    Connections { target: themeModel
        function onProgress(f) { send.progress = f }
        function onFinished(ok, text) { send.progress = 1; send.finish(ok ? "Sent" : "Failed", ok) }
    }
    GridLayout {
        width: parent.width
        columns: width < 1000 ? 1 : 2
        columnSpacing: 14; rowSpacing: 14

        // ---------------------------------------------------------------- options
        ColumnLayout { Layout.fillWidth: true; Layout.alignment: Qt.AlignTop; spacing: 14
            Card { Layout.fillWidth: true
                Column { spacing: 8; width: parent.width
                    Text { text: "Pages on the screen"; color: Theme.fg; font.pixelSize: 17; font.bold: true }
                    Repeater { model: themeModel.pageChoices; ThemeRow { key: modelData[0]; label: modelData[1] } }
                    Text { width: parent.width; wrapMode: Text.WordWrap; color: Theme.dim; font.pixelSize: 12
                        text: "Untick a page and the screen skips it at once. The status page and the picture always stay. The app tells the screen again at every start." }
                    Text { text: "Bar colours of the spectrum page"; color: Theme.fg; font.pixelSize: 14 }
                    Row { spacing: 8; height: 38
                        Dropdown { width: 160; model: themeModel.spectrumSets; current: "Classic"; onPicked: (v) => themeModel.setSpectrumSet(model.indexOf(v)) } }
                    ThemeRow { kind: "colour"; key: "sp_c1"; label: "Low" }
                    ThemeRow { kind: "colour"; key: "sp_c2"; label: "Middle" }
                    ThemeRow { kind: "colour"; key: "sp_c3"; label: "Top" }
                } }
            Card { Layout.fillWidth: true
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
            Card { Layout.fillWidth: true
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
            Card { Layout.fillWidth: true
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
            Card { Layout.fillWidth: true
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
                    LabeledSlider { id: br; label: "Level"; from: themeModel.brightnessMin; to: 100; value: themeModel.brightness; onMoved: (v) => brt.restart() ; Timer { id: brt; interval: 250; onTriggered: themeModel.setBrightness(br.value) } }
                    Row { spacing: 8
                        Repeater { model: [25, 50, 75, 100]; MorphButton { text: modelData + " %"; width: 80; onClicked: { themeModel.setBrightness(modelData); br.value = modelData } } }
                        MorphButton { text: "Read from screen"; width: 190; onClicked: themeModel.readBrightness() } }
                    Text { width: parent.width; wrapMode: Text.WordWrap; color: Theme.dim; font.pixelSize: 13; text: themeModel.extrasMessage }
                } }
            Card { Layout.fillWidth: true
                Column { spacing: 8; width: parent.width
                    Text { text: "Look"; color: Theme.fg; font.pixelSize: 17; font.bold: true }
                    Row { spacing: 12; height: 38
                        Text { anchors.verticalCenter: parent.verticalCenter; width: 110; text: "Preset"; color: Theme.fg; font.pixelSize: 14 }
                        Dropdown { anchors.verticalCenter: parent.verticalCenter; width: 220; model: themeModel.presetNames; current: themeModel.preset; popupHeight: 340
                            onPicked: (v) => themeModel.applyPreset(v) } }
                    ThemeRow { key: "motion"; label: "Motion" }
                    ThemeRow { kind: "pick"; key: "text_size"; label: "Text size"; choices: themeModel.textSizes }
                    ThemeRow { key: "big_clock"; label: "Large clock" }
                    Text { visible: themeModel.design !== ""; width: parent.width; wrapMode: Text.WordWrap; color: Theme.dim; font.pixelSize: 12
                        text: themeModel.design + " is a picture design: it has its own colours and fonts, so the colour, background and font settings below do not change it (the screen font does)." }
                    Repeater { model: themeModel.colours; ThemeRow { kind: "colour"; key: modelData[0]; label: modelData[1] } }
                } }
            Card { Layout.fillWidth: true
                Column { spacing: 8; width: parent.width
                    Text { text: "Background and animation"; color: Theme.fg; font.pixelSize: 17; font.bold: true }
                    ThemeRow { kind: "pick"; key: "back_kind"; label: "Background"; choices: themeModel.backgroundNames }
                    ThemeRow { kind: "pick"; key: "clock_anim"; label: "Clock animation"; choices: themeModel.animationNames }
                    ThemeRow { kind: "pick"; key: "text_anim"; label: "Text animation"; choices: themeModel.animationNames }
                    ThemeRow { kind: "pick"; key: "bars_anim"; label: "Edge bars"; choices: themeModel.animationNames }
                    ThemeRow { key: "bars"; label: "Coloured bars along the top and bottom edge" }
                    ThemeRow { kind: "spin"; key: "back_period"; label: "Pattern size (px)"; from: 2; to: 200 }
                    ThemeRow { kind: "spin"; key: "clock_anim_t"; label: "Clock cycle (0.1 s)"; from: 2; to: 200 }
                    ThemeRow { kind: "spin"; key: "bars_anim_t"; label: "Bars cycle (0.1 s)"; from: 2; to: 200 }
                    Repeater { model: themeModel.extraColours; ThemeRow { kind: "colour"; key: modelData[0]; label: modelData[1] } }
                    Text { width: parent.width; wrapMode: Text.WordWrap; color: Theme.dim; font.pixelSize: 12
                        text: "Animations run on the screen itself. Presets with their own fonts use them when they are installed on this PC." }
                } }
            Card { Layout.fillWidth: true
                Column { spacing: 8; width: parent.width
                    Text { text: "Clock"; color: Theme.fg; font.pixelSize: 17; font.bold: true }
                    ThemeRow { key: "hour12"; label: "12-hour" }
                    ThemeRow { key: "ampm"; label: "AM / PM" }
                    ThemeRow { key: "seconds"; label: "Seconds" }
                    ThemeRow { kind: "spin"; key: "clock_scale"; label: "Size (built-in font)"; from: 1; to: 8 }
                } }
            Card { Layout.fillWidth: true
                Column { spacing: 8; width: parent.width
                    Text { text: "Show"; color: Theme.fg; font.pixelSize: 17; font.bold: true }
                    ThemeRow { key: "show_conn"; label: "Connection" }
                    ThemeRow { key: "show_battery_text"; label: "Battery %" }
                    ThemeRow { key: "show_battery_icon"; label: "Battery icon" }
                    ThemeRow { key: "show_layer"; label: "Layer" }
                    ThemeRow { key: "show_os"; label: "System (WIN / MAC)" }
                    ThemeRow { key: "show_caps"; label: "Caps Lock badge" }
                    ThemeRow { key: "show_date"; label: "Date" }
                    ThemeRow { key: "show_weekday"; label: "Weekday" }
                    ThemeRow { kind: "pick"; key: "date_format"; label: "Date format"; choices: themeModel.dateFormats }
                    Text { text: "Also show on the main page"; color: Theme.fg; font.pixelSize: 14 }
                    Repeater { model: [["spot_top", "Top, by the battery"], ["spot_mid", "Below the clock"], ["spot_low", "Bottom middle"]]
                        Row { spacing: 12; height: 38
                            Text { anchors.verticalCenter: parent.verticalCenter; width: 110; text: modelData[1]; color: Theme.fg; font.pixelSize: 13; wrapMode: Text.WordWrap }
                            Dropdown { id: sp; anchors.verticalCenter: parent.verticalCenter; width: 240; model: themeModel.spotNames; popupHeight: 300
                                current: themeModel.spot(modelData[0])
                                Connections { target: themeModel; function onOptionsChanged() { sp.current = themeModel.spot(modelData[0]) } }
                                onPicked: (v) => { themeModel.setSpot(modelData[0], v); sp.current = v } } } }
                    ThemeRow { kind: "text"; key: "label"; label: "Own text instead of Layer" }
                    ThemeRow { kind: "pick"; key: "start_page"; label: "Page after power-up"; choices: ["Status", "Picture"] }
                } }
            Card { Layout.fillWidth: true
                Column { spacing: 8; width: parent.width
                    Text { text: "Fonts"; color: Theme.fg; font.pixelSize: 17; font.bold: true }
                    Row { spacing: 12; height: 38
                        Text { anchors.verticalCenter: parent.verticalCenter; width: 110; text: "Screen font"; color: Theme.fg; font.pixelSize: 14 }
                        Dropdown { id: sf; anchors.verticalCenter: parent.verticalCenter; width: 240; model: themeModel.screenFonts
                            current: model[themeModel.screenFontIndex()]
                            Connections { target: themeModel; function onOptionsChanged() { sf.current = sf.model[themeModel.screenFontIndex()] } }
                            onPicked: (v) => { themeModel.setScreenFont(sf.model.indexOf(v)); sf.current = v } } }
                    ThemeRow { kind: "spin"; key: "clock_font_px"; label: "Clock font height"; from: 8; to: 64 }
                    ThemeRow { kind: "spin"; key: "text_font_px"; label: "Text font height"; from: 8; to: 64 }
                    ThemeRow { kind: "spin"; key: "font_soft"; label: "Rounded (0 to 3)"; from: 0; to: 3 }
                    Row { spacing: 12; height: 38
                        Text { anchors.verticalCenter: parent.verticalCenter; width: 110; text: "Quality"; color: Theme.fg; font.pixelSize: 14 }
                        Dropdown { id: ql; anchors.verticalCenter: parent.verticalCenter; width: 240; model: themeModel.qualityNames
                            current: model[themeModel.qualityIndex()]
                            onPicked: (v) => { themeModel.setQuality(ql.model.indexOf(v)); ql.current = v } } }
                    Text { width: parent.width; wrapMode: Text.WordWrap; color: Theme.dim; font.pixelSize: 12
                        text: "Choosing your own font files, the live feed, notifications, now playing, the spectrum page and the layout editor are still in the classic app." }
                } }
        }

        // ---------------------------------------------------------------- preview and send
        ColumnLayout { Layout.fillWidth: true; Layout.alignment: Qt.AlignTop; spacing: 14
            Card { Layout.fillWidth: true
                Column { spacing: 10; width: parent.width
                    Text { text: "Preview"; color: Theme.fg; font.pixelSize: 17; font.bold: true }
                    Row { spacing: 12; height: 38
                        Text { anchors.verticalCenter: parent.verticalCenter; text: "Page"; color: Theme.fg; font.pixelSize: 14 }
                        Dropdown { id: pg; anchors.verticalCenter: parent.verticalCenter; width: 240; model: themeModel.pages; current: themeModel.pages[0]
                            Connections { target: themeModel; function onPreviewChanged() { if (pg.model.indexOf(pg.current) < 0) pg.current = pg.model[0] } }
                            onPicked: (v) => { pg.current = v; themeModel.setState("page", v) } } }
                    Rectangle { width: Math.min(parent.width, 640); height: width * 344 / 640; radius: 10; color: "#000"; clip: true
                        Image { anchors.fill: parent; cache: false; smooth: false
                            source: "image://themepreview/frame?" + themeModel.revision } }
                    Text { text: themeModel.sizeText; color: Theme.dim; font.pixelSize: 12 }
                    Row { spacing: 12; height: 38
                        Text { anchors.verticalCenter: parent.verticalCenter; text: "Battery"; color: Theme.fg; font.pixelSize: 14 }
                        GradSlider { anchors.verticalCenter: parent.verticalCenter; width: 200; from: 0; to: 100; value: 87; onMoved: (v) => themeModel.setState("battery", v) }
                    }
                    Row { spacing: 12; height: 38
                        Toggle { anchors.verticalCenter: parent.verticalCenter; checked: false; onToggled: (v) => themeModel.setState("charging", v) }
                        Text { anchors.verticalCenter: parent.verticalCenter; text: "Charging"; color: Theme.fg; font.pixelSize: 14 }
                        Toggle { anchors.verticalCenter: parent.verticalCenter; checked: false; onToggled: (v) => themeModel.setState("caps", v) }
                        Text { anchors.verticalCenter: parent.verticalCenter; text: "Caps Lock on"; color: Theme.fg; font.pixelSize: 14 }
                    }
                    Row { spacing: 12; height: 38
                        Text { anchors.verticalCenter: parent.verticalCenter; text: "Connection"; color: Theme.fg; font.pixelSize: 14 }
                        Dropdown { id: cn; anchors.verticalCenter: parent.verticalCenter; width: 160; model: themeModel.connNames; current: "USB"
                            onPicked: (v) => { cn.current = v; themeModel.setState("conn", v) } } }
                } }
            Card { Layout.fillWidth: true
                Column { spacing: 10; width: parent.width
                    Text { text: "Keyboard screen"; color: Theme.fg; font.pixelSize: 17; font.bold: true }
                    Row { spacing: 12
                        MorphButton { id: send; text: "Send theme to screen"; width: 280; enabled: themeModel.canSend
                            onClicked: { begin(); themeModel.send() } }
                        Item { width: 4; height: 1 }
                        MorphButton { id: back; text: "Back to default"; width: 190; enabled: !themeModel.busy; onClicked: themeModel.resetDefault() }
                    }
                    Text { width: parent.width; wrapMode: Text.WordWrap; color: Theme.dim; font.pixelSize: 13; text: themeModel.message }
                } }
        }
    }
}
