import QtQuick
import QtQuick.Dialogs

Page {
    id: page
    objectName: "themePage"
    title: "Screen theme"
    lead: "How the status page of the keyboard's screen looks. Change it here, then send it."
    readonly property bool side: grid.width >= 860
    FileDialog { id: fontDlg; property string which: "clock"; nameFilters: ["Fonts (*.ttf *.otf)", "All files (*)"]
        onAccepted: { if (which === "screen") themeModel.setScreenFontFile(selectedFile.toString()); else themeModel.setFontFile(which, selectedFile.toString()) } }
    FileDialog { id: saveDlg; fileMode: FileDialog.SaveFile; defaultSuffix: "json"; nameFilters: ["Theme settings (*.json)"]; onAccepted: themeModel.saveTheme(selectedFile.toString()) }
    FileDialog { id: loadDlg; nameFilters: ["Theme settings (*.json)"]; onAccepted: themeModel.loadTheme(selectedFile.toString()) }
    FileDialog { id: exportDlg; fileMode: FileDialog.SaveFile; defaultSuffix: "ozt"; nameFilters: ["OpenZoom theme (*.ozt)"]; onAccepted: themeModel.exportThemeFile(selectedFile.toString()) }
    FileDialog { id: importDlg; nameFilters: ["OpenZoom theme (*.ozt)"]; onAccepted: themeModel.importThemeFile(selectedFile.toString()) }
    Connections { target: themeModel
        function onProgress(f) { send.progress = f }
        function onFinished(ok, text) { send.progress = 1; send.finish(ok ? "Sent" : "Failed", ok) } }
    component FontRow: SetRow { id: fr; property string which; property var names; property string now
        signal chosen(string v)
        Dropdown { fontNames: true; width: 180; popupHeight: 340; model: fr.names; current: fr.now; onPicked: (v) => fr.chosen(v) }
        MorphButton { text: "File..."; onClicked: { fontDlg.which = fr.which; fontDlg.open() } } }

    Item { id: grid; width: parent.width; height: page.side ? Math.max(opts.height, pv.height) : pv.height + opts.height + 20
        Column { id: pv; x: page.side ? parent.width - width : 0; width: page.side ? 380 : parent.width; spacing: 10
            y: page.side ? Math.max(0, Math.min(page.contentY - page.start, grid.height - height)) : 0           // stays in view
            ThemePreview { drag: true }
            MorphButton { id: send; objectName: "sendTheme"; text: "Send theme to screen"; primary: true; width: parent.width; enabled: themeModel.canSend; onClicked: { begin(); themeModel.send() } }
            Say { text: themeModel.message }
            Say { text: themeModel.sizeText; font.pixelSize: Theme.fs(12) }
            Fold { title: "Try it out"; sub: "Only in this preview"
                body: Column {
                    SettingToggle { text: "Play the animations"; checked: themeModel.playing; onToggled: (v) => themeModel.setPlaying(v) }
                    LabeledSlider { id: batt; label: "Battery"; to: 100; value: 87; unit: " %"; onMoved: (v) => { batt.value = v; themeModel.setState("battery", v) } }
                    SettingToggle { id: chg; text: "Charging"; onToggled: (v) => { chg.checked = v; themeModel.setState("charging", v) } }
                    SettingToggle { id: cps; text: "Caps Lock on"; onToggled: (v) => { cps.checked = v; themeModel.setState("caps", v) } }
                    SetRow { text: "Connection"; Dropdown { id: cn; width: 140; model: themeModel.connNames; current: "USB"; onPicked: (v) => { cn.current = v; themeModel.setState("conn", v) } } } } } }

        Column { id: opts; y: page.side ? 0 : pv.height + 20; width: page.side ? parent.width - 420 : parent.width
            Section { title: "Look"; line: !page.side; wide: true
                SetRow { text: "Preset"; Dropdown { objectName: "preset"; width: 240; model: themeModel.presetNames; current: themeModel.preset; popupHeight: 340; onPicked: (v) => themeModel.applyPreset(v) } }
                SetRow { visible: themeModel.hasThemeChanges; text: "You changed this theme"; MorphButton { text: "Undo my changes"; onClicked: themeModel.undoThemeChanges() } }
                ThemeRow { key: "motion"; label: "Motion" }
                ThemeRow { kind: "pick"; key: "text_size"; label: "Text size"; choices: themeModel.textSizes }
                ThemeRow { key: "big_clock"; label: "Large clock" }
                Say { visible: themeModel.design !== ""; topPadding: 6; text: themeModel.design + " is a picture design: it has its own colours and fonts, so the colour, background and font settings below do not change it (the screen font does)." } }
            Section { title: "Clock"; wide: true
                ThemeRow { key: "hour12"; label: "12-hour" }
                ThemeRow { key: "ampm"; label: "AM / PM" }
                ThemeRow { key: "seconds"; label: "Seconds" }
                ThemeRow { kind: "spin"; key: "clock_scale"; label: "Clock size"; sub: "6 is normal"; from: 1; to: 8 } }
            Section { title: "What it shows"; wide: true; note: "A switch stays set on every theme. On a \"My: ...\" theme (a finished file) it can only show what the file holds."
                ThemeRow { key: "show_conn"; label: "Connection" }
                ThemeRow { key: "show_battery_text"; label: "Battery %" }
                ThemeRow { key: "show_battery_icon"; label: "Battery icon" }
                ThemeRow { key: "show_layer"; label: "Layer" }
                ThemeRow { key: "show_os"; label: "System (WIN / MAC)" }
                ThemeRow { key: "show_caps"; label: "Caps Lock badge" }
                ThemeRow { key: "show_date"; label: "Date" }
                ThemeRow { key: "show_weekday"; label: "Weekday" }
                ThemeRow { kind: "pick"; key: "date_format"; label: "Date format"; choices: themeModel.dateFormats }
                Repeater { model: [["spot_top", "Extra value at the top, by the battery"], ["spot_mid", "Extra value below the clock"], ["spot_low", "Extra value at the bottom"]]
                    SetRow { text: modelData[1]; line: true
                        Dropdown { id: sp; width: 200; model: themeModel.spotNames; popupHeight: 300; current: themeModel.spot(modelData[0])
                            Connections { target: themeModel; function onOptionsChanged() { sp.current = themeModel.spot(modelData[0]) } }
                            onPicked: (v) => { themeModel.setSpot(modelData[0], v); sp.current = v } } } }
                ThemeRow { kind: "text"; key: "label"; label: "Own text instead of Layer" }
                ThemeRow { kind: "pick"; key: "start_page"; label: "Page after power-up"; choices: ["Status", "Picture"] } }
            Item { width: 1; height: 4 }
            Fold { title: "Colours"
                body: Column { Repeater { model: themeModel.colours; ThemeRow { kind: "colour"; key: modelData[0]; label: modelData[1]; line: index > 0 } } } }
            Fold { title: "Background and animation"; sub: "Animations run on the screen itself"
                body: Column {
                    ThemeRow { kind: "pick"; key: "back_kind"; label: "Background"; choices: themeModel.backgroundNames }
                    ThemeRow { kind: "pick"; key: "clock_anim"; label: "Clock animation"; choices: themeModel.animationNames }
                    ThemeRow { kind: "pick"; key: "text_anim"; label: "Text animation"; choices: themeModel.animationNames }
                    ThemeRow { kind: "pick"; key: "bars_anim"; label: "Edge bars"; choices: themeModel.animationNames }
                    ThemeRow { key: "bars"; label: "Coloured bars along the top and bottom edge" }
                    ThemeRow { kind: "spin"; key: "back_period"; label: "Pattern size (px)"; from: 2; to: 200 }
                    ThemeRow { kind: "spin"; key: "clock_anim_t"; label: "Clock cycle (0.1 s)"; from: 2; to: 200 }
                    ThemeRow { kind: "spin"; key: "bars_anim_t"; label: "Bars cycle (0.1 s)"; from: 2; to: 200 }
                    Repeater { model: themeModel.extraColours; ThemeRow { kind: "colour"; key: modelData[0]; label: modelData[1]; line: true } } } }
            Fold { title: "Fonts"; sub: "An installed font or a .ttf / .otf file. Only its pictures go to the screen."
                body: Column { id: fb
                    property int rev: 0
                    Connections { target: themeModel; function onOptionsChanged() { fb.rev++ } }
                    FontRow { text: "Screen font"; which: "screen"; names: themeModel.screenFonts; now: (fb.rev, themeModel.screenFontLabel()); onChosen: (v) => themeModel.setScreenFont(names.indexOf(v)) }
                    FontRow { text: "Clock font"; which: "clock"; names: themeModel.fontNames; now: (fb.rev, themeModel.fontLabel("clock")); onChosen: (v) => themeModel.setFont("clock", v) }
                    FontRow { text: "Text font"; which: "text"; names: themeModel.fontNames; now: (fb.rev, themeModel.fontLabel("text")); onChosen: (v) => themeModel.setFont("text", v) }
                    ThemeRow { kind: "spin"; key: "clock_font_px"; label: "Clock font height"; from: 8; to: 64 }
                    ThemeRow { kind: "spin"; key: "text_font_px"; label: "Text font height"; from: 8; to: 64 }
                    ThemeRow { kind: "spin"; key: "font_soft"; label: "Rounded (0 to 3)"; from: 0; to: 3 }
                    SetRow { text: "Quality"; Dropdown { width: 200; model: themeModel.qualityNames; current: (fb.rev, model[themeModel.qualityIndex()]); onPicked: (v) => themeModel.setQuality(model.indexOf(v)) } } } }
            Fold { title: "Layout"; sub: "Drag a part in the preview, or set its place here"
                body: Column { id: lay; spacing: 0
                    property var vals: themeModel.layoutValues()
                    readonly property bool on: themeModel.layoutSelected !== ""
                    Connections { target: themeModel; function onLayoutChanged() { lay.vals = themeModel.layoutValues() } }
                    Say { text: "Works on the status page and the theme's own pages; the built-in pages (weather, notifications...) are fixed." }
                    SetRow { text: "Part"; Dropdown { width: 240; popupHeight: 300; model: themeModel.layoutList.map(function (e) { return e[1] })
                        current: { var l = themeModel.layoutList.filter(function (e) { return e[0] === themeModel.layoutSelected }); return l.length ? l[0][1] : "Choose a part" }
                        onPicked: (v) => themeModel.layoutSelect(themeModel.layoutList[model.indexOf(v)][0]) } }
                    SetRow { text: "Across"; enabled: lay.on; SpinField { from: 0; to: 319; value: lay.vals.x; onEdited: (v) => themeModel.layoutEdit("x", v) } }
                    SetRow { text: "Down"; enabled: lay.on; SpinField { from: 0; to: 171; value: lay.vals.y; onEdited: (v) => themeModel.layoutEdit("y", v) } }
                    SetRow { text: "Size"; enabled: lay.on; SpinField { from: 1; to: 8; value: lay.vals.scale; onEdited: (v) => themeModel.layoutEdit("scale", v) } }
                    SettingToggle { text: "Hide it"; enabled: lay.on; checked: lay.vals.hide; onToggled: (v) => themeModel.layoutEdit("hide", v) }
                    SetRow { text: "Colour"; enabled: lay.on
                        Field { id: lc; width: 100; text: lay.vals.fg; placeholder: "#rrggbb" }
                        MorphButton { text: "Apply"; onClicked: themeModel.layoutEdit("fg", lc.text) } }
                    SetRow { text: "Back to the theme's own place"
                        MorphButton { text: "This part"; enabled: lay.on; onClicked: themeModel.layoutReset(false) }
                        MorphButton { text: "All parts"; onClicked: themeModel.layoutReset(true) } } } }
            Fold { title: "Theme file"; sub: "Save, share or import a theme, or go back to the built-in look"
                body: Column {
                    SetRow { text: "Your settings"; sub: "Only the settings, for yourself"
                        MorphButton { text: "Save..."; onClicked: saveDlg.open() }
                        MorphButton { text: "Load..."; onClicked: loadDlg.open() } }
                    SetRow { text: "A finished theme to share"; sub: "Pictures and animation included, so share only what you may. An imported one is under Preset (\"My: ...\")."
                        MorphButton { text: "Export..."; onClicked: exportDlg.open() }
                        MorphButton { text: "Import..."; onClicked: importDlg.open() } }
                    SetRow { text: "The screen's built-in look"; HoldButton { text: "Back to default"; enabled: !themeModel.busy; onConfirmed: themeModel.resetDefault() } } } }
        }
    }
}
