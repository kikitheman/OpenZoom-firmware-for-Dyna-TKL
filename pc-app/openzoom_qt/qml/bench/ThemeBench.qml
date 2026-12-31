import QtQuick
import QtQuick.Dialogs

// How the status page of the keyboard's screen looks: changed here, seen at once, then sent.
Pad {
    id: p
    small: true
    property string said: ""                    // what became of the last sending
    property bool ok: true
    property real part: -1                      // how much of the theme is on its way
    readonly property bool sending: part >= 0
    side: ["Look", "What it shows", "Colours", "Movement", "Fonts", "Layout", "Theme file", "Try it out"]
    FileDialog { id: fontDlg; property string which: "clock"; nameFilters: ["Fonts (*.ttf *.otf)", "All files (*)"]
        onAccepted: { if (which === "screen") themeModel.setScreenFontFile(selectedFile.toString()); else themeModel.setFontFile(which, selectedFile.toString()) } }
    FileDialog { id: saveDlg; fileMode: FileDialog.SaveFile; defaultSuffix: "json"; nameFilters: ["Theme settings (*.json)"]; onAccepted: themeModel.saveTheme(selectedFile.toString()) }
    FileDialog { id: loadDlg; nameFilters: ["Theme settings (*.json)"]; onAccepted: themeModel.loadTheme(selectedFile.toString()) }
    FileDialog { id: exportDlg; fileMode: FileDialog.SaveFile; defaultSuffix: "ozt"; nameFilters: ["OpenZoom theme (*.ozt)"]; onAccepted: themeModel.exportThemeFile(selectedFile.toString()) }
    FileDialog { id: importDlg; nameFilters: ["OpenZoom theme (*.ozt)"]; onAccepted: themeModel.importThemeFile(selectedFile.toString()) }
    Connections { target: themeModel; function onProgress(f) { p.part = f } function onFinished(ok, text) { p.part = -1; p.ok = ok; p.said = ok ? "Sent" : "Not sent"; gone.restart() } }
    Timer { id: gone; interval: 3000; onTriggered: p.said = "" }

    aside: Component { Scr { drag: p.at === 5
        Send { objectName: "sendTheme"; text: p.said !== "" ? p.said : parent.width < 330 ? "Send" : "Send to the screen"; part: p.part; busy: p.sending; enabled: (themeModel.canSend && board.link === "on") || p.sending; onClicked: if (!p.sending) { p.part = 0; themeModel.send() } } } }
    corner: Component { Tx { width: Math.min(implicitWidth, 520); height: 24; verticalAlignment: Text.AlignVCenter; elide: Text.ElideRight; color: p.said !== "" && !p.ok ? Ui.bad : Ui.dim; font.pixelSize: Ui.small; text: themeModel.message !== "" ? themeModel.message : themeModel.sizeText } }

    component FontRow: Line { id: fr; property string which; property var names; property string now; signal chosen(string v)
        Drop { width: 170; fontNames: true; label: fr.text; model: fr.names; current: fr.now; onPicked: (v) => fr.chosen(v) }
        Btn { text: "File..."; onClicked: { fontDlg.which = fr.which; fontDlg.open() } } }

    Leaf { here: p.at === 0
        Two { a: Group { title: "Theme"; note: themeModel.milled ? "The clock that is built into the screen, 24 hours, with date and weather. The metal follows the look of the other pages: Glass is silver, Calm is gunmetal." : themeModel.design !== "" ? themeModel.design + " is a picture design: it has its own colours and fonts. Of the font settings only the screen font counts." : ""
                Line { text: "Preset"; Drop { objectName: "preset"; width: 210; label: "Preset"; model: themeModel.presetNames; current: themeModel.preset; onPicked: (v) => themeModel.applyPreset(v) } }
                Line { text: "More themes"; sub: "About 33 MB from GitHub"; Btn { objectName: "getThemes"; text: themeModel.themesBusy ? "Downloading..." : "Download"; enabled: !themeModel.themesBusy; onClicked: themeModel.downloadThemes() } }
                Line { visible: themeModel.hasThemeChanges; text: "You changed this theme"; Btn { objectName: "undoTheme"; text: "Undo my changes"; onClicked: themeModel.undoThemeChanges() } }
                Line { visible: themeModel.milled; text: "Metal"; Drop { objectName: "metal"; width: 210; label: "Metal"; model: ["Silver", "Gunmetal"]; current: model[themeModel.metal]; onPicked: (v) => themeModel.set("bp_look", v === "Gunmetal" ? 2 : 1) } }
                Opt { visible: !themeModel.milled; key: "motion"; text: "Motion" }
                Opt { visible: !themeModel.milled; kind: "pick"; key: "text_size"; text: "Text size"; choices: themeModel.textSizes } }
            b: Group { title: "Clock"; visible: !themeModel.milled
                Opt { key: "big_clock"; text: "Large clock" }
                Opt { kind: "spin"; key: "clock_scale"; text: "Clock size"; sub: "6 is normal"; low: 1; high: 8 }
                Opt { key: "hour12"; text: "12-hour" }
                Opt { key: "ampm"; text: "AM / PM" }
                Opt { key: "seconds"; text: "Seconds" } } } }
    Leaf { here: p.at === 1
        Two { a: Group { title: "On the status page"; note: "A switch stays set on every theme. A \"My: ...\" theme can only show what its file holds."
                Opt { key: "show_conn"; text: "Connection" }
                Opt { key: "show_battery_text"; text: "Battery %" }
                Opt { key: "show_battery_icon"; text: "Battery icon" }
                Opt { key: "show_layer"; text: "Layer" }
                Opt { kind: "text"; key: "label"; text: "Own text instead of Layer" }
                Opt { key: "show_os"; text: "System (WIN / MAC)" }
                Opt { key: "show_caps"; text: "Caps Lock badge" } }
            b: [Group { title: "Date"
                    Opt { key: "show_date"; text: "Date" }
                    Opt { key: "show_weekday"; text: "Weekday" }
                    Opt { kind: "pick"; key: "date_format"; text: "Date format"; choices: themeModel.dateFormats } },
                Group { title: "Extra values"
                    Repeater { model: [["spot_top", "At the top, by the battery"], ["spot_mid", "Below the clock"], ["spot_low", "At the bottom"]]
                        Line { text: modelData[1]
                            Drop { id: sp; width: 176; label: modelData[1]; model: themeModel.spotNames; current: themeModel.spot(modelData[0])
                                Connections { target: themeModel; function onOptionsChanged() { sp.current = themeModel.spot(modelData[0]) } }
                                onPicked: (v) => { themeModel.setSpot(modelData[0], v); sp.current = v } } } }
                    Opt { kind: "pick"; key: "start_page"; text: "Page after power-up"; choices: ["Status", "Picture"] } }] } }
    Leaf { here: p.at === 2
        Two { id: cols; readonly property var all: themeModel.colours; readonly property int half: Math.ceil(all.length / 2)
            a: Repeater { model: cols.all.slice(0, cols.half); Opt { kind: "colour"; key: modelData[0]; text: modelData[1] } }
            b: Repeater { model: cols.all.slice(cols.half); Opt { kind: "colour"; key: modelData[0]; text: modelData[1] } } } }
    Leaf { here: p.at === 3
        Two { a: Group { title: "Movement"; note: "Runs on the screen itself."
                Opt { kind: "pick"; key: "clock_anim"; text: "Clock"; choices: themeModel.animationNames }
                Opt { kind: "spin"; key: "clock_anim_t"; text: "Clock, one round"; low: 2; high: 200; unit: "0.1 s" }
                Opt { kind: "pick"; key: "text_anim"; text: "Text"; choices: themeModel.animationNames }
                Opt { key: "bars"; text: "Coloured bars at the top and bottom edge" }
                Opt { kind: "pick"; key: "bars_anim"; text: "Edge bars"; choices: themeModel.animationNames }
                Opt { kind: "spin"; key: "bars_anim_t"; text: "Edge bars, one round"; low: 2; high: 200; unit: "0.1 s" } }
            b: Group { title: "Background"
                Opt { kind: "pick"; key: "back_kind"; text: "Background"; choices: themeModel.backgroundNames }
                Opt { kind: "spin"; key: "back_period"; text: "Pattern size"; low: 2; high: 200; unit: "px" }
                Repeater { model: themeModel.extraColours; Opt { kind: "colour"; key: modelData[0]; text: modelData[1] } } } } }
    Leaf { here: p.at === 4
        Two { id: fb; property int rev: 0
            Connections { target: themeModel; function onOptionsChanged() { fb.rev++ } }
            a: Group { title: "Fonts"; note: "An installed font or a .ttf / .otf file. Only its pictures go to the screen."
                FontRow { text: "Screen"; which: "screen"; names: themeModel.screenFonts; now: (fb.rev, themeModel.screenFontLabel()); onChosen: (v) => themeModel.setScreenFont(names.indexOf(v)) }
                FontRow { text: "Clock"; which: "clock"; names: themeModel.fontNames; now: (fb.rev, themeModel.fontLabel("clock")); onChosen: (v) => themeModel.setFont("clock", v) }
                FontRow { text: "Text"; which: "text"; names: themeModel.fontNames; now: (fb.rev, themeModel.fontLabel("text")); onChosen: (v) => themeModel.setFont("text", v) } }
            b: Group { title: "Size and shape"
                Opt { kind: "spin"; key: "clock_font_px"; text: "Clock, height"; low: 8; high: 64; unit: "px" }
                Opt { kind: "spin"; key: "text_font_px"; text: "Text, height"; low: 8; high: 64; unit: "px" }
                Opt { kind: "spin"; key: "font_soft"; text: "Rounded"; sub: "0 to 3"; low: 0; high: 3 }
                Line { text: "Quality"; Drop { width: 176; label: "Quality"; model: themeModel.qualityNames; current: (fb.rev, model[themeModel.qualityIndex()]); onPicked: (v) => themeModel.setQuality(model.indexOf(v)) } } } } }
    Leaf { here: p.at === 5
        Two { id: lay; property var vals: themeModel.layoutValues(); readonly property bool on: themeModel.layoutSelected !== ""
            Connections { target: themeModel; function onLayoutChanged() { lay.vals = themeModel.layoutValues() } }
            a: Group { title: "Part"; note: "Drag a part on the large screen, or set its place here. Works on the status page and the theme's own pages; weather, notifications and the like are fixed."
                Line { text: "Part"; Drop { objectName: "layoutPart"; width: 210; label: "Part"; model: themeModel.layoutList.map(function (e) { return e[1] })
                    current: { var l = themeModel.layoutList.filter(function (e) { return e[0] === themeModel.layoutSelected }); return l.length ? l[0][1] : "Choose a part" }
                    onPicked: (v) => themeModel.layoutSelect(themeModel.layoutList[model.indexOf(v)][0]) } }
                Line { text: "Back to the theme's own place"; Btn { text: "This part"; enabled: lay.on; onClicked: themeModel.layoutReset(false) } Btn { text: "All parts"; onClicked: themeModel.layoutReset(true) } } }
            b: Group { title: "Its place"; enabled: lay.on
                Line { text: "Across"; Num { label: "Across"; from: 0; to: 319; value: lay.vals.x; onEdited: (v) => themeModel.layoutEdit("x", v) } }
                Line { text: "Down"; Num { label: "Down"; from: 0; to: 171; value: lay.vals.y; onEdited: (v) => themeModel.layoutEdit("y", v) } }
                Line { text: "Size"; Num { label: "Size"; from: 1; to: 8; value: lay.vals.scale; onEdited: (v) => themeModel.layoutEdit("scale", v) } }
                Line { text: "Colour"; Dye { label: "Colour of this part"; colour: /^#[0-9a-fA-F]{6}$/.test(String(lay.vals.fg)) ? lay.vals.fg : "#ffffff"; onPicked: (c) => themeModel.layoutEdit("fg", c) } }
                LineFlip { text: "Hide it"; on: lay.vals.hide === true; onToggled: (v) => themeModel.layoutEdit("hide", v) } } } }
    Leaf { here: p.at === 6
        Two { a: Group { title: "Your settings"; note: "Only the settings, for yourself."
                Row { spacing: 8; topPadding: 4; Btn { text: "Save..."; onClicked: saveDlg.open() } Btn { text: "Load..."; onClicked: loadDlg.open() } }
                Item { width: 1; height: 24 }
                Line { text: "The screen's built-in look"; Hold { text: "Hold to go back"; enabled: !themeModel.busy; onConfirmed: themeModel.resetDefault() } } }
            b: Group { title: "A finished theme to share"; note: "Pictures and movement included, so share only what you may. An imported one is under Look, Preset (\"My: ...\")."
                Row { spacing: 8; topPadding: 4; Btn { text: "Export..."; onClicked: exportDlg.open() } Btn { objectName: "importTheme"; text: "Import..."; onClicked: importDlg.open() } } } } }
    Leaf { here: p.at === 7
        Two { a: Group { title: "Try it out"; note: "Only in the app, nothing is sent."
                LineFlip { text: "Play the movement"; sub: "On the drawn keyboard too. Pauses while the window is minimised"; on: themeModel.playing; onToggled: (v) => themeModel.setPlaying(v) }
                LineSlide { id: batt; rule: true; text: "Battery"; to: 100; value: 87; unit: " %"; onMoved: (v) => themeModel.setState("battery", v) }
                Line { text: "Connection"; Drop { id: cn; width: 150; label: "Connection"; model: themeModel.connNames; current: "USB"; onPicked: (v) => { cn.current = v; themeModel.setState("conn", v) } } } }
            b: Group { title: " "; note: " "
                LineFlip { id: chg; text: "Charging"; onToggled: (v) => { chg.on = v; themeModel.setState("charging", v) } }
                LineFlip { id: cps; text: "Caps Lock on"; onToggled: (v) => { cps.on = v; themeModel.setState("caps", v) } } } } }
}
