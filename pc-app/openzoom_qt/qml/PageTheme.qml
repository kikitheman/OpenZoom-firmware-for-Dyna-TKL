import QtQuick
import QtQuick.Dialogs
import QtQuick.Layouts
import QtQuick.Window

PageScroll {
    FileDialog { id: fontDlg; property string which: "clock"; nameFilters: ["Fonts (*.ttf *.otf)", "All files (*)"]
        onAccepted: { if (which === "screen") themeModel.setScreenFontFile(selectedFile.toString()); else themeModel.setFontFile(which, selectedFile.toString()) } }
    FileDialog { id: saveDlg; fileMode: FileDialog.SaveFile; defaultSuffix: "json"; nameFilters: ["Theme settings (*.json)"]; onAccepted: themeModel.saveTheme(selectedFile.toString()) }
    FileDialog { id: loadDlg; nameFilters: ["Theme settings (*.json)"]; onAccepted: themeModel.loadTheme(selectedFile.toString()) }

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
                    Connections { target: themeModel; function onExtrasChanged() { br.value = themeModel.brightness } }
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
                        Dropdown { id: sf; anchors.verticalCenter: parent.verticalCenter; width: 240; popupHeight: 340; model: themeModel.screenFonts
                            current: themeModel.screenFontLabel()
                            Connections { target: themeModel; function onOptionsChanged() { sf.current = themeModel.screenFontLabel() } }
                            onPicked: (v) => { themeModel.setScreenFont(sf.model.indexOf(v)); sf.current = v } }
                        MorphButton { anchors.verticalCenter: parent.verticalCenter; text: "Font file..."; width: 130; onClicked: { fontDlg.which = "screen"; fontDlg.open() } } }
                    Repeater { model: [["clock", "Clock font"], ["text", "Text font"]]
                        Row { spacing: 12; height: 38
                            Text { anchors.verticalCenter: parent.verticalCenter; width: 110; text: modelData[1]; color: Theme.fg; font.pixelSize: 14 }
                            Dropdown { id: fd; anchors.verticalCenter: parent.verticalCenter; width: 240; popupHeight: 340; model: themeModel.fontNames
                                current: themeModel.fontLabel(modelData[0])
                                Connections { target: themeModel; function onOptionsChanged() { fd.current = themeModel.fontLabel(modelData[0]) } }
                                onPicked: (v) => { themeModel.setFont(modelData[0], v); fd.current = v } }
                            MorphButton { anchors.verticalCenter: parent.verticalCenter; text: "Font file..."; width: 130; onClicked: { fontDlg.which = modelData[0]; fontDlg.open() } } } }
                    ThemeRow { kind: "spin"; key: "clock_font_px"; label: "Clock font height"; from: 8; to: 64 }
                    ThemeRow { kind: "spin"; key: "text_font_px"; label: "Text font height"; from: 8; to: 64 }
                    ThemeRow { kind: "spin"; key: "font_soft"; label: "Rounded (0 to 3)"; from: 0; to: 3 }
                    Row { spacing: 12; height: 38
                        Text { anchors.verticalCenter: parent.verticalCenter; width: 110; text: "Quality"; color: Theme.fg; font.pixelSize: 14 }
                        Dropdown { id: ql; anchors.verticalCenter: parent.verticalCenter; width: 240; model: themeModel.qualityNames
                            current: model[themeModel.qualityIndex()]
                            onPicked: (v) => { themeModel.setQuality(ql.model.indexOf(v)); ql.current = v } } }
                    Text { width: parent.width; wrapMode: Text.WordWrap; color: Theme.dim; font.pixelSize: 12
                        text: "Pick an installed font or a .ttf / .otf file. The font is drawn on this PC and only its pictures go to the screen." }
                } }
            Card { Layout.fillWidth: true
                Column { spacing: 8; width: parent.width
                    Text { text: "Theme file"; color: Theme.fg; font.pixelSize: 17; font.bold: true }
                    Row { spacing: 8
                        MorphButton { text: "Save theme to file..."; width: 220; onClicked: saveDlg.open() }
                        MorphButton { text: "Load theme from file..."; width: 230; onClicked: loadDlg.open() } }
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
                            source: "image://themepreview/frame?" + themeModel.revision }
                        MouseArea { anchors.fill: parent
                            onPressed: (m) => themeModel.layoutPress(m.x / width, m.y / height)
                            onPositionChanged: (m) => { if (pressed) themeModel.layoutDrag(m.x / width, m.y / height) }
                            onReleased: themeModel.layoutRelease() } }
                    SettingToggle { text: "Play animations in the preview"; checked: themeModel.playing; onToggled: (v) => themeModel.setPlaying(v) }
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
                Column { id: lay; spacing: 8; width: parent.width
                    property var vals: themeModel.layoutValues()
                    Connections { target: themeModel; function onLayoutChanged() { lay.vals = themeModel.layoutValues() } }
                    Text { text: "Layout"; color: Theme.fg; font.pixelSize: 17; font.bold: true }
                    Text { width: parent.width; wrapMode: Text.WordWrap; color: Theme.dim; font.pixelSize: 12
                        text: "Click a part in the preview (or choose it here) and drag it, or set its place with the numbers. Works on the status page and the theme's own pages; the built-in pages (weather, notifications...) are fixed." }
                    Dropdown { id: lp; width: 360; popupHeight: 300; model: themeModel.layoutList.map(function (e) { return e[1] })
                        current: { var l = themeModel.layoutList.filter(function (e) { return e[0] === themeModel.layoutSelected }); return l.length ? l[0][1] : "Choose a part" }
                        onPicked: (v) => themeModel.layoutSelect(themeModel.layoutList[model.indexOf(v)][0]) }
                    Row { spacing: 10; height: 38; enabled: themeModel.layoutSelected !== ""
                        Text { anchors.verticalCenter: parent.verticalCenter; text: "Across"; color: Theme.dim; font.pixelSize: 13 }
                        SpinField { anchors.verticalCenter: parent.verticalCenter; from: 0; to: 319; value: lay.vals.x; onEdited: (v) => themeModel.layoutEdit("x", v) }
                        Text { anchors.verticalCenter: parent.verticalCenter; text: "Down"; color: Theme.dim; font.pixelSize: 13 }
                        SpinField { anchors.verticalCenter: parent.verticalCenter; from: 0; to: 171; value: lay.vals.y; onEdited: (v) => themeModel.layoutEdit("y", v) }
                        Text { anchors.verticalCenter: parent.verticalCenter; text: "Size"; color: Theme.dim; font.pixelSize: 13 }
                        SpinField { anchors.verticalCenter: parent.verticalCenter; from: 1; to: 8; value: lay.vals.scale; onEdited: (v) => themeModel.layoutEdit("scale", v) } }
                    SettingToggle { text: "Hide it"; enabled: themeModel.layoutSelected !== ""; checked: lay.vals.hide; onToggled: (v) => themeModel.layoutEdit("hide", v) }
                    Row { spacing: 8; height: 38; enabled: themeModel.layoutSelected !== ""
                        Text { anchors.verticalCenter: parent.verticalCenter; text: "Colour"; color: Theme.dim; font.pixelSize: 13 }
                        Field { id: lc; anchors.verticalCenter: parent.verticalCenter; width: 110; text: lay.vals.fg; placeholder: "#rrggbb" }
                        MorphButton { anchors.verticalCenter: parent.verticalCenter; text: "Apply"; width: 90; onClicked: themeModel.layoutEdit("fg", lc.text) } }
                    Row { spacing: 8
                        MorphButton { text: "Reset this"; width: 130; enabled: themeModel.layoutSelected !== ""; onClicked: themeModel.layoutReset(false) }
                        MorphButton { text: "Reset all"; width: 130; onClicked: themeModel.layoutReset(true) } }
                } }
            Card { Layout.fillWidth: true
                Column { spacing: 10; width: parent.width
                    Text { text: "Keyboard screen"; color: Theme.fg; font.pixelSize: 17; font.bold: true }
                    Text { width: parent.width; wrapMode: Text.WordWrap; color: Theme.dim; font.pixelSize: 13; text: themeModel.fwMessage }
                    Row { spacing: 8
                        MorphButton { text: "Check now"; width: 150; onClicked: themeModel.checkFirmware(true) }
                        MorphButton { text: "Update screen firmware..."; width: 260; onClicked: { kbd.wantTab = "Firmware update"; Window.window.page = 1 } } }
                    SettingToggle { text: "Look on GitHub once a day for a newer screen firmware (only a notice)"; height: 52
                        checked: backend.get("screen_update_check"); onToggled: (v) => backend.set("screen_update_check", v) }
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
