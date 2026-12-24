import QtQuick
import QtQuick.Effects

Item {
    id: w
    width: 1280; height: 840
    property bool dark: false
    property bool lights: false
    property string ff: "Bahnschrift"
    // ---- colours: aluminium, keycap greys, one lamp colour
    readonly property color bg0: dark ? "#26292b" : "#eceeed"
    readonly property color bg1: dark ? "#1d2022" : "#dfe2e1"
    readonly property color ink: dark ? "#eceeed" : "#1a1d1e"
    readonly property color dim: dark ? "#a5adaf" : "#566063"
    readonly property color hair: dark ? "#393e40" : "#cdd2d1"
    readonly property color lamp: dark ? "#8fcfba" : "#17705b"
    readonly property color lampInk: dark ? "#0b1f19" : "#ffffff"
    readonly property color well: dark ? "#0c0d0e" : "#303436"
    readonly property color alpha: dark ? "#566066" : "#f2f3f1"
    readonly property color alphaInk: dark ? "#eef1f1" : "#33383a"
    readonly property color mod: dark ? "#2f3336" : "#5a6063"
    readonly property color modInk: dark ? "#c9d0d2" : "#f0f2f1"

    component T: Text { color: w.ink; font.family: w.ff; font.pixelSize: 14; font.features: ({"tnum": 1}); renderType: Text.QtRendering }
    component Diamond: Item { property color c: w.lamp; property real s: 7; width: s * 1.42; height: s * 1.42; property bool on: true
        Rectangle { anchors.centerIn: parent; width: parent.s; height: parent.s; rotation: 45; radius: 1; color: parent.on ? parent.c : "transparent"; border.width: parent.on ? 0 : 1.3; border.color: parent.c } }

    Rectangle { anchors.fill: parent; gradient: Gradient { GradientStop { position: 0; color: w.bg0 } GradientStop { position: 1; color: w.bg1 } } }

    // ---- top line: four sections, the keyboard, preferences
    Item { x: 32; width: parent.width - 64; height: 64
        Column { anchors.verticalCenter: parent.verticalCenter; spacing: 0
            T { text: "OpenZoom"; font.pixelSize: 17; font.weight: Font.DemiBold }
            T { text: "By Athomix"; font.pixelSize: 11; color: w.dim } }
        Row { anchors.horizontalCenter: parent.horizontalCenter; anchors.verticalCenter: parent.verticalCenter; spacing: 40
            Repeater { model: ["Keys", "Lights", "Screen", "Games"]
                Item { width: t.width; height: 40; readonly property bool on: index === (w.lights ? 1 : 0)
                    T { id: t; anchors.verticalCenter: parent.verticalCenter; text: modelData; font.pixelSize: 17; font.weight: on ? Font.DemiBold : Font.Normal; color: on ? w.ink : w.dim }
                    Diamond { visible: parent.on; anchors.horizontalCenter: parent.horizontalCenter; y: 33; s: 6 } } } }
        Row { anchors.right: parent.right; anchors.verticalCenter: parent.verticalCenter; spacing: 12
            Row { anchors.verticalCenter: parent.verticalCenter; spacing: 1; Repeater { model: 3; Diamond { s: 6.5 } } }
            T { anchors.verticalCenter: parent.verticalCenter; text: "USB cable" }
            T { anchors.verticalCenter: parent.verticalCenter; text: "64 %"; color: w.dim }
            Rectangle { anchors.verticalCenter: parent.verticalCenter; width: 1; height: 18; color: w.hair }
            T { anchors.verticalCenter: parent.verticalCenter; text: "Preferences"; color: w.dim } } }

    // ---- the keyboard: 356.5 x 139 mm, key grid from the measured board
    readonly property real u: 53
    Item { id: kb; width: w.u * 18.71; height: w.u * 7.3; anchors.horizontalCenter: parent.horizontalCenter; y: 74
        readonly property real u: w.u
        // contact shadow + long soft shadow
        Rectangle { id: sh; x: 30; y: 34; width: parent.width - 60; height: parent.height - 30; radius: 16; color: "black"; visible: false }
        MultiEffect { source: sh; anchors.fill: sh; blurEnabled: true; blur: 1; blurMax: 36; autoPaddingEnabled: true; opacity: w.dark ? 0.75 : 0.34 }
        Rectangle { id: caseBody; anchors.fill: parent; radius: u * 0.2; property real u: w.u
            gradient: Gradient { orientation: Gradient.Horizontal
                GradientStop { position: 0; color: w.dark ? "#43474a" : "#d5d8d7" } GradientStop { position: 0.35; color: w.dark ? "#4b5053" : "#e6e8e7" }
                GradientStop { position: 0.7; color: w.dark ? "#3d4144" : "#d2d5d4" } GradientStop { position: 1; color: w.dark ? "#34383a" : "#c6cac9" } }
            Rectangle { anchors.fill: parent; radius: parent.radius; gradient: Gradient { GradientStop { position: 0; color: w.dark ? "#18ffffff" : "#66ffffff" } GradientStop { position: 0.06; color: "#00ffffff" } GradientStop { position: 0.93; color: "#00000000" } GradientStop { position: 1; color: w.dark ? "#55000000" : "#22000000" } } }
            Rectangle { anchors.fill: parent; radius: parent.radius; color: "transparent"; border.width: 1; border.color: w.dark ? "#5b6063" : "#f6f8f7" } }
        Item { id: field; x: w.u * 0.23; y: w.u * 0.5
            // the openings the keys sit in
            Repeater { model: [[0, 0, 1, 1], [1.25, 0, 4, 1], [5.5, 0, 4, 1], [9.75, 0, 4, 1], [14, 0, 1, 1], [0, 1.25, 15, 5], [15.25, 1.25, 3, 2], [16.25, 4.25, 1, 1], [15.25, 5.25, 3, 1]]
                Rectangle { x: modelData[0] * w.u - 3; y: modelData[1] * w.u - 3; width: modelData[2] * w.u + 6; height: modelData[3] * w.u + 6; radius: 7; color: w.well
                    Rectangle { anchors.fill: parent; radius: parent.radius; color: "transparent"; border.width: 1; border.color: w.dark ? "#08090a" : "#9fa5a5" } } }
            Rectangle { x: 16.25 * w.u - 2; y: 5.05 * w.u; width: w.u + 4; height: w.u * 0.4; color: w.well }
            // light under the keys
            Item { id: glowSrc; visible: false; width: w.u * 18.25; height: w.u * 6.25; layer.enabled: true
                Repeater { model: w.lights ? keys.length : 0; Rectangle { readonly property var k: keys[index]; x: k[0] * w.u; y: k[1] * w.u; width: k[2] * w.u; height: w.u; color: w.lit(k) } } }
            MultiEffect { visible: w.lights; source: glowSrc; anchors.fill: glowSrc; blurEnabled: true; blur: 0.7; blurMax: 24; opacity: 0.82 }
            Repeater { model: keys.length
                Item { id: cap; readonly property var k: keys[index]; readonly property bool m: k[4] === 1; readonly property bool sel: !w.lights && k[3] === "Ctrl" && k[1] === 3.25
                    readonly property color face: sel ? w.lamp : m ? w.mod : w.alpha
                    x: k[0] * w.u + 1.5; y: k[1] * w.u + 1.5; width: k[2] * w.u - 3; height: w.u - 3
                    Rectangle { visible: cap.sel; anchors.fill: parent; anchors.margins: -4.5; radius: 10; color: "transparent"; border.width: 2; border.color: w.lamp }
                    // the cap's sides, then its face
                    Rectangle { anchors.fill: parent; radius: 5.5
                        gradient: Gradient { GradientStop { position: 0; color: Qt.darker(cap.face, w.dark ? 1.16 : 1.10) } GradientStop { position: 0.75; color: Qt.darker(cap.face, w.dark ? 1.35 : 1.22) } GradientStop { position: 1; color: Qt.darker(cap.face, w.dark ? 1.7 : 1.42) } }
                        Rectangle { visible: w.lights; anchors.fill: parent; radius: parent.radius; color: w.lit(cap.k); opacity: 0.38 } }
                    Rectangle { x: 6; y: 3; width: parent.width - 12; height: parent.height - 13; radius: 5
                        gradient: Gradient { GradientStop { position: 0; color: Qt.lighter(cap.face, w.dark ? 1.10 : 1.0) } GradientStop { position: 1; color: Qt.darker(cap.face, w.dark ? 1.03 : 1.035) } }
                        Rectangle { visible: w.lights; anchors.fill: parent; radius: parent.radius; color: w.lit(cap.k); opacity: 0.10 }
                        Rectangle { anchors.fill: parent; radius: parent.radius; color: "transparent"; border.width: 1; border.color: w.dark ? "#0affffff" : cap.m || cap.sel ? "#0fffffff" : "#55ffffff" }
                        T { x: 6; y: cap.k[3].length > 1 ? 7 : 3; text: cap.k[3]; font.pixelSize: cap.k[3].length > 1 ? 11 : 16; font.weight: cap.sel ? Font.DemiBold : Font.Normal; color: cap.sel ? w.lampInk : cap.m ? w.modInk : w.alphaInk
                            font.variableAxes: ({"wdth": cap.k[3].length > 5 && cap.k[2] < 1.3 ? 82 : 100}) }
                        T { visible: cap.sel; anchors.right: parent.right; anchors.rightMargin: 7; y: 7; text: "was Caps"; font.pixelSize: 11; color: w.lampInk; opacity: 0.8; font.variableAxes: ({"wdth": 82}) } }
                } }
            // the screen, two keys wide
            Rectangle { x: 15.25 * w.u + 1; y: 1; width: w.u * 2 - 2; height: w.u - 2; radius: 6; color: "#08090a"; border.width: 1; border.color: w.dark ? "#000" : "#8f9696"
                Image { anchors.fill: parent; anchors.margins: 3; source: "screen.png"; fillMode: Image.PreserveAspectFit; smooth: true; mipmap: true } }
            // the knob, one key wide
            Item { x: 17.25 * w.u; y: 0; width: w.u; height: w.u
                Rectangle { anchors.centerIn: parent; width: w.u * 0.94; height: width; radius: width / 2; color: w.dark ? "#1c1e20" : "#aeb3b3" }
                Rectangle { anchors.centerIn: parent; anchors.verticalCenterOffset: -1; width: w.u * 0.86; height: width; radius: width / 2
                    gradient: Gradient { GradientStop { position: 0; color: w.dark ? "#6b7174" : "#f3f5f4" } GradientStop { position: 1; color: w.dark ? "#33373a" : "#b9bebd" } }
                    Repeater { model: 40; Rectangle { x: parent.width / 2 - 0.5; y: 1; width: 1; height: 4; color: w.dark ? "#55000000" : "#33000000"; transform: Rotation { origin.x: 0.5; origin.y: w.u * 0.43 - 1; angle: index * 9 } } }
                    Rectangle { anchors.centerIn: parent; width: parent.width * 0.70; height: width; radius: width / 2
                        gradient: Gradient { GradientStop { position: 0; color: w.dark ? "#3f4447" : "#cfd3d2" } GradientStop { position: 1; color: w.dark ? "#575d60" : "#eceeed" } } } } }
            // the three lamps, where the board has them
            Repeater { model: [17.4, 17.75, 18.1]
                Item { x: modelData * w.u; y: 3.63 * w.u
                    Rectangle { id: lg; visible: false; anchors.centerIn: parent; width: 12; height: 12; rotation: 45; color: w.lights ? "#ffb36b" : "#8ff0d2"; layer.enabled: true }
                    MultiEffect { source: lg; anchors.fill: lg; rotation: 45; blurEnabled: true; blur: 1; blurMax: 20; autoPaddingEnabled: true; opacity: 0.9 }
                    Rectangle { anchors.centerIn: parent; width: 9; height: 9; rotation: 45; radius: 1; color: w.lights ? "#ffe2c4" : "#e4fff6" } } }
        } }

    function lit(k) { var x = (k[0] + k[2] / 2) / 18.25, y = k[1] / 6.25; return Qt.hsva((0.02 + 0.10 * x + 0.05 * y + (x > .55 ? (x - .55) * 1.55 : 0)) % 1, 0.78, 1, 1) }

    // ---- the bench: changes with the section, the keyboard above stays
    Item { x: 144; y: 484; width: parent.width - 288; height: 340
        // what belongs to this section
        Row { spacing: 28; Repeater { model: w.lights ? ["Whole keyboard", "Single keys", "Per layer", "Brightness and sleep"] : ["Keymap", "Macros", "Advanced keys", "Programs", "Key lock"]
            Item { width: st.width; height: 26; T { id: st; text: modelData; font.weight: index ? Font.Normal : Font.DemiBold; color: index ? w.dim : w.ink } Diamond { visible: index === 0; anchors.horizontalCenter: parent.horizontalCenter; y: 22; s: 5 } } } }
        Row { visible: !w.lights; anchors.right: parent.right; spacing: 22
            Repeater { model: ["Base", "Fn", "Layer 2", "Layer 3"]; Item { width: lt.width; height: 26; T { id: lt; text: modelData; font.weight: index ? Font.Normal : Font.DemiBold; color: index ? w.dim : w.ink } Diamond { visible: index === 0; anchors.horizontalCenter: parent.horizontalCenter; y: 22; s: 5 } } } }
        Rectangle { y: 36; width: parent.width; height: 1; color: w.hair }

        // Keys
        Item { visible: !w.lights; y: 56; width: parent.width; height: 270
            Column { width: 250; spacing: 0
                T { text: "Caps Lock"; font.pixelSize: 26; font.weight: Font.DemiBold }
                T { text: "Saved on the keyboard"; color: w.dim; font.pixelSize: 13; topPadding: 3 }
                Item { width: 1; height: 18 }
                Repeater { model: [["Tap", "Left Ctrl"], ["Hold", "Nothing"], ["Before", "Caps Lock"]]
                    Item { width: 250; height: 42
                        T { anchors.verticalCenter: parent.verticalCenter; text: modelData[0]; color: w.dim }
                        T { x: 70; anchors.verticalCenter: parent.verticalCenter; text: modelData[1]; font.weight: index === 0 ? Font.DemiBold : Font.Normal }
                        T { visible: index > 0; anchors.right: parent.right; anchors.verticalCenter: parent.verticalCenter; text: index === 1 ? "Change" : "Put back"; color: w.lamp }
                        Rectangle { visible: index < 2; anchors.bottom: parent.bottom; width: parent.width; height: 1; color: w.hair } } } }
            Item { x: 306; width: parent.width - 306; height: 270
                Rectangle { width: 200; height: 34; radius: 7; color: w.dark ? "#1a1d1e" : "#f8f9f8"; border.width: 1; border.color: w.hair
                    T { x: 12; anchors.verticalCenter: parent.verticalCenter; text: "Search"; color: w.dim } }
                Row { x: 222; height: 34; spacing: 17; Repeater { model: w.cats
                    T { anchors.verticalCenter: parent.verticalCenter; text: modelData; color: index === 0 ? w.ink : w.dim; font.weight: index === 0 ? Font.DemiBold : Font.Normal } } }
                Column { y: 48; width: parent.width; spacing: 12
                    Repeater { model: w.groups
                        Column { width: parent.width; spacing: 6; property var g: modelData
                            T { text: g[0]; font.pixelSize: 12; color: w.dim }
                            Flow { width: parent.width; spacing: 6
                                Repeater { model: g[1]
                                    Item { width: Math.max(40, ct.implicitWidth + 22); height: 34; readonly property bool on: modelData === "Left Ctrl"
                                        Rectangle { anchors.fill: parent; radius: 6; color: Qt.darker(parent.on ? w.lamp : w.alpha, w.dark ? 1.9 : 1.22) }
                                        Rectangle { width: parent.width; height: 31; radius: 6; color: parent.on ? w.lamp : w.dark ? "#3a4144" : w.alpha; border.width: 1; border.color: w.dark ? "#14ffffff" : "#ccffffff"
                                            T { id: ct; anchors.centerIn: parent; text: modelData; font.pixelSize: 13; font.weight: parent.parent.on ? Font.DemiBold : Font.Normal; color: parent.parent.on ? w.lampInk : w.dark ? "#e4e8e8" : w.alphaInk } } } } } } } } } }

        // Lights
        Item { visible: w.lights; y: 56; width: parent.width; height: 270
            Column { width: 400; spacing: 0
                T { text: "Effect"; color: w.dim; font.pixelSize: 13; bottomPadding: 10 }
                Flow { width: 400; spacing: 0
                    Repeater { model: ["Off", "Solid colour", "Breathing", "Cycle all", "Cycle left-right", "Cycle up-down", "Rainbow chevron", "Reactive (simple)", "Snow", "Audio pulse", "Audio bars", "Theme picture"]
                        Item { width: 200; height: 34; readonly property bool on: index === 4
                            Diamond { visible: parent.on; anchors.verticalCenter: parent.verticalCenter; s: 6 }
                            T { x: 18; anchors.verticalCenter: parent.verticalCenter; text: modelData; color: parent.on ? w.ink : w.dim; font.weight: parent.on ? Font.DemiBold : Font.Normal } } } } }
            Column { x: 456; width: parent.width - 456; spacing: 0
                Repeater { model: [["Brightness", 0.72, "72 %"], ["Speed", 0.34, "34 %"], ["Colour", 0.07, ""], ["Saturation", 0.84, "84 %"]]
                    Item { width: parent.width; height: 48
                        T { anchors.verticalCenter: parent.verticalCenter; text: modelData[0] }
                        Item { x: 120; width: parent.width - 190; height: parent.height
                            Rectangle { id: tr; anchors.verticalCenter: parent.verticalCenter; width: parent.width; height: index === 2 ? 10 : 4; radius: height / 2; color: w.hair
                                gradient: index === 2 ? hue : null
                                Rectangle { visible: index !== 2; height: parent.height; radius: 2; width: parent.width * modelData[1]; color: w.ink } }
                            Rectangle { x: parent.width * modelData[1] - 11; anchors.verticalCenter: parent.verticalCenter; width: 22; height: 22; radius: 11; color: w.dark ? "#6b7174" : "#ffffff"; border.width: 1; border.color: w.dark ? "#8a9194" : "#b2b8b7"
                                Rectangle { anchors.centerIn: parent; width: index === 2 ? 12 : 2; height: index === 2 ? 12 : 8; radius: index === 2 ? 6 : 1; color: index === 2 ? "#ff8a3c" : w.dark ? "#1b1d1e" : "#7d8685" } } }
                        T { anchors.right: parent.right; anchors.verticalCenter: parent.verticalCenter; text: modelData[2]; color: w.dim } } }
                Item { width: parent.width; height: 48
                    T { anchors.verticalCenter: parent.verticalCenter; text: "3 changes not saved yet"; color: w.dim }
                    Rectangle { anchors.right: parent.right; anchors.verticalCenter: parent.verticalCenter; width: sv.width + 36; height: 36; radius: 7; color: w.lamp; T { id: sv; anchors.centerIn: parent; text: "Save to keyboard"; color: w.lampInk; font.weight: Font.DemiBold } } } } }
    }
    Gradient { id: hue; orientation: Gradient.Horizontal
        GradientStop { position: 0; color: "#f04a4a" } GradientStop { position: 0.17; color: "#e8d14a" } GradientStop { position: 0.33; color: "#4fd06a" } GradientStop { position: 0.5; color: "#45cfd0" }
        GradientStop { position: 0.67; color: "#4a6cf0" } GradientStop { position: 0.83; color: "#c74ae0" } GradientStop { position: 1; color: "#f04a4a" } }

    property var cats: []
    property var groups: []
    readonly property var keys: {
        var a = [], add = (x, y, names, m, ws) => { for (var i = 0; i < names.length; i++) { var ww = ws ? ws[i] : 1; a.push([x, y, ww, names[i], m ? 1 : 0]); x += ww } }
        add(0, 0, ["Esc"], 1); add(1.25, 0, ["F1", "F2", "F3", "F4"]); add(5.5, 0, ["F5", "F6", "F7", "F8"], 1); add(9.75, 0, ["F9", "F10", "F11", "F12"]); add(14, 0, ["F13"], 1)
        add(0, 1.25, ["`"], 1); add(1, 1.25, "1234567890-=".split("")); add(13, 1.25, ["Backspace"], 1, [2])
        add(0, 2.25, ["Tab"], 1, [1.5]); add(1.5, 2.25, "QWERTYUIOP[]".split("")); add(13.5, 2.25, ["\\"], 1, [1.5])
        add(0, 3.25, ["Ctrl"], 1, [1.75]); add(1.75, 3.25, "ASDFGHJKL;'".split("")); add(12.75, 3.25, ["Enter"], 1, [2.25])
        add(0, 4.25, ["Shift"], 1, [2.25]); add(2.25, 4.25, "ZXCVBNM,./".split("")); add(12.25, 4.25, ["Shift"], 1, [2.75])
        add(0, 5.25, ["Ctrl", "Win", "Alt"], 1, [1.5, 1, 1.5]); add(4, 5.25, [""], 0, [7]); add(11, 5.25, ["Alt", "Fn", "Ctrl"], 1, [1.5, 1, 1.5])
        add(15.25, 1.25, ["Insert", "Home", "PgUp"], 1); add(15.25, 2.25, ["Delete", "End", "PgDn"], 1); add(16.25, 4.25, ["↑"], 1); add(15.25, 5.25, ["←", "↓", "→"], 1)
        return a }
}
