import QtQuick
import QtQuick.Controls.Basic as C

// Keymap: the chosen key on the left, every job it can have on the right. The keyboard above is where keys are chosen.
Item {
    id: p
    property int sel: -1
    property string pane: "jobs"                // jobs | changes | shape
    property int rev: 0
    property string status: ""                  // "done" for a moment after a change arrived
    property string problem: ""
    property var tried: null
    property int risky: -1
    readonly property int lyr: board.layer
    readonly property bool on: board.link === "on"
    readonly property bool can: sel >= 0 && on
    readonly property var info: { rev; return sel >= 0 ? board.about(lyr, sel) : ({}) }
    property var changed: board.changes()
    property var hints: kbd.hints()
    property int under: 0                        // room the save bar takes
    readonly property int foot: (Ui.glass ? 0 : 22) + under      // the jobs run to the edge of the window, the rest ends before it
    readonly property bool tight: height - foot < 262
    readonly property string note: info.changed ? "was " + info.wasShort : ""
    signal wantKey(int i)
    signal wantBoard()
    function layerSays() { return board.layerNames[lyr] || "Base" }
    function focusJobs() { find.forceActiveFocus() }
    function write(code) {
        if (!can) return
        problem = ""; status = ""
        if (kbd.isRisky(code)) { risky = code; return }
        send(code)
    }
    function send(code) { risky = -1; tried = {layer: lyr, i: sel, code: code}; board.write(lyr, sel, code) }
    onSelChanged: { risky = -1; problem = ""; status = "" }
    Connections { target: board
        function onSearchWanted(words) { p.pane = "jobs"; find.text = words }
        function onKeysChanged() { p.rev++; later.restart() }
        function onLayerChanged() { p.rev++; p.problem = ""; p.status = "" }
        function onWritten(i) { if (i === p.sel) { p.status = "done"; said.restart() } }
        function onRefused(i, why) { p.problem = why; if (i !== p.sel) p.wantKey(i); p.problem = why } }
    Timer { id: later; interval: 60; onTriggered: { p.changed = board.changes(); p.hints = kbd.hints() } }        // the slower sums, after the picture
    Timer { id: said; interval: 2600; onTriggered: p.status = "" }

    // ---------------------------------------------------------------- the chosen key
    Item { id: lef; width: 252; height: parent.height - p.foot
        component Fact: Item { id: fa; property string name: ""; property string value: ""; property bool strong: false; default property alias act: ar.data
            width: lef.width; height: p.tight ? 32 : 42
            Tx { anchors.verticalCenter: parent.verticalCenter; text: fa.name; color: Ui.dim }
            Tx { x: 66; width: parent.width - 66 - ar.width - 8; anchors.verticalCenter: parent.verticalCenter; text: fa.value; elide: Text.ElideRight; font.weight: fa.strong ? Font.DemiBold : Font.Normal }
            Row { id: ar; anchors.right: parent.right; anchors.verticalCenter: parent.verticalCenter }
            Rectangle { anchors.top: parent.top; width: parent.width; height: 1; color: Ui.hair } }

        // no keyboard, or none chosen
        Column { visible: !p.on || p.sel < 0; width: parent.width; spacing: 6
            Tx { objectName: "benchTitle"; width: parent.width; text: p.on ? "Choose a key" : board.linkSays.title; font.pixelSize: p.on ? Ui.title : Ui.fs(23); font.weight: Font.DemiBold; wrapMode: Text.WordWrap; lineHeight: 0.98 }
            Tx { width: parent.width; wrapMode: Text.WordWrap; lineHeight: 1.12; color: Ui.dim; text: p.on ? "Click it on the keyboard, or move there with the arrow keys. The knob can be chosen too: its left side, its right side and its middle." : board.linkSays.text }
            Item { width: 1; height: 4 }
            Row { spacing: 12; visible: board.link !== "on"
                Btn { objectName: "tryAgain"; visible: board.link !== "busy"; text: "Look again"; onClicked: kbd.connect() }
                Busy { visible: board.link === "busy"; s: 8 } } }

        Column { visible: p.on && p.sel >= 0; width: parent.width
            Tx { objectName: "keyTitle"; width: parent.width; text: p.info.key || ""; font.pixelSize: p.tight ? Ui.fs(24) : Ui.title; font.weight: Font.DemiBold; elide: Text.ElideRight; lineHeight: 0.95 }
            Item { width: parent.width; height: p.tight ? 24 : 30
                Row { spacing: 7; y: 1
                    Busy { visible: p.info.waits === true; s: 6; anchors.verticalCenter: parent.verticalCenter }
                    Lamp { visible: p.status === "done" && !p.info.waits; s: 6; anchors.verticalCenter: parent.verticalCenter }
                    Tx { objectName: "keyStatus"; text: p.info.waits ? "Sending" : p.status === "done" ? "On the keyboard" : "On " + p.layerSays(); font.pixelSize: Ui.small; color: Ui.dim } } }
            // the knob: which way
            Item { visible: p.info.knob === true; width: parent.width; height: visible ? 34 : 0
                Tabs { objectName: "knobTabs"; label: "Knob"; model: ["Turn left", "Press", "Turn right"]; gap: 22; px: Ui.small; current: board.knob.indexOf(p.sel); onPicked: (i) => p.wantKey(board.knob[i]) } }
            Fact { name: p.info.hold ? "Tap" : "Does"; value: p.info.thru ? "Same as on Base" : p.info.tap || ""; strong: true; objectName: "tapFact" }
            Fact { visible: p.info.canHold === true && !(p.tight && (p.problem !== "" || p.risky >= 0)); name: "Hold"; value: ""
                Drop { objectName: "holdPick"; plain: true; width: lef.width - 58; enabled: p.can; model: ["Nothing"].concat(services.smart.holds); current: p.info.hold || "Nothing"
                    onPicked: (v) => { if (v === "Nothing") p.write(p.info.plain); else { var c = services.smart.twoJobs(p.info.tapName, v); if (c >= 0) p.write(c) } } } }
            Fact { visible: p.info.changed === true; name: "Before"; value: p.info.was || ""
                Btn { objectName: "putBack"; kind: "text"; text: "Put back"; onClicked: p.write(p.info.wasCode) } }
            Item { width: 1; height: p.tight ? 2 : 8 }
            // it did not work: what happened, what now
            Column { visible: p.problem !== ""; width: parent.width; spacing: 4
                Row { spacing: 8; Ic { name: "warn"; c: Ui.bad; anchors.verticalCenter: parent.verticalCenter } Tx { text: "Not changed"; color: Ui.bad; font.weight: Font.DemiBold } }
                Tx { objectName: "problem"; width: parent.width; wrapMode: Text.WordWrap; color: Ui.dim; font.pixelSize: Ui.small; text: p.problem + " The key does what it did before." }
                Btn { objectName: "again"; kind: "text"; text: "Try again"; onClicked: { var t = p.tried; p.problem = ""; if (t) board.write(t.layer, t.i, t.code) } } }
            Column { visible: p.risky >= 0; width: parent.width; spacing: 8; objectName: "risky"
                Tx { width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: Ui.small; color: Ui.bad; text: "That is a system code. Pressing the key could restart the keyboard or erase its settings." }
                Row { spacing: 8; Hold { text: "Hold to use it"; onConfirmed: p.send(p.risky) } Btn { text: "No"; onClicked: p.risky = -1 } } } }

        // always in reach, at the foot
        Row { anchors.bottom: parent.bottom; spacing: 18; visible: p.on && !(p.tight && (p.problem !== "" || p.risky >= 0))
            Btn { objectName: "changesLink"; kind: "text"; height: 24; visible: p.changed.length > 0 || p.hints.length > 0
                text: p.changed.length ? p.changed.length + (p.changed.length === 1 ? " change" : " changes") : "Check"; icon_: p.hints.length ? "warn" : ""; onClicked: p.pane = p.pane === "changes" ? "jobs" : "changes" }
            Btn { objectName: "shapeLink"; kind: "text"; height: 24; text: "Board shape"; onClicked: p.pane = p.pane === "shape" ? "jobs" : "shape" } }
    }

    // ---------------------------------------------------------------- the right side: one of three
    Item { id: rig; x: lef.width + 44; width: parent.width - x; height: parent.height
        component Pane: Item { id: pn; property string name: ""; property int side: 1; readonly property bool here: p.pane === name
            width: rig.width; height: rig.height; visible: opacity > 0; enabled: here; opacity: here ? 1 : 0; x: here ? 0 : 26 * side
            Behavior on opacity { NumberAnimation { duration: pn.here ? Ui.quick : Ui.d(90) } }
            Behavior on x { NumberAnimation { duration: pn.here ? Ui.turn : Ui.d(90); easing.type: Easing.OutCubic } } }

        Pane { name: "jobs"; side: -1; objectName: "jobs"
            readonly property bool wide: !p.tight
            Tabs { id: groups; objectName: "groups"; label: "Kinds of keybinds"; visible: parent.wide; column: true; width: 128; y: 4; rowH: Math.min(25, (rig.height - p.foot - 4) / count); px: Ui.fs(14)
                readonly property int count: board.jobs.length + 1
                model: board.jobs.map(function (g) { return g.title }).concat(["By code"]); current: find.text !== "" ? -1 : list.group; onPicked: (i) => list.show(i) }
            Entry { id: find; objectName: "search"; x: parent.wide ? 140 : 0; width: 230; icon_: "find"; clear: true; placeholderText: "Search all keybinds"
                onTextChanged: { list.stop(); list.contentY = 0; chips.cur = -1 }
                Keys.onDownPressed: chips.enter(); Keys.onEscapePressed: { if (text) text = ""; else p.wantBoard() } }
            Drop { visible: !parent.wide; x: 242; width: 150; model: groups.model; current: groups.model[list.group] || ""; onPicked: (v) => list.show(groups.model.indexOf(v)) }
            Tx { visible: !p.can && parent.wide; x: find.x + find.width + (parent.wide ? 16 : 172); width: rig.width - x; elide: Text.ElideRight; y: (find.height - height) / 2; color: Ui.dim; font.pixelSize: Ui.small; text: p.on ? "Choose a key first" : "Needs the keyboard" }

            Flickable { id: list; objectName: "jobList"; x: find.x - 4; y: 46; width: parent.width - x; height: parent.height - y; contentHeight: chips.height + 12 + p.foot; clip: true; boundsBehavior: Flickable.StopAtBounds; interactive: false
                property int group: 0
                property int aim: -1                 // where a click sent it, until it has arrived
                function topOf(i) { var g = gr.itemAt(i); return g ? g.y : byCode.y }
                function look() { if (aim >= 0) return; var g = 0; for (var i = 0; i <= gr.count; i++) if (topOf(i) <= contentY + 30) g = i; if (contentY >= contentHeight - height - 2 && contentHeight > height) g = gr.count; group = g }
                function to(y) { glide.stop(); glide.to = Math.max(0, Math.min(y, contentHeight - height)); if (Ui.moves) glide.start(); else contentY = glide.to }
                function show(i) { if (find.text) find.text = ""; aim = i; group = i; to(topOf(i)) }
                function stop() { glide.stop(); aim = -1 }
                onContentYChanged: look()
                NumberAnimation { id: glide; target: list; property: "contentY"; duration: Ui.turn; easing.type: Easing.OutCubic; onFinished: list.aim = -1 }
                WheelHandler { acceptedDevices: PointerDevice.Mouse | PointerDevice.TouchPad
                    onWheel: (e) => { list.stop(); list.contentY = Math.max(0, Math.min(list.contentHeight - list.height, list.contentY - (e.pixelDelta.y || e.angleDelta.y * 0.7))) } }
                C.ScrollBar.vertical: Bar { onPressedChanged: if (pressed) list.stop() }
                Column { id: chips; objectName: "chips"; x: 4; width: list.width - 24; spacing: 12
                    // one stop for the Tab key; the arrow keys move between the jobs
                    property int cur: -1
                    property var all: []
                    readonly property string q: find.text.trim().toLowerCase()
                    readonly property var hits: q === "" ? [] : board.found(q)
                    readonly property bool none: q !== "" && !hits.some(function (h) { return h.indexOf("1") >= 0 })
                    activeFocusOnTab: true
                    onActiveFocusChanged: if (activeFocus && cur < 0) step(0, 0)
                    function live() { var out = []; for (var g = 0; g < gr.count; g++) { var f = gr.itemAt(g); if (f && f.any) for (var i = 0; i < f.set.count; i++) { var c = f.set.itemAt(i); if (c && c.fits) out.push(c) } } return out }
                    function enter() { forceActiveFocus(); step(0, 0) }
                    property Item at: null
                    function step(dx, dy) { var l = live(); if (!l.length) return; var i = l.indexOf(at)
                        if (i < 0) i = Math.max(0, l.findIndex(function (c) { return c.on }))
                        else if (dx) i = Math.max(0, Math.min(l.length - 1, i + dx))
                        else if (dy) { var a = at.mapToItem(chips, at.width / 2, 0), best = -1, far = 1e9
                            for (var n = 0; n < l.length; n++) { var b = l[n].mapToItem(chips, l[n].width / 2, 0), d = (b.y - a.y) * dy; if (d < 5) continue; var s = d * 4 + Math.abs(b.x - a.x); if (s < far) { far = s; best = n } }
                            if (best < 0) { if (dy < 0) find.forceActiveFocus(); return } i = best }
                        at = l[i]; cur = i; var y = at.mapToItem(chips, 0, 0).y; if (y < list.contentY + 24) list.to(y - 30); else if (y + 40 > list.contentY + list.height) list.to(y + 50 - list.height) }
                    Keys.onLeftPressed: step(-1, 0); Keys.onRightPressed: step(1, 0); Keys.onUpPressed: step(0, -1); Keys.onDownPressed: step(0, 1)
                    Keys.onReturnPressed: if (at) p.write(at.code); Keys.onSpacePressed: if (at) p.write(at.code); Keys.onEscapePressed: p.wantBoard()
                    Accessible.role: Accessible.List; Accessible.name: "Keybinds" + (at && activeFocus ? ", " + at.text : "")
                    Repeater { id: gr; model: board.jobs
                        Column { width: chips.width; spacing: 7; visible: any; property alias set: set
                            readonly property string hits: chips.hits[index] || ""       // one letter per job
                            readonly property bool any: chips.q === "" || hits.indexOf("1") >= 0
                            Tx { text: modelData.title; font.pixelSize: Ui.small; color: Ui.dim }
                            Flow { width: parent.width; spacing: 6; readonly property string hits: parent.hits
                                Repeater { id: set; model: modelData.items
                                    Chip { objectName: "job"; readonly property int code: modelData.code; readonly property bool fits: chips.q === "" || parent.hits.charAt(index) === "1"
                                        visible: fits; text: modelData.name; can: p.can; on: p.can && p.info.plain === code; show: chips.activeFocus && chips.at === this ? "focus" : ""; onClicked: p.write(code) } } } } }
                    Tx { visible: chips.none; width: parent.width; wrapMode: Text.WordWrap; color: Ui.dim; text: "Nothing called \"" + find.text + "\". A number such as 0x0004 can be entered under By code." }
                    Column { id: byCode; visible: chips.q === ""; width: parent.width; spacing: 7
                        Tx { text: "By code"; font.pixelSize: Ui.small; color: Ui.dim }
                        Row { spacing: 8
                            Entry { id: hx; objectName: "customCode"; width: 130; placeholderText: "0x0004"; wrong: bad.visible; onTextChanged: bad.visible = false; onAccepted: use.clicked() }
                            Btn { id: use; text: "Use"; enabled: p.can && hx.text !== ""; onClicked: { var c = kbd.parseCode(hx.text); bad.visible = c < 0; if (c >= 0) p.write(c) } } 
                            Tx { visible: p.can && !bad.visible; height: 34; verticalAlignment: Text.AlignVCenter; color: Ui.dim; font.pixelSize: Ui.small; text: "Now 0x" + ("000" + (p.info.code || 0).toString(16).toUpperCase()).slice(-4) }
                            Tx { id: bad; visible: false; height: 34; verticalAlignment: Text.AlignVCenter; color: Ui.bad; font.pixelSize: Ui.small; text: "Use 0000 to FFFF" } } } } } }

        // what is different since the app opened
        Pane { name: "changes"; objectName: "changes"
            Item { width: parent.width; height: 34
                Btn { kind: "text"; icon_: "left"; text: "Back to the keybinds"; onClicked: p.pane = "jobs" }
                Row { anchors.right: parent.right; spacing: 14; Btn { kind: "text"; text: "Earlier keymaps"; onClicked: nav.go("backup") }
                    Hold { objectName: "putAllBack"; text: "Hold to put all back"; enabled: p.on && p.changed.length > 0; onConfirmed: kbd.putAllBack() } } }
            ListView { y: 46; width: parent.width; height: parent.height - 46; clip: true; model: p.changed; boundsBehavior: Flickable.StopAtBounds; C.ScrollBar.vertical: Bar {}
                header: Column { width: parent ? parent.width - 20 : 0; Repeater { model: p.hints; Row { spacing: 8; height: 28; Ic { name: "warn"; c: Ui.warn; anchors.verticalCenter: parent.verticalCenter } Tx { text: modelData; color: Ui.warn; anchors.verticalCenter: parent.verticalCenter } } } }
                delegate: Item { width: ListView.view.width - 20; height: 42
                    Rectangle { width: parent.width; height: 1; color: Ui.hair }
                    Tx { width: 130; anchors.verticalCenter: parent.verticalCenter; text: modelData.key; font.weight: Font.DemiBold; elide: Text.ElideRight }
                    Tx { x: 138; width: 80; anchors.verticalCenter: parent.verticalCenter; text: board.layerNames[modelData.layer] || ""; color: Ui.dim }
                    Row { x: 222; spacing: 8; anchors.verticalCenter: parent.verticalCenter; Tx { text: modelData.was || "Nothing"; color: Ui.dim } Ic { name: "right"; s: 13; c: Ui.dim; anchors.verticalCenter: parent.verticalCenter } Tx { text: modelData.now || "Nothing" } }
                    Row { anchors.right: parent.right; anchors.verticalCenter: parent.verticalCenter; spacing: 16
                        Btn { kind: "text"; text: "Show"; onClicked: { board.layer = modelData.layer; p.wantKey(modelData.i) } }
                        Btn { kind: "text"; text: "Put back"; enabled: p.on; onClicked: board.write(modelData.layer, modelData.i, modelData.wasCode) } } } } }

        // which switches are soldered in
        Pane { name: "shape"; objectName: "shape"
            Btn { kind: "text"; icon_: "left"; text: "Back to the keybinds"; onClicked: p.pane = "jobs" }
            Tx { x: 170; width: parent.width - x; y: 8; color: Ui.dim; font.pixelSize: Ui.small; elide: Text.ElideRight; text: "Which switches your board has. The keyboard above changes with it." }
            Flickable { y: 46; width: parent.width; height: parent.height - 46; contentHeight: sg.height; clip: true; interactive: contentHeight > height; boundsBehavior: Flickable.StopAtBounds
                Grid { id: sg; columns: 2; columnSpacing: 44; width: parent.width - 6
                    Repeater { model: kbd.optionNames.map(function (o) { return [o[0], ({split_space: "Split space bar", split_lshift: "Split left Shift", iso_enter: "Tall Enter (ISO)", split_rshift: "Split right Shift", split_bspace: "Split Backspace"})[o[0]] || o[1], true] }).concat([["screen", "Screen fitted", false], ["knob", "Knob fitted", false]])
                        Item { width: (sg.width - 44) / 2; height: 42
                            Rectangle { width: parent.width; height: 1; color: Ui.hair }
                            Tx { anchors.verticalCenter: parent.verticalCenter; text: modelData[1] }
                            Flip { anchors.right: parent.right; anchors.rightMargin: 4; anchors.verticalCenter: parent.verticalCenter; enabled: p.on; Accessible.name: modelData[1]
                                checked: { p.rev; board.screenFitted; board.knobFitted; return modelData[2] ? kbd.option(modelData[0]) : modelData[0] === "screen" ? board.screenFitted : board.knobFitted }
                                onToggled: { if (modelData[2]) kbd.setOption(modelData[0], checked); else board.setFitted(modelData[0], checked) } } } } } } }
    }
}
