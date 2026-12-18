import QtQuick
import QtQuick.Dialogs
import QtQuick.Layouts
import QtQuick.Window

PageScroll {
    FileDialog { id: fontDlg; property string which: "clock"; nameFilters: ["Fonts (*.ttf *.otf)", "All files (*)"]
        onAccepted: { if (which === "screen") themeModel.setScreenFontFile(selectedFile.toString()); else themeModel.setFontFile(which, selectedFile.toString()) } }
    FileDialog { id: saveDlg; fileMode: FileDialog.SaveFile; defaultSuffix: "json"; nameFilters: ["Theme settings (*.json)"]; onAccepted: themeModel.saveTheme(selectedFile.toString()) }
    FileDialog { id: loadDlg; nameFilters: ["Theme settings (*.json)"]; onAccepted: themeModel.loadTheme(selectedFile.toString()) }
    FileDialog { id: exportDlg; fileMode: FileDialog.SaveFile; defaultSuffix: "ozt"; nameFilters: ["OpenZoom theme (*.ozt)"]; onAccepted: themeModel.exportThemeFile(selectedFile.toString()) }
    FileDialog { id: importDlg; nameFilters: ["OpenZoom theme (*.ozt)"]; onAccepted: themeModel.importThemeFile(selectedFile.toString()) }

    id: page
    // a playing preview is drawn only while it can be seen (not on another page, not in the tray, not minimised)
    readonly property bool shown: page.visible && Window.visibility !== Window.Hidden && Window.visibility !== Window.Minimized
    onShownChanged: themeModel.setPreviewShown(shown)
    Component.onCompleted: themeModel.setPreviewShown(shown)
    Connections { target: themeModel
        function onProgress(f) { send.progress = f }
        function onFinished(ok, text) { send.progress = 1; send.finish(ok ? "Sent" : "Failed", ok) }
    }
    GridLayout { id: grid
        width: parent.width
        property bool wideLayout: width >= 900
        columns: wideLayout ? 2 : 1
        columnSpacing: 14; rowSpacing: 14; uniformCellWidths: true       // two equal columns that follow the window width

        // ---------------------------------------------------------------- options
        ColumnLayout { Layout.fillWidth: true; Layout.row: grid.wideLayout ? 0 : 1; Layout.column: 0; Layout.alignment: Qt.AlignTop; spacing: 14
            Card { Layout.fillWidth: true
                Column { spacing: 8; width: parent.width
                    Text { text: "Pages on the screen"; color: Theme.fg; font.pixelSize: 17; font.bold: true }
                    Repeater { model: themeModel.pageChoices; ThemeRow { key: modelData[0]; label: modelData[1] } }
                    Text { width: parent.width; wrapMode: Text.WordWrap; color: Theme.dim; font.pixelSize: 12
                        text: "Untick a page and the screen skips it at once. The status page and the picture always stay. The app tells the screen again at every start." }
                    Text { text: "Bar colours of the spectrum page"; color: Theme.fg; font.pixelSize: 14 }
                    Row { spacing: 8; height: 38
                        Dropdown { id: sps; width: 160; model: themeModel.spectrumSets; current: themeModel.spectrumSetNow()
                            Connections { target: themeModel; function onOptionsChanged() { sps.current = themeModel.spectrumSetNow() } }
                            onPicked: (v) => { themeModel.setSpectrumSet(model.indexOf(v)); sps.current = themeModel.spectrumSetNow() } } }
                    ThemeRow { kind: "colour"; key: "sp_c1"; label: "Low" }
                    ThemeRow { kind: "colour"; key: "sp_c2"; label: "Middle" }
                    ThemeRow { kind: "colour"; key: "sp_c3"; label: "Top" }
                } }
            Card { Layout.fillWidth: true
                Column { spacing: 8; width: parent.width
                    Text { text: "System monitor page colours"; color: Theme.fg; font.pixelSize: 17; font.bold: true }
                    Row { spacing: 12; height: 38
                        Text { anchors.verticalCenter: parent.verticalCenter; width: 110; text: "Colour set"; color: Theme.fg; font.pixelSize: 14 }
                        Dropdown { id: ss; anchors.verticalCenter: parent.verticalCenter; width: 200; model: themeModel.sysSets; current: themeModel.sysSetNow()
                            Connections { target: themeModel; function onOptionsChanged() { ss.current = themeModel.sysSetNow() } }
                            onPicked: (v) => { themeModel.setSysSet(model.indexOf(v)); ss.current = themeModel.sysSetNow() } } }
                    ThemeRow { kind: "colour"; key: "sys_bg"; label: "Background" }
                    ThemeRow { kind: "colour"; key: "sys_label"; label: "Row names (CPU, GPU ...)" }
                    ThemeRow { kind: "colour"; key: "sys_text"; label: "Numbers" }
                    ThemeRow { kind: "colour"; key: "sys_good"; label: "Normal (temperatures, bars)" }
                    ThemeRow { kind: "colour"; key: "sys_warn"; label: "Getting high" }
                    ThemeRow { kind: "colour"; key: "sys_bad"; label: "Too high" }
                    ThemeRow { kind: "colour"; key: "sys_track"; label: "Empty part of the bars" }
                } }
            Card { Layout.fillWidth: true
                Column { spacing: 8; width: parent.width
                    Text { text: "Look"; color: Theme.fg; font.pixelSize: 17; font.bold: true }
                    Row { width: parent.width; spacing: 12; height: 38
                        Text { anchors.verticalCenter: parent.verticalCenter; width: 110; text: "Preset"; color: Theme.fg; font.pixelSize: 14 }
                        Dropdown { anchors.verticalCenter: parent.verticalCenter; width: Math.max(80, Math.min(240, parent.width - 110 - 12)); model: themeModel.presetNames; current: themeModel.preset; popupHeight: 340
                            onPicked: (v) => themeModel.applyPreset(v) } }
                    MorphButton { visible: themeModel.hasThemeChanges; text: "Undo my changes to this theme"; width: 270; onClicked: themeModel.undoThemeChanges() }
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
                    ThemeRow { kind: "spin"; key: "clock_scale"; label: "Clock size (6 = normal)"; from: 1; to: 8 }
                } }
            Card { Layout.fillWidth: true
                Column { spacing: 8; width: parent.width
                    Text { text: "Show items on main screen"; color: Theme.fg; font.pixelSize: 17; font.bold: true }
                    Text { width: parent.width; wrapMode: Text.WordWrap; color: Theme.dim; font.pixelSize: 12
                        text: "A switch you set stays set on every theme. On a \"My: ...\" theme (a finished file) colours, fonts, background and animation can be changed and are kept for that theme; a switch can only show what the file holds." }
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
                        Row { width: parent.width; spacing: 12; height: 38
                            Text { anchors.verticalCenter: parent.verticalCenter; width: 110; text: modelData[1]; color: Theme.fg; font.pixelSize: 13; wrapMode: Text.WordWrap }
                            Dropdown { id: sp; anchors.verticalCenter: parent.verticalCenter; width: Math.max(100, Math.min(240, parent.width - 122)); model: themeModel.spotNames; popupHeight: 300
                                current: themeModel.spot(modelData[0])
                                Connections { target: themeModel; function onOptionsChanged() { sp.current = themeModel.spot(modelData[0]) } }
                                onPicked: (v) => { themeModel.setSpot(modelData[0], v); sp.current = v } } } }
                    ThemeRow { kind: "text"; key: "label"; label: "Own text instead of Layer" }
                    ThemeRow { kind: "pick"; key: "start_page"; label: "Page after power-up"; choices: ["Status", "Picture"] }
                } }
            Card { Layout.fillWidth: true
                Column { spacing: 8; width: parent.width
                    Text { text: "Fonts"; color: Theme.fg; font.pixelSize: 17; font.bold: true }
                    Row { width: parent.width; spacing: 12; height: 38
                        Text { anchors.verticalCenter: parent.verticalCenter; width: 110; text: "Screen font"; color: Theme.fg; font.pixelSize: 14 }
                        Dropdown { id: sf; fontNames: true; anchors.verticalCenter: parent.verticalCenter; width: Math.max(80, Math.min(240, parent.width - 110 - 130 - 24)); popupHeight: 340; model: themeModel.screenFonts
                            current: themeModel.screenFontLabel()
                            Connections { target: themeModel; function onOptionsChanged() { sf.current = themeModel.screenFontLabel() } }
                            onPicked: (v) => { themeModel.setScreenFont(sf.model.indexOf(v)); sf.current = v } }
                        MorphButton { anchors.verticalCenter: parent.verticalCenter; text: "Font file..."; width: 130; onClicked: { fontDlg.which = "screen"; fontDlg.open() } } }
                    Repeater { model: [["clock", "Clock font"], ["text", "Text font"]]
                        Row { width: parent.width; spacing: 12; height: 38
                            Text { anchors.verticalCenter: parent.verticalCenter; width: 110; text: modelData[1]; color: Theme.fg; font.pixelSize: 14 }
                            Dropdown { id: fd; fontNames: true; anchors.verticalCenter: parent.verticalCenter; width: Math.max(80, Math.min(240, parent.width - 110 - 130 - 24)); popupHeight: 340; model: themeModel.fontNames
                                current: themeModel.fontLabel(modelData[0])
                                Connections { target: themeModel; function onOptionsChanged() { fd.current = themeModel.fontLabel(modelData[0]) } }
                                onPicked: (v) => { themeModel.setFont(modelData[0], v); fd.current = v } }
                            MorphButton { anchors.verticalCenter: parent.verticalCenter; text: "Font file..."; width: 130; onClicked: { fontDlg.which = modelData[0]; fontDlg.open() } } } }
                    ThemeRow { kind: "spin"; key: "clock_font_px"; label: "Clock font height"; from: 8; to: 64 }
                    ThemeRow { kind: "spin"; key: "text_font_px"; label: "Text font height"; from: 8; to: 64 }
                    ThemeRow { kind: "spin"; key: "font_soft"; label: "Rounded (0 to 3)"; from: 0; to: 3 }
                    Row { width: parent.width; spacing: 12; height: 38
                        Text { anchors.verticalCenter: parent.verticalCenter; width: 110; text: "Quality"; color: Theme.fg; font.pixelSize: 14 }
                        Dropdown { id: ql; anchors.verticalCenter: parent.verticalCenter; width: Math.max(100, Math.min(240, parent.width - 122)); model: themeModel.qualityNames
                            current: model[themeModel.qualityIndex()]
                            onPicked: (v) => { themeModel.setQuality(ql.model.indexOf(v)); ql.current = v } } }
                    Text { width: parent.width; wrapMode: Text.WordWrap; color: Theme.dim; font.pixelSize: 12
                        text: "Pick an installed font or a .ttf / .otf file. The font is drawn on this PC and only its pictures go to the screen." }
                } }
            Card { Layout.fillWidth: true
                Column { spacing: 8; width: parent.width
                    Text { text: "Theme file"; color: Theme.fg; font.pixelSize: 17; font.bold: true }
                    Flow { width: parent.width; spacing: 8
                        MorphButton { text: "Save theme to file..."; width: 220; onClicked: saveDlg.open() }
                        MorphButton { text: "Load theme from file..."; width: 230; onClicked: loadDlg.open() } }
                    Text { width: parent.width; wrapMode: Text.WordWrap; color: Theme.dim; font.pixelSize: 12
                        text: "Those two keep your settings. To share a finished theme, pictures and animation included, export it; others import the file and pick it under Preset (\"My: ...\"). A theme holds the pictures in it, so share only what you may." }
                    Flow { width: parent.width; spacing: 8
                        MorphButton { text: "Export theme to share..."; width: 240; onClicked: exportDlg.open() }
                        MorphButton { text: "Import a theme..."; width: 200; onClicked: importDlg.open() } }
                } }
            Card { Layout.fillWidth: true
                Column { id: lay; spacing: 8; width: parent.width
                    property var vals: themeModel.layoutValues()
                    Connections { target: themeModel; function onLayoutChanged() { lay.vals = themeModel.layoutValues() } }
                    Text { text: "Layout"; color: Theme.fg; font.pixelSize: 17; font.bold: true }
                    Text { width: parent.width; wrapMode: Text.WordWrap; color: Theme.dim; font.pixelSize: 12
                        text: "Click a part in the preview (or choose it here) and drag it, or set its place with the numbers. Works on the status page and the theme's own pages; the built-in pages (weather, notifications...) are fixed." }
                    Dropdown { id: lp; width: Math.min(360, parent.width); popupHeight: 300; model: themeModel.layoutList.map(function (e) { return e[1] })
                        current: { var l = themeModel.layoutList.filter(function (e) { return e[0] === themeModel.layoutSelected }); return l.length ? l[0][1] : "Choose a part" }
                        onPicked: (v) => themeModel.layoutSelect(themeModel.layoutList[model.indexOf(v)][0]) }
                    Flow { width: parent.width; spacing: 10; enabled: themeModel.layoutSelected !== ""
                        Row { spacing: 8; height: 38
                            Text { anchors.verticalCenter: parent.verticalCenter; text: "Across"; color: Theme.dim; font.pixelSize: 13 }
                            SpinField { anchors.verticalCenter: parent.verticalCenter; from: 0; to: 319; value: lay.vals.x; onEdited: (v) => themeModel.layoutEdit("x", v) } }
                        Row { spacing: 8; height: 38
                            Text { anchors.verticalCenter: parent.verticalCenter; text: "Down"; color: Theme.dim; font.pixelSize: 13 }
                            SpinField { anchors.verticalCenter: parent.verticalCenter; from: 0; to: 171; value: lay.vals.y; onEdited: (v) => themeModel.layoutEdit("y", v) } }
                        Row { spacing: 8; height: 38
                            Text { anchors.verticalCenter: parent.verticalCenter; text: "Size"; color: Theme.dim; font.pixelSize: 13 }
                            SpinField { anchors.verticalCenter: parent.verticalCenter; from: 1; to: 8; value: lay.vals.scale; onEdited: (v) => themeModel.layoutEdit("scale", v) } } }
                    SettingToggle { text: "Hide it"; enabled: themeModel.layoutSelected !== ""; checked: lay.vals.hide; onToggled: (v) => themeModel.layoutEdit("hide", v) }
                    Row { spacing: 8; height: 38; enabled: themeModel.layoutSelected !== ""
                        Text { anchors.verticalCenter: parent.verticalCenter; text: "Colour"; color: Theme.dim; font.pixelSize: 13 }
                        Field { id: lc; anchors.verticalCenter: parent.verticalCenter; width: 110; text: lay.vals.fg; placeholder: "#rrggbb" }
                        MorphButton { anchors.verticalCenter: parent.verticalCenter; text: "Apply"; width: 90; onClicked: themeModel.layoutEdit("fg", lc.text) } }
                    Flow { width: parent.width; spacing: 8
                        MorphButton { text: "Reset this"; width: 130; enabled: themeModel.layoutSelected !== ""; onClicked: themeModel.layoutReset(false) }
                        MorphButton { text: "Reset all"; width: 130; onClicked: themeModel.layoutReset(true) } }
                } }
            Card { Layout.fillWidth: true
                Column { spacing: 10; width: parent.width
                    Text { text: "Keyboard screen"; color: Theme.fg; font.pixelSize: 17; font.bold: true }
                    Text { width: parent.width; wrapMode: Text.WordWrap; color: Theme.dim; font.pixelSize: 13; text: themeModel.fwMessage }
                    Flow { width: parent.width; spacing: 8
                        MorphButton { text: "Check now"; width: 150; onClicked: themeModel.checkFirmware(true) }
                        MorphButton { text: "Update screen firmware..."; width: 260; onClicked: { kbd.wantTab = "Firmware update"; Window.window.page = 1 } }
                        MorphButton { text: "Pair over Bluetooth"; width: 220; enabled: !updater.busy; onClicked: updater.pairBluetooth() } }
                    Text { width: parent.width; wrapMode: Text.WordWrap; color: Theme.fg; font.pixelSize: 13; visible: text !== ""; text: updater.pairText }
                    SettingRow { key: "screen_bluetooth"; label: "Use Bluetooth when the cable is not connected (pair first)"; height: 52 }
                    SettingRow { key: "screen_update_check"; label: "Look on GitHub once a day for a newer screen firmware (only a notice)"; height: 52 }
                    Row { spacing: 12
                        MorphButton { id: back; text: "Back to default"; width: 190; enabled: !themeModel.busy; onClicked: themeModel.resetDefault() }
                    }
                    Text { width: parent.width; wrapMode: Text.WordWrap; color: Theme.dim; font.pixelSize: 13; text: themeModel.message }
                } }
        }

        // ---------------------------------------------------------------- preview and send
        ColumnLayout { id: pvCol; property real ty: grid.wideLayout ? Math.max(0, Math.min(page.contentY, grid.height - height)) : 0; transform: Translate { y: pvCol.ty } Layout.fillWidth: true; Layout.row: 0; Layout.column: grid.wideLayout ? 1 : 0; Layout.alignment: Qt.AlignTop; spacing: 14
            Card { Layout.fillWidth: true
                Column { spacing: 10; width: parent.width
                    Text { text: "Preview"; color: Theme.fg; font.pixelSize: 17; font.bold: true }
                    Row { spacing: 12; height: 38
                        Text { anchors.verticalCenter: parent.verticalCenter; text: "Page"; color: Theme.fg; font.pixelSize: 14 }
                        Dropdown { id: pg; anchors.verticalCenter: parent.verticalCenter; width: 240; model: themeModel.pages; current: themeModel.pages[0]
                            Connections { target: themeModel; function onPreviewChanged() { if (pg.model.indexOf(pg.current) < 0) pg.current = pg.model[0] } }
                            onPicked: (v) => { pg.current = v; themeModel.setState("page", v) } } }
                    Rectangle { width: parent.width; height: width * 344 / 640;      // the picture grows and shrinks with the column
                         radius: 10; color: "#000"; clip: true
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
                        GradSlider { id: batt; anchors.verticalCenter: parent.verticalCenter; width: 200; from: 0; to: 100; value: 87; onMoved: (v) => { batt.value = v; themeModel.setState("battery", v) } }
                    }
                    Row { spacing: 12; height: 38
                        Toggle { id: chg; anchors.verticalCenter: parent.verticalCenter; checked: false; onToggled: (v) => { chg.checked = v; themeModel.setState("charging", v) } }
                        Text { anchors.verticalCenter: parent.verticalCenter; text: "Charging"; color: Theme.fg; font.pixelSize: 14 }
                        Toggle { id: cps; anchors.verticalCenter: parent.verticalCenter; checked: false; onToggled: (v) => { cps.checked = v; themeModel.setState("caps", v) } }
                        Text { anchors.verticalCenter: parent.verticalCenter; text: "Caps Lock on"; color: Theme.fg; font.pixelSize: 14 }
                    }
                    Row { spacing: 12; height: 38
                        Text { anchors.verticalCenter: parent.verticalCenter; text: "Connection"; color: Theme.fg; font.pixelSize: 14 }
                        Dropdown { id: cn; anchors.verticalCenter: parent.verticalCenter; width: 160; model: themeModel.connNames; current: "USB"
                            onPicked: (v) => { cn.current = v; themeModel.setState("conn", v) } } }
                    MorphButton { id: send; text: "Send theme to screen"; width: parent.width; enabled: themeModel.canSend
                        onClicked: { begin(); themeModel.send() } }
                } }
        }
    }
}
