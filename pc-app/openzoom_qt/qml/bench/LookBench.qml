import QtQuick

// How this app looks.
Pad {
    id: p
    small: true
    titled: "Appearance"
    lead: "How this app looks. The keyboard changes with it."
    property bool restart: false
    Connections { target: backend; function onRestartNeeded() { p.restart = true } }
    component Pick: Line { id: k; property string key; property var values; property var names; property string now: String(backend.get(key))
        Connections { target: backend; function onSettingChanged(q) { if (q === k.key) k.now = String(backend.get(k.key)) } }
        Tabs { objectName: "look_" + k.key; label: k.text; anchors.verticalCenter: parent.verticalCenter; anchors.verticalCenterOffset: 5; model: k.names; gap: 20; px: Ui.body; current: k.values.indexOf(k.now); onPicked: (i) => backend.set(k.key, k.values[i]) } }
    Notice { visible: p.restart; c: Ui.ink; icon_: "undo"; text: "The new size counts after a restart of the app."; Btn { kind: "main"; text: "Restart the app"; onClicked: shell.restart() } }
    Two {
        a: Group { title: "Colours"
            Pick { text: "Look"; key: "theme"; values: ["light", "dark", "system"]; names: ["Light", "Dark", "As Windows"] }
            Pick { text: "Style"; sub: "Glass: the bench is a frosted pane over a soft picture"; key: "style"; values: ["flat", "glass"]; names: ["Flat", "Glass"] }
            Line { text: "Accent colour"; sub: "The first is the app's own"
                Dye { objectName: "ownAccent"; label: "Accent colour"; colour: String(Ui.accent); onPicked: (c) => { next = c; soon.restart() } property string next: ""; Timer { id: soon; interval: 120; onTriggered: backend.set("accent", parent.next) } } }
            Row { spacing: 9; bottomPadding: 10
                Repeater { model: backend.accents
                    Item { id: ac; objectName: "accent" + index; width: 26; height: 26; activeFocusOnTab: true
                        readonly property string mine: index === 0 ? "" : modelData[1]
                        readonly property bool on: index === 0 ? Ui.own : !Ui.own && Qt.colorEqual(modelData[2], Ui.accent)
                        function use() { backend.set("accent", mine) }
                        Accessible.role: Accessible.RadioButton; Accessible.name: index === 0 ? "Soft green" : modelData[0]; Accessible.checked: on; Accessible.onPressAction: use()
                        Keys.onSpacePressed: use(); Keys.onReturnPressed: use()
                        Rectangle { anchors.fill: parent; radius: 7; color: index === 0 ? (Ui.light ? "#17705b" : "#8fcfba") : modelData[2]; scale: am.pressed ? 0.92 : 1; Behavior on scale { NumberAnimation { duration: Ui.press } }
                            Ic { visible: ac.on; anchors.centerIn: parent; name: "check"; c: Ui.shine(parent.color) > 0.3 ? "#0b1f19" : "#ffffff" } }
                        Ring { on: ac.activeFocus }
                        MouseArea { id: am; anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: ac.use() } } } } }
        b: [Group { title: "Text and size"
                Line { text: "Typeface"; Drop { id: tf; objectName: "typeface"; width: 200; label: "Typeface"; model: backend.fontFamilies; readonly property string sys: "(system default)"
                    function name_(v) { return v === "" ? "Barlow" : v } current: name_(backend.get("ui_font"))
                    onPicked: (v) => { backend.set("ui_font", v === sys || v === "Barlow" ? "" : v); current = name_(backend.get("ui_font")) } } }
                Opt { from: "app"; kind: "spin"; key: "font_size"; text: "Font size"; low: 9; high: 24; unit: "px" }
                Opt { from: "app"; kind: "spin"; key: "ui_scale"; text: "Size of everything"; sub: "Counts after a restart of the app"; low: 75; high: 200; step: 5; unit: "%" } },
            Group { title: "Movement"
                LineFlip { objectName: "moves"; text: "Smooth movement"; sub: "Unless you choose here, the app does what Windows asks for"; on: Ui.moves; onToggled: (v) => backend.set("animations", v) } }] }
}
