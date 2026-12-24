import QtQuick

Page {
    id: p
    objectName: "keymapPage"
    title: "Keymap"
    lead: "Pick a key, then pick what it does. Changes are on the keyboard at once."
    need: "keymap"
    property int lyr: 0
    property int sel: -1
    property int rev: 0
    property int flashIdx: -1
    property int failIdx: -1
    property string cat: "All"
    property bool diff: false
    readonly property var cats: kbd.categoryNames.filter(function (c) { return c !== "All" })
    property var changed: kbd.changes()
    property var info: (rev, sel >= 0 ? kbd.describe(lyr, sel) : ({}))
    readonly property bool can: sel >= 0 && kbd.connected
    readonly property bool side: rows.width >= 860
    readonly property var layerNames: { var a = []; for (var i = 0; i < Math.max(1, kbd.layerCount); i++) a.push(["Base", "Fn", "Layer 2", "Layer 3"][i] || "Layer " + i); return a }
    Connections { target: kbd
        function onDataChanged() { p.rev++; p.changed = kbd.changes(); if (p.lyr >= Math.max(1, kbd.layerCount)) { p.lyr = 0; p.sel = -1 } }   // a keyboard with fewer layers
        function onKeyWritten(i) { p.flashIdx = i; p.failIdx = -1; flashTimer.restart(); p.changed = kbd.changes(); p.rev++ }
        function onKeyWriteFailed(i) { p.failIdx = i; failTimer.restart() } }
    Timer { id: flashTimer; interval: 600; onTriggered: p.flashIdx = -1 }
    Timer { id: failTimer; interval: 4000; onTriggered: p.failIdx = -1 }
    function write(code) {
        if (kbd.isRisky(code)) { risky.code = code; risky.visible = true; return }
        risky.visible = false
        kbd.assign(lyr, sel, code)
    }
    Item { id: rows; width: parent.width; height: side ? Math.max(left.height, insp.height) : left.height + insp.height + 24
        readonly property bool side: p.side
        Column { id: left; width: parent.width - (rows.side ? 324 : 0); spacing: 12
            Flow { width: parent.width; spacing: 12
                Segmented { objectName: "layers"; current: p.lyr; onPicked: (i) => p.lyr = i
                    model: p.layerNames.map(function (n, i) { return n + (p.changed.some(function (c) { return c.layer === i }) ? "  •" : "") }) }
                Segmented { model: ["ANSI", "ISO"]; current: { p.rev; return kbd.option("iso_enter") ? 1 : 0 } onPicked: (i) => { kbd.setOption("iso_enter", i === 1); kbd.setOption("split_lshift", i === 1) } }
                Item { height: 34; width: cl.width; visible: p.changed.length > 0
                    LinkText { id: cl; objectName: "changesLink"; anchors.verticalCenter: parent.verticalCenter; text: p.diff ? "Back to the key codes" : p.changed.length + (p.changed.length === 1 ? " change" : " changes") + " since you opened the app"; onClicked: p.diff = !p.diff } } }
            KeyboardView { id: view; objectName: "keymapView"; width: parent.width; height: implicitHeight
                keys: { p.rev; return kbd.keys(p.lyr) }
                sel: p.sel; flash: p.flashIdx; failed: p.failIdx; live: kbd.connected
                onPicked: (i) => p.sel = i
                onEntered: q.focusIt() }
            Column { width: parent.width; spacing: 2
                Repeater { model: { p.rev; return kbd.hints() }
                    Txt { width: parent.width; wrapMode: Text.WordWrap; text: "!  " + modelData; color: Theme.warn; font.pixelSize: Theme.fs(13) } } }

            // ---- what the key can do
            Column { visible: !p.diff; width: parent.width; spacing: 10
                Item { width: parent.width; height: 34
                    Txt { anchors.verticalCenter: parent.verticalCenter; text: p.sel < 0 ? "Pick a key on the drawing" : "What it does"; font.weight: Font.DemiBold }
                    Row { anchors.right: parent.right; spacing: 8
                        Dropdown { id: cd; objectName: "category"; width: 170; model: ["All"].concat(p.cats); current: p.cat; popupHeight: 380; onPicked: (v) => p.cat = v }
                        Field { id: q; objectName: "search"; width: 180; placeholder: "Search" } } }
                Repeater { model: p.cat === "All" && q.text === "" ? p.cats : [p.cat]
                    Column { id: grp; width: parent.width; spacing: 6; visible: codes.length > 0
                        property var codes: kbd.codes(modelData, q.text)
                        Say { visible: p.cat === "All" && q.text === ""; text: modelData }
                        Flow { width: parent.width; spacing: 5
                            Repeater { model: grp.codes
                                Chip { objectName: "code"; text: modelData.name; enabled: p.can; on: p.can && p.info.plain === modelData.code; onClicked: p.write(modelData.code) } } } } } }

            // ---- what changed since the app opened
            Column { visible: p.diff; width: parent.width; spacing: 0
                Txt { text: "Changed since you opened the app"; font.weight: Font.DemiBold; bottomPadding: 6 }
                Repeater { model: p.changed
                    SetRow { text: modelData.key; sub: p.layerNames[modelData.layer] + ": was " + modelData.was + ", now " + modelData.now; line: true
                        LinkText { anchors.verticalCenter: parent.verticalCenter; text: "Show"; onClicked: { p.lyr = modelData.layer; p.sel = modelData.i } }
                        MorphButton { text: "Put back"; enabled: kbd.connected; onClicked: kbd.assign(modelData.layer, modelData.i, modelData.wasCode) } } }
                Item { width: 1; height: 12 }
                Row { spacing: 16
                    HoldButton { objectName: "putAllBack"; text: "Put all back"; enabled: kbd.connected && p.changed.length > 0; onConfirmed: kbd.putAllBack() }
                    LinkText { anchors.verticalCenter: parent.verticalCenter; text: "Earlier keymaps"; onClicked: nav.go("backup") } } }
            Fold { title: "Board shape"; sub: "Which switches are soldered in. Set once."
                body: Column { Repeater { model: kbd.optionNames
                    SettingToggle { text: modelData[1]; enabled: kbd.connected; checked: { p.rev; return kbd.option(modelData[0]) } onToggled: (v) => kbd.setOption(modelData[0], v) } } } }
        }

        // ---- the chosen key
        Item { id: insp; objectName: "inspector"; width: rows.side ? 300 : parent.width; x: rows.side ? parent.width - width : 0; height: ic.height + ic.y * 2
            y: rows.side ? Math.max(0, Math.min(p.contentY - p.start, rows.height - height)) : left.height + 24            // stays in view
            Sheet { around: ic }
            Rectangle { visible: rows.side && !Theme.glass; x: -12; width: 1; height: Math.max(parent.height, 200); color: Theme.border }
            Column { id: ic; x: Theme.glass ? 16 : rows.side ? 12 : 0; y: Theme.glass ? 8 : 0; width: parent.width - x - y * 2; spacing: 12
                Txt { width: parent.width; wrapMode: Text.WordWrap; text: p.sel < 0 ? "No key chosen" : p.info.key || ""; font.pixelSize: Theme.fs(18); font.weight: Font.DemiBold }
                Say { visible: p.sel < 0; text: "Click a key, or move with the arrow keys. The knob and the screen can be clicked too." }
                Column { visible: p.sel >= 0; width: parent.width; spacing: 12
                    Say { text: "On " + p.layerNames[p.lyr] + (p.info.thru ? ": the same as on Base" : "") }
                    SetRow { line: false; text: p.info.hold ? "Tap" : "Sends"; Txt { objectName: "tapText"; anchors.verticalCenter: parent.verticalCenter; text: p.info.thru ? "As on Base" : p.info.tap || "Nothing"; font.weight: Font.DemiBold } }
                    SetRow { line: true; text: "While held"; sub: p.info.canHold ? "A second job for this key" : "Only a normal key can have a second job"
                        Dropdown { objectName: "holdPick"; width: 128; enabled: p.can && p.info.canHold === true; model: ["Nothing"].concat(services.smart.holds); current: p.info.hold || "Nothing"; popupHeight: 340
                            onPicked: (v) => { if (v === "Nothing") kbd.assign(p.lyr, p.sel, p.info.plain); else { var c = services.smart.twoJobs(p.info.tapName, v); if (c >= 0) kbd.assign(p.lyr, p.sel, c) } } } }
                    SetRow { visible: !!p.info.was; line: true; text: "Before"; sub: p.info.was || ""
                        MorphButton { objectName: "putBack"; text: "Put back"; enabled: p.can; onClicked: kbd.assign(p.lyr, p.sel, p.info.wasCode) } }
                    Say { visible: p.info.knob === true; text: "With Ctrl held, the knob turns the screen's menu whatever is set here." }
                    Column { id: risky; objectName: "risky"; property int code: 0; visible: false; width: parent.width; spacing: 8
                        Txt { width: parent.width; wrapMode: Text.WordWrap; color: Theme.bad; font.pixelSize: Theme.fs(13); text: "That is a system code: pressing it can restart the keyboard or erase its settings." }
                        Row { spacing: 8
                            HoldButton { text: "Write it anyway"; onConfirmed: { risky.visible = false; kbd.assign(p.lyr, p.sel, risky.code) } }
                            MorphButton { text: "No"; onClicked: risky.visible = false } } }
                    Fold { title: "Custom code"; sub: p.info.code || ""
                        body: Column { spacing: 8; width: parent.width
                            Row { spacing: 8
                                Field { id: hx; objectName: "customCode"; width: 120; placeholder: "0x0004"; onAccepted: ap.clicked() }
                                MorphButton { id: ap; text: "Apply"; enabled: p.can
                                    onClicked: { var c = kbd.parseCode(hx.text); err.visible = c < 0; if (c >= 0) p.write(c) } } }
                            Txt { id: err; visible: false; width: parent.width; wrapMode: Text.WordWrap; color: Theme.bad; font.pixelSize: Theme.fs(13); text: "Enter a hexadecimal code between 0000 and FFFF, for example 0x0004 or 04." } } } } } }
    }
    onSelChanged: risky.visible = false
}
