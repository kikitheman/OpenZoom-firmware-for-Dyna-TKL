import QtQuick

// Which pages the keyboard's screen has, and what each of them shows: the list at the left, the chosen one at the right and large above.
Pad {
    id: p
    small: true
    property int rev: 0
    property int cur: 1
    Connections { target: themeModel; function onOptionsChanged() { p.rev++ } }
    readonly property var list: [["", "System information", "Temperatures, fan and download speed"], ["bp_weather", "Weather", ""], ["bp_notif", "Notifications", ""], ["bp_media", "Now playing", ""], ["bp_timer", "Timer", ""], ["bp_pet", "Typing pet", ""],
        ["bp_spectrum", "Audio spectrum", ""], ["bp_calendar", "Calendar", ""], ["bp_layers", "Layers", ""], ["bp_links", "Connections", ""]]
    readonly property int monitor: { rev; return themeModel.get("page_system") ? 2 : themeModel.get("bp_system") ? 1 : 0 }
    function choose(i) { cur = i; if (themeModel.pages.indexOf(list[i][1]) >= 0) themeModel.setState("page", list[i][1]) }
    function show() { const own = themeModel.ownPages; if (own.length && own.indexOf(themeModel.previewPage) < 0) themeModel.setState("page", own[0]) }   // a look is chosen: one of the pages it is for
    aside: Component { Scr { } }
    corner: Component { Tx { width: Math.min(implicitWidth, 520); height: 24; verticalAlignment: Text.AlignVCenter; elide: Text.ElideRight; color: Ui.dim; font.pixelSize: Ui.small; text: themeModel.extrasMessage !== "" ? themeModel.extrasMessage : "The status page and the picture always stay" } }

    component Colours: Group { id: cs; property var sets; property string now; property var cols; signal chosen(int i)
        title: "Colours"
        Line { text: "Colour set"; Drop { width: 170; label: "Colour set"; model: cs.sets; current: cs.now; onPicked: (v) => cs.chosen(model.indexOf(v)) } }
        Repeater { model: cs.cols; Opt { kind: "colour"; key: modelData[0]; text: modelData[1] } } }
    component MenuPick: Item { id: mk; property string text; property string key: "bp_menu"; property int at; property int rev; property int most: 236; property int across: 2; property string pic: ""; readonly property bool on: { rev; return themeModel.get(key) === at }
        readonly property int icons: { rev; return key === "bp_icons" ? at : themeModel.get("bp_icons") } readonly property int look: { rev; return key === "bp_menu" ? at : themeModel.get("bp_menu") }
        width: Math.min(most, parent ? (parent.width - 20 * (across - 1)) / across : most); height: shot.height + 34; activeFocusOnTab: true
        function pick() { themeModel.set(key, at); if (key === "bp_look") p.show() }
        Accessible.role: Accessible.RadioButton; Accessible.name: text; Accessible.checked: on; Accessible.onPressAction: pick()
        Keys.onSpacePressed: pick(); Keys.onReturnPressed: pick()
        Rectangle { id: shot; width: parent.width; height: Math.round((width - 10) * 172 / 320) + 10; radius: 9; color: "#08090a"; border.width: mk.on ? 2 : 1; border.color: mk.on ? Ui.accent : mm.containsMouse ? Ui.dim : Ui.hair
            Image { anchors.fill: parent; anchors.margins: 5; source: mk.pic !== "" ? mk.pic : "menu/" + (mk.look ? "knob" : "list") + mk.icons + ".png"; smooth: true; mipmap: true } }
        Lamp { x: 2; y: shot.height + 15; s: 6; visible: mk.on }
        Tx { x: 16; y: shot.height + 8; text: mk.text; font.weight: mk.on ? Font.DemiBold : Font.Normal; color: mk.on || mm.containsMouse ? Ui.ink : Ui.dim; Accessible.ignored: true }
        MouseArea { id: mm; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onPressed: mk.pick() }
        Ring { on: mk.activeFocus; gap: 3 } }
    component What: Leaf { property int n: 0; here: p.cur === n }

    Item { width: parent.width; height: Math.max(names.height, what.height)
        Column { id: names; width: 236
            Repeater { model: p.list
                Item { id: row; width: names.width; height: 33; readonly property bool here: p.cur === index; activeFocusOnTab: true
                    Accessible.role: Accessible.ListItem; Accessible.name: modelData[1]; Accessible.selected: here; Accessible.onPressAction: p.choose(index)
                    Keys.onReturnPressed: p.choose(index); Keys.onSpacePressed: p.choose(index)
                    Keys.onDownPressed: nextItemInFocusChain().nextItemInFocusChain().forceActiveFocus(); Keys.onUpPressed: nextItemInFocusChain(false).nextItemInFocusChain(false).forceActiveFocus()
                    Rectangle { anchors.fill: parent; anchors.leftMargin: -8; anchors.rightMargin: -4; anchors.topMargin: 1; anchors.bottomMargin: 1; radius: Ui.r; color: row.here || ma.containsMouse ? Ui.hover : "transparent"; opacity: row.here ? 1 : 0.6 }
                    MouseArea { id: ma; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onPressed: p.choose(index) }
                    Tx { x: 4; anchors.verticalCenter: parent.verticalCenter; text: modelData[1]; font.weight: row.here ? Font.DemiBold : Font.Normal; Accessible.ignored: true }
                    Flip { id: fl; objectName: "page_on_" + modelData[0]; anchors.right: parent.right; anchors.verticalCenter: parent.verticalCenter; Accessible.name: "Show " + modelData[1]
                        checked: index === 0 ? p.monitor > 0 : (p.rev, themeModel.get(modelData[0]) === true)
                        onToggled: { if (index === 0) { themeModel.set("page_system", false); themeModel.set("bp_system", checked) } else themeModel.set(modelData[0], checked); p.choose(index)
                            checked = Qt.binding(function () { return index === 0 ? p.monitor > 0 : (p.rev, themeModel.get(modelData[0]) === true) }) } }
                    Ring { on: row.activeFocus; gap: 1; anchors.leftMargin: -8 } } }
            Item { width: 1; height: 10 }
            Repeater { model: ["Look and page menu", "Live data", "Clock from this PC", "Messages"]
                Item { id: ow; width: names.width; height: 31; readonly property int n: p.list.length + index; readonly property bool here: p.cur === n; activeFocusOnTab: true
                    Accessible.role: Accessible.ListItem; Accessible.name: modelData; Accessible.onPressAction: p.cur = n; Keys.onReturnPressed: p.cur = n; Keys.onSpacePressed: p.cur = n
                    Rectangle { visible: index === 0; width: parent.width; height: 1; y: -6; color: Ui.hair }
                    Rectangle { anchors.fill: parent; anchors.leftMargin: -8; anchors.rightMargin: -4; anchors.topMargin: 1; anchors.bottomMargin: 1; radius: Ui.r; color: ow.here || mo.containsMouse ? Ui.hover : "transparent"; opacity: ow.here ? 1 : 0.6 }
                    Tx { x: 4; anchors.verticalCenter: parent.verticalCenter; text: modelData; font.weight: ow.here ? Font.DemiBold : Font.Normal; Accessible.ignored: true }
                    MouseArea { id: mo; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onPressed: p.cur = ow.n }
                    Ring { on: ow.activeFocus; gap: 1; anchors.leftMargin: -8 } } } }

        Item { id: what; x: names.width + 48; width: parent.width - x; implicitHeight: childrenRect.height
            What { n: 0
                Two { gap: 40
                    a: Group { title: "System information"; note: services.monitorText
                        Line { text: "Which one"; Drop { objectName: "system"; width: 150; label: "Which one"; model: ["Off", "Screen's own", "In the theme"]; current: model[p.monitor]; onPicked: (v) => { var i = model.indexOf(v); themeModel.set("page_system", i === 2); themeModel.set("bp_system", i === 1) } } }
                        Opt { from: "app"; key: "sysinfo_enabled"; text: "Send temperatures, fan and download speed" }
                        Opt { from: "app"; kind: "spin"; key: "sysinfo_interval_s"; text: "Every"; low: 1; high: 600; unit: "s" }
                        Line { text: "Full hardware sensors"; sub: backend.sensorText }
                        Row { spacing: 8; Btn { text: backend.sensorButton; enabled: backend.sensorCanSetup; onClicked: backend.sensorsSetup() } Btn { text: "Remove"; visible: backend.sensorCanRemove; onClicked: backend.sensorsRemove() } } }
                    b: Colours { sets: themeModel.sysSets; now: (p.rev, themeModel.sysSetNow()); onChosen: (i) => themeModel.setSysSet(i)
                        cols: [["sys_bg", "Background"], ["sys_label", "Row names"], ["sys_text", "Numbers"], ["sys_good", "Normal"], ["sys_warn", "Getting high"], ["sys_bad", "Too high"], ["sys_track", "Empty part of the bars"]] } } }
            What { n: 1
                Two { id: wx; gap: 40
                    property string said: "Type a city to begin."
                    property bool have: false
                    Component.onCompleted: { var c = backend.savedCity(); if (c !== "") { said = "Looking up " + c + "..."; backend.lookupWeather(c) } }
                    Connections { target: backend; function onWeatherResult(ok, text, icon) { wx.said = text; wx.have = ok } function onSendResult(ok, text) { if (!ok) wx.said = text; send.busy = false; send.text = ok ? "Sent" : "Not sent"; back.restart() } }
                    Timer { id: back; interval: 2500; onTriggered: send.text = "Send now" }
                    Timer { id: later; interval: 800; onTriggered: if (city.text.trim() !== "") { wx.said = "Looking up " + city.text.trim() + "..."; backend.lookupWeather(city.text) } }
                    a: Group { title: "Weather"; note: wx.said
                        Line { text: "City"; Entry { id: city; objectName: "city"; width: 180; placeholderText: "e.g. Berlin"; Component.onCompleted: text = backend.savedCity(); onTextEdited: { wx.have = false; later.restart() } } }
                        Line { text: "Picture"; Drop { id: icon; width: 180; label: "Picture"; model: backend.iconNames; current: "Auto"; onPicked: (v) => icon.current = v } }
                        Item { width: 1; height: 8 }
                        Btn { id: send; objectName: "sendWeather"; text: "Send now"; enabled: wx.have; onClicked: { if (busy) return; busy = true; backend.sendWeather(icon.current === "Auto" ? 0 : parseInt(icon.current)) } } }
                    b: Group { title: "By itself"
                        LineFlip { text: "Refresh and send by itself"; on: services.weatherAuto; onToggled: (v) => services.setWeatherAuto(v) }
                        Opt { from: "app"; kind: "spin"; key: "weather_interval_min"; text: "Every"; low: 5; high: 720; unit: "min" }
                        Opt { from: "app"; kind: "pick"; key: "weather_units"; text: "Degrees in this app"; sub: "The screen always gets Celsius"; choices: ["C", "F"]; wide: 80 }
                        Opt { key: "x_weather"; text: "Send it with the live data too" }
                        Opt { kind: "text"; key: "x_city"; text: "Another city for the live data"; sub: "Empty: the same city"; wide: 130 } } } }
            What { n: 2
                Column { width: parent ? parent.width : 300
                    Group { title: "Notifications"; note: "What is in the Windows notification pane. Clear one there and it leaves the screen. Anyone who sees the keyboard can read them; the texts go to the screen only and are not saved."
                        Opt { key: "x_notif"; text: "Send the notifications"; sub: "Starts a small PowerShell helper" }
                        Opt { key: "x_notif_banner"; text: "Show a new one as a banner on any page" }
                        Line { text: "Show"; Drop { width: 210; label: "Show"; model: themeModel.notificationShows; current: (p.rev, model[themeModel.notificationShowIndex()]); onPicked: (v) => themeModel.setNotificationShow(model.indexOf(v)) } }
                        Opt { kind: "text"; key: "nt_hide"; text: "Leave out"; sub: "Apps, comma separated"; wide: 210 } } } }
            What { n: 3
                Two { gap: 40
                    a: Group { title: "Now playing"; note: "Song, artist and album cover from Windows."
                        Opt { key: "x_media"; text: "Send what is playing"; sub: "Starts a small PowerShell helper" }
                        Opt { key: "np_cover"; text: "Album cover" }
                        Opt { key: "np_artist"; text: "Artist" }
                        Opt { key: "np_rows"; text: "Song name on several rows"; sub: "Off: one row that scrolls" }
                        Opt { key: "np_elapsed"; text: "Elapsed time" }
                        Opt { key: "np_left"; text: "Time left" }
                        Opt { key: "np_bar"; text: "Progress line" }
                        Line { text: "Time size"; Drop { width: 110; label: "Time size"; model: ["Small", "Medium", "Large"]; current: model[(p.rev, Math.max(0, Math.min(2, Number(themeModel.get("np_time_size")) - 2)))]; onPicked: (v) => themeModel.set("np_time_size", model.indexOf(v) + 2) } } }
                    b: Colours { sets: themeModel.nowSets; now: (p.rev, themeModel.nowSetNow()); onChosen: (i) => themeModel.setNowSet(i)
                        cols: [["np_c1", "Artist"], ["np_c2", "Song name"], ["np_c3", "Elapsed time"], ["np_c5", "Time left"], ["np_c4", "Time bar"], ["np_c6", "Bar, empty part"], ["np_bg", "Background"]] } } }
            What { n: 4
                Group { title: "Timer"; note: "Also with keys: Keymap, group OpenZoom."
                    Line { text: "Start"; Btn { text: "Stopwatch"; onClicked: themeModel.timer("stopwatch") } Btn { text: "Pomodoro 25/5"; onClicked: themeModel.timer("pomodoro") } }
                    Line { text: "Countdown"; Entry { id: mins; width: 56; text: "5"; Accessible.name: "Minutes"; onAccepted: themeModel.countdown(text) } Tx { text: "min"; color: Ui.dim; anchors.verticalCenter: parent.verticalCenter } Btn { text: "Start"; onClicked: themeModel.countdown(mins.text) } }
                    Line { text: "The running timer"; Btn { text: "Pause / resume"; onClicked: themeModel.timer("pause") } Btn { text: "Stop"; onClicked: themeModel.timer("stop") } } } }
            What { n: 5; Group { title: "Typing pet"; note: "Reacts to your typing. Nothing to set." } }
            What { n: 6
                Item { width: parent ? parent.width : 300; implicitHeight: sp.height
                    Colours { id: sp; width: Math.min(420, parent.width); title: "Audio spectrum"; note: "Bars that follow the sound of this PC."; sets: themeModel.spectrumSets; now: (p.rev, themeModel.spectrumSetNow()); onChosen: (i) => themeModel.setSpectrumSet(i); cols: [["sp_c1", "Low"], ["sp_c2", "Middle"], ["sp_c3", "Top"]] } } }
            What { n: 7; Group { title: "Calendar"; note: "The date. Nothing to set." } }
            What { n: 8; Group { title: "Layers"; note: "Shows the active one. Nothing to set." } }
            What { n: 9; Group { title: "Connections"; note: "USB, Bluetooth 1 to 3 and 2.4 GHz. Nothing to set." } }
            What { n: 10
                Column { width: parent ? parent.width : 300
                Group { title: "Look of the pages"; note: "For the ten pages on the left. The status page keeps your theme. An older screen firmware shows Classic until it is updated."
                    Flow { width: parent.width; spacing: 20; topPadding: 4
                        Repeater { model: [["Glass", 1], ["Calm", 2], ["Classic", 0]]
                            MenuPick { objectName: "look_" + modelData[1]; key: "bp_look"; text: modelData[0]; at: modelData[1]; rev: p.rev; across: 3; pic: "looks/" + modelData[0].toLowerCase() + ".png" } } } }
                Item { width: 1; height: 4 }
                Group { title: "Page menu"; note: "Hold Fn and turn the knob: the menu opens on the keyboard's screen, turn on to choose, press the knob to open the page. Hold the knob to go back."
                    Flow { width: parent.width; spacing: 20; topPadding: 4
                        MenuPick { objectName: "menu_list"; text: "List"; at: 0; rev: p.rev }
                        MenuPick { objectName: "menu_knob"; text: "Knob"; at: 1; rev: p.rev } }
                    Item { width: 1; height: 14 }
                    Tx { text: "Icons"; font.weight: Font.DemiBold }
                    Flow { width: parent.width; spacing: 20; topPadding: 6
                        Repeater { model: ["Lines", "Lines in colour", "Lines on glass", "Names only", "Coloured tiles"]
                            MenuPick { objectName: "icons_" + index; key: "bp_icons"; text: modelData; at: index; rev: p.rev; most: 176; across: 5 } } } } } }
            What { n: 11
                Group { title: "Live data"; note: themeModel.feedNote
                    Opt { key: "live_feed"; text: "Send live data"; sub: "Values once a second while this app is open, by cable or paired Bluetooth" } } }
            What { n: 12
                Group { id: ck; title: "Clock from this PC"; note: info; property string info: "Not set yet since the app opened."
                    Connections { target: backend; function onTimeResult(ok, text) { ck.info = text; set.busy = false } }
                    Line { text: "Set it now"; Btn { id: set; objectName: "setClock"; text: "Set"; onClicked: { if (busy) return; busy = true; backend.syncTime() } } }
                    Opt { from: "app"; key: "time_autosync"; text: "Set it by itself" }
                    Opt { from: "app"; kind: "spin"; key: "time_interval_min"; text: "Every"; low: 5; high: 720; unit: "min" }
                    Opt { from: "app"; key: "time_via_bluetooth"; text: "Over Bluetooth without the cable"; sub: "Close the phone app first" } } }
            What { n: 13
                Group { title: "Messages"
                    Line { text: "Show a message"; Entry { id: bn; width: 200; text: "Hello from the PC"; Accessible.name: "Message"; onAccepted: themeModel.banner(text) } Btn { text: "Show"; onClicked: themeModel.banner(bn.text) } }
                    Opt { key: "toast_layer"; text: "Say when the layer changes" }
                    Opt { key: "toast_battery"; text: "Say when the battery is low" } } } } }
}
