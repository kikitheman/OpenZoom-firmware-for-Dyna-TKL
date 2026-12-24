import QtQuick
import QtQuick.Effects

// The keyboard: 356.5 x 139 mm in silver or gunmetal, every key, the screen, the knob and the three lamps where they really are.
// It is the way to choose a key (click, or arrow keys) and it shows what the keyboard does now. `u` = the width of one key.
Item {
    id: b
    property real u: 53
    property int sel: -1
    property bool pick: true                    // keys can be chosen
    property real glow: 0.55                    // how strongly the lights are shown (1 = as bright as they are)
    property bool awake: true                   // false: asleep, legends faint, lights and screen off
    property Trio trio: null                    // what the three lamps show
    property bool lively: true                  // the lights may move (the window is seen)
    property string note: ""                    // on the chosen key: what it was before
    property int shakes: 0                      // raise it: the chosen key says no
    signal picked(int i)
    signal entered()
    property bool byMouse: false
    readonly property bool ringed: activeFocus && !byMouse
    property int hot: -1
    property int low: -1
    property var over: null                     // other lights than the keyboard shows now, {effect, hue, sat, val, speed, ...}
    readonly property var light: over || board.light
    property var tint: ({})                     // marked keys, by number: {c: cap colour, ink, line: colour of a frame, mark: a letter}
    property bool multi: false                  // several keys and the lights of the case can be chosen, also with a box
    property var many: ({})                     // the chosen ones: number -> true
    signal chosen(var ids, bool add)
    readonly property bool lit: awake && (light.effect || 0) > 0
    readonly property bool moving: lit && [2, 3, 4, 5, 6, 7, 9, 10, 11, 12].indexOf(light.effect) >= 0
    property real clock: 0
    readonly property var at: { rev; return sel >= 0 ? board.at(sel) : ({}) }
    property int rev: 0
    width: u * 18.71; height: u * 7.3
    activeFocusOnTab: pick || multi
    Accessible.role: Accessible.Grouping
    Accessible.name: "Keyboard. " + (at.says ? at.says + " chosen" : "Use the arrow keys to choose a key")
    Connections { target: board; function onKeysChanged() { b.rev++ } function onShapeChanged() { b.rev++; if (b.sel >= 0 && board.at(b.sel).idx === undefined) b.picked(-1) } }
    function go(dx, dy) { byMouse = false; var i = board.beside(sel, dx, dy); if (i !== sel) picked(i) }
    Keys.onLeftPressed: go(-1, 0)
    Keys.onRightPressed: go(1, 0)
    Keys.onUpPressed: go(0, -1)
    Keys.onDownPressed: go(0, 1)
    Keys.onReturnPressed: entered()
    Keys.onSpacePressed: if (multi && sel >= 0) chosen([sel], true)
    Keys.onEscapePressed: picked(-1)
    // the clock of the lights: 30 pictures a second are enough for slow colours, and it stops when nobody looks
    property var hits: []                       // the made-up presses of "Reactive"
    property real loud: 0.6
    Timer { running: b.moving && b.lively && b.glow > 0; interval: 33; repeat: true; onTriggered: { b.clock += 33; if (b.light.effect === 7) b.press(); else if (b.light.effect >= 10 && b.light.effect <= 11) b.listen() } }
    function press() { if (hits.length && clock - hits[hits.length - 1].at < 240) return; var all = board.lamps; if (all.length) hits = hits.slice(-11).concat([{led: all[Math.floor(Math.random() * all.length)].led, at: clock}]) }
    function listen() { var real_ = board.loudness(), beat = clock % 500 / 500        // no sound to follow: 120 beats a minute
        var to = real_ >= 0 ? real_ : 0.25 + 0.7 * Math.pow(1 - beat, 2) * (Math.floor(clock / 500) % 4 === 3 ? 0.6 : 1); loud += (to - loud) * (to > loud ? 0.6 : 0.3) }

    RectangularShadow { anchors.fill: parent; anchors.margins: 14; radius: 20; blur: 60; spread: 2; offset: Qt.vector2d(0, 26); color: Ui.light ? "#4d101416" : "#b0000000" }
    RectangularShadow { anchors.fill: parent; radius: b.u * 0.2; blur: 8; offset: Qt.vector2d(0, 3); color: Ui.light ? "#40101416" : "#80000000" }
    Rectangle { id: body; anchors.fill: parent; radius: b.u * 0.2; antialiasing: true
        gradient: Gradient { orientation: Gradient.Horizontal
            GradientStop { position: 0; color: Ui.metal[0] } GradientStop { position: 0.35; color: Ui.metal[1] } GradientStop { position: 0.7; color: Ui.metal[2] } GradientStop { position: 1; color: Ui.metal[3] } }
        Rectangle { anchors.fill: parent; radius: parent.radius
            gradient: Gradient { GradientStop { position: 0; color: Ui.light ? "#66ffffff" : "#18ffffff" } GradientStop { position: 0.06; color: "#00ffffff" } GradientStop { position: 0.93; color: "#00000000" } GradientStop { position: 1; color: Ui.light ? "#22000000" : "#55000000" } } }
        Rectangle { anchors.fill: parent; radius: parent.radius; color: "transparent"; border.width: 1; border.color: Ui.metalEdge } }

    Item { id: field; x: Math.round(b.u * 0.23); y: Math.round(b.u * 0.5); width: b.u * 18.25; height: b.u * 6.25
        // the openings, and the light in them
        Repeater { model: board.wells
            Rectangle { x: modelData[0] * b.u - 3; y: modelData[1] * b.u - 3; width: modelData[2] * b.u + 6; height: modelData[3] * b.u + 6; radius: 7; color: Ui.well; border.width: 1; border.color: Ui.light ? "#9fa5a5" : "#08090a" } }
        Rectangle { x: 16.25 * b.u - 2; y: 5.05 * b.u; width: b.u + 4; height: b.u * 0.4; color: Ui.well }
        Repeater { model: (b.light.effect || 0) > 0 ? board.wells : []
            KeyLight { x: modelData[0] * b.u; y: modelData[1] * b.u; x0: modelData[0]; y0: modelData[1]; u: b.u; ms: b.clock; light: b.light; still: !b.lively; hits: b.hits; loud: b.loud; span: modelData[2]; height: modelData[3] * b.u
                width: Math.max(0, Math.min(modelData[2], wave.at - modelData[0])) * b.u; opacity: 0.95 * b.glow } }

        // the caps: first their sides, then the light on them, then their tops
        Repeater { model: board
            Rectangle { visible: model.kind === "key"; readonly property color c: model.dark ? Ui.capDark : Ui.cap
                x: model.kx * b.u + 1.5; y: model.ky * b.u + 1.5; width: model.kw * b.u - 3; height: model.kh * b.u - 3; radius: 5.5
                Rectangle { visible: model.kh > 1; x: -0.25 * b.u; width: b.u * 0.6; height: b.u - 3; radius: 5.5; z: -1; color: Qt.darker(parent.c, Ui.light ? 1.2 : 1.32) }
                gradient: Gradient { GradientStop { position: 0; color: Qt.darker(c, Ui.light ? 1.10 : 1.16) } GradientStop { position: 0.75; color: Qt.darker(c, Ui.light ? 1.22 : 1.35) } GradientStop { position: 1; color: Qt.darker(c, Ui.light ? 1.42 : 1.7) } } } }
        Repeater { model: (b.light.effect || 0) > 0 ? board.wells : []
            KeyLight { x: modelData[0] * b.u; y: modelData[1] * b.u; x0: modelData[0]; y0: modelData[1]; u: b.u; ms: b.clock; light: b.light; still: !b.lively; hits: b.hits; loud: b.loud; span: modelData[2]; height: modelData[3] * b.u
                width: Math.max(0, Math.min(modelData[2], wave.at - modelData[0])) * b.u; opacity: 0.42 * b.glow } }
        Item { id: wave; property real at: b.lit ? 18.5 : 0          // how far from the left the light has come
            Behavior on at { NumberAnimation { duration: b.lit ? Ui.d(620) : Ui.quickOut; easing.type: Easing.InOutQuad } } }

        Repeater { model: board
            Item { id: cap; visible: model.kind === "key"
                readonly property bool chosen: b.sel === model.idx && !b.multi
                readonly property bool down: b.low === model.idx
                readonly property color own: model.dark ? Ui.capDark : Ui.cap
                readonly property var t: b.tint[model.idx]
                property color c: chosen ? Ui.accent : t !== undefined && t.c !== undefined ? t.c : b.hot === model.idx ? (Ui.light ? Qt.lighter(own, model.dark ? 1.14 : 1.03) : Qt.lighter(own, 1.16)) : own
                Behavior on c { ColorAnimation { duration: Ui.press } }
                readonly property real rim: Math.round(b.u * 0.12)
                x: model.kx * b.u + 1.5 + rim; y: model.ky * b.u + 4.5; width: model.kw * b.u - 3 - 2 * rim; height: model.kh * b.u - Math.round(b.u * 0.31)
                Accessible.role: Accessible.Button; Accessible.name: model.says || ""; Accessible.checked: chosen; Accessible.onPressAction: b.picked(model.idx)
                Rectangle { id: cover; width: parent.width; height: parent.height; radius: 5; opacity: b.lit && !cap.chosen ? 0.92 : 1; y: cap.down ? 2.5 : 0
                    Behavior on y { NumberAnimation { duration: Ui.press; easing.type: Easing.OutQuad } }
                    gradient: Gradient { GradientStop { position: 0; color: Qt.lighter(cap.c, Ui.light ? 1.0 : 1.10) } GradientStop { position: 1; color: Qt.darker(cap.c, 1.035) } }
                    border.width: 1; border.color: Ui.light ? (model.dark || cap.chosen ? "#16ffffff" : "#70ffffff") : "#0cffffff" }
                Rectangle { visible: model.kh > 1; x: -0.25 * b.u; y: cover.y; width: b.u * 0.5; height: b.u - Math.round(b.u * 0.31); radius: 5; color: cap.c; opacity: cover.opacity; z: -1 }
                Item { x: Math.round(b.u * 0.11); y: Math.round(b.u * 0.09) + cover.y; width: parent.width - x - 2; height: parent.height - y - 3 + cover.y
                    // waking up: the legends rise from left to right
                    opacity: b.awake ? (model.thru ? 0.45 : 1) : 0.30
                    Behavior on opacity { SequentialAnimation { PauseAnimation { duration: b.awake ? Ui.d(model.kx * 21) : 0 } NumberAnimation { duration: b.awake ? Ui.d(260) : Ui.quickOut; easing.type: Easing.OutCubic } } }
                    transform: Translate { y: b.awake ? 0 : 4; Behavior on y { SequentialAnimation { PauseAnimation { duration: b.awake ? Ui.d(model.kx * 21) : 0 } NumberAnimation { duration: b.awake ? Ui.d(300) : Ui.quickOut; easing.type: Easing.OutCubic } } } }
                    Tx { visible: cap.t !== undefined && cap.t.mark !== undefined; text: visible ? cap.t.mark : ""; anchors.right: parent.right; anchors.rightMargin: 3; anchors.bottom: parent.bottom; font.pixelSize: Math.max(11, Math.round(b.u * 0.28)); font.weight: Font.Bold; color: visible && cap.t.line !== undefined ? cap.t.line : Ui.ink; Accessible.ignored: true }
                    Legend { width: parent.width - (cap.chosen && was.visible ? was.implicitWidth + 6 : 0); height: parent.height; text: model.legend || ""; strong: cap.chosen; big: Math.round(b.u * 0.31); small: Math.max(9, Math.round(b.u * 0.225))
                        ink: cap.chosen ? Ui.accentInk : cap.t !== undefined && cap.t.ink !== undefined ? cap.t.ink : model.dark ? Ui.capDarkInk : Ui.capInk }
                    Text { visible: text !== ""; text: model.hold || ""; anchors.bottom: parent.bottom; anchors.bottomMargin: 1; width: parent.width; elide: Text.ElideRight; textFormat: Text.PlainText; font.family: Ui.narrow; font.pixelSize: Math.max(9, Math.round(b.u * 0.2)); font.weight: Font.Medium; opacity: 0.75
                        color: cap.chosen ? Ui.accentInk : model.dark ? Ui.capDarkInk : Ui.capInk }
                    Text { id: was; visible: cap.chosen && b.note !== "" && model.kw >= 1.5 && b.u >= 46; text: b.note; anchors.right: parent.right; anchors.rightMargin: 3; y: 2; textFormat: Text.PlainText; font.family: Ui.narrow; font.pixelSize: Math.max(9, Math.round(b.u * 0.2)); color: Ui.accentInk; opacity: 0.8 } }
                // marked by the page, or one of several chosen keys: a frame round the whole key
                Rectangle { readonly property bool one: b.multi && b.many[model.idx] === true; readonly property bool marked: cap.t !== undefined && cap.t.line !== undefined
                    visible: one || marked; x: -cap.rim - 1.5; y: -4.5; width: model.kw * b.u; height: model.kh * b.u; radius: 7; color: "transparent"; border.width: one ? 3 : 2; border.color: one ? "#ffffff" : marked ? cap.t.line : "transparent"
                    Rectangle { visible: parent.one; anchors.fill: parent; anchors.margins: 2.5; radius: 5; color: "transparent"; border.width: 1; border.color: "#c0000000" }
                    Rectangle { visible: parent.one; anchors.fill: parent; anchors.margins: -1; radius: 8; color: "transparent"; border.width: 1; border.color: "#c0000000" } }
                // changed since the app opened: a small diamond; on its way to the keyboard: an empty one
                Lamp { visible: model.changed === true || model.waits === true; s: 4.5; fill: model.waits ? 0 : 1; anchors.right: parent.right; anchors.rightMargin: 4; y: parent.height - 11; c: cap.chosen ? Ui.accentInk : model.dark || !Ui.light ? "#8fcfba" : Ui.accent } } }

        // the screen, two keys wide
        Rectangle { visible: board.screenFitted; x: 15.25 * b.u + 1; y: 1; width: b.u * 2 - 2; height: b.u - 2; radius: 6; color: "#08090a"; border.width: 1; border.color: Ui.light ? "#8f9696" : "#000000"
            Image { anchors.fill: parent; anchors.margins: 3; source: "image://themepreview/frame?" + themeModel.revision; fillMode: Image.PreserveAspectFit; cache: false; mipmap: true; asynchronous: true; retainWhileLoading: true
                opacity: b.awake ? 1 : 0; Behavior on opacity { SequentialAnimation { PauseAnimation { duration: b.awake ? Ui.d(160) : 0 } NumberAnimation { duration: b.awake ? Ui.d(320) : Ui.quickOut } } } } }
        // the knob, one key wide: its left and right part stand for turning it
        Item { id: knob; visible: board.knobFitted; x: 17.25 * b.u; width: b.u; height: b.u
            readonly property int part: board.knob.indexOf(b.sel) >= 0 && b.sel >= 0 ? board.knob.indexOf(b.sel) : -1
            readonly property int over: b.hot >= 0 ? board.knob.indexOf(b.hot) : -1
            Rectangle { anchors.centerIn: parent; width: b.u * 0.94; height: width; radius: width / 2; color: Ui.light ? "#aeb3b3" : "#1c1e20" }
            Rectangle { id: cover; anchors.centerIn: parent; anchors.verticalCenterOffset: b.low >= 0 && b.low === board.knob[1] ? 1 : -1; width: b.u * 0.86; height: width; radius: width / 2; antialiasing: true
                gradient: Gradient { GradientStop { position: 0; color: Ui.light ? "#f3f5f4" : "#6b7174" } GradientStop { position: 1; color: Ui.light ? "#b9bebd" : "#33373a" } }
                rotation: 0
                Item { id: grip; anchors.fill: parent; rotation: knob.over === 0 || knob.part === 0 ? -14 : knob.over === 2 || knob.part === 2 ? 14 : 0
                    Behavior on rotation { enabled: Ui.moves; SpringAnimation { spring: Ui.spring; damping: Ui.damping; epsilon: 0.2 } }
                    Repeater { model: 36; Rectangle { x: cover.width / 2 - 0.5; y: 1; width: 1; height: 4; antialiasing: true; color: Ui.light ? "#3a000000" : "#66000000"; transform: Rotation { origin.x: 0.5; origin.y: cover.width / 2 - 1; angle: index * 10 } } } }
                Rectangle { anchors.centerIn: parent; width: parent.width * 0.70; height: width; radius: width / 2; readonly property bool sel: knob.part === 1
                    gradient: Gradient { GradientStop { position: 0; color: knob.part >= 0 ? Qt.darker(Ui.accent, 1.06) : Ui.light ? "#cfd3d2" : "#3f4447" } GradientStop { position: 1; color: knob.part >= 0 ? Ui.accent : Ui.light ? "#eceeed" : "#575d60" } }
                    Ic { visible: knob.part >= 0 || knob.over >= 0; anchors.centerIn: parent; s: Math.round(b.u * 0.3); name: ["turnleft", "push", "turnright"][knob.over >= 0 ? knob.over : knob.part] || "push"; c: knob.part >= 0 ? Ui.accentInk : Ui.light ? Ui.capInk : Ui.capDarkInk } } } }
        // the three lamps, where the board has them
        Repeater { model: [17.4, 17.75, 18.1]
            Item { visible: !b.multi; x: modelData * b.u; y: 3.63 * b.u; readonly property real f: b.trio ? [b.trio.a, b.trio.b, b.trio.c][index] : 1; readonly property real more: b.trio ? b.trio.flash : 0
                RectangularShadow { anchors.centerIn: parent; width: 9; height: 9; rotation: 45; radius: 2; blur: 12 + 10 * parent.more; spread: 2 + 4 * parent.more; color: "#8ff0d2"; opacity: parent.f * (0.8 + 0.2 * parent.more) }
                Rectangle { anchors.centerIn: parent; width: 9; height: 9; rotation: 45; radius: 1; antialiasing: true; color: Ui.light ? "#8d9493" : "#1a1c1e" }
                Rectangle { anchors.centerIn: parent; width: 9; height: 9; rotation: 45; radius: 1; antialiasing: true; color: "#e4fff6"; opacity: parent.f } } }

        // where every light has its own colour: the same three, and the five at the corner of the case, each with its colour
        Repeater { model: b.multi ? board.caseLights : []
            Item { id: lp; readonly property bool one: b.many[modelData.id] === true; readonly property var at: b.lampAt(index)
                x: at[0] * b.u; y: at[1] * b.u
                Accessible.role: Accessible.Button; Accessible.name: modelData.label + (one ? ", chosen" : ""); opacity: modelData.front && b.trio && b.trio.playing ? 0.25 + 0.75 * [b.trio.a, b.trio.b, b.trio.c][index] : 1; Accessible.onPressAction: b.chosen([modelData.id], true)
                Rectangle { anchors.centerIn: parent; width: modelData.front ? 13 : 16; height: width; rotation: modelData.front ? 45 : 0; radius: modelData.front ? 2 : 8; antialiasing: true; color: modelData.colour; border.width: lp.one ? 3 : 1.5; border.color: lp.one ? "#ffffff" : "#60000000"
                    Rectangle { visible: lp.one; anchors.fill: parent; anchors.margins: -1.5; radius: parent.radius + 1.5; color: "transparent"; border.width: 1.5; border.color: "#c0000000"; antialiasing: true } } } }
        Rectangle { visible: b.box !== null; color: Ui.a(Ui.accent, 0.22); border.width: 1; border.color: Ui.accent; radius: 3
            x: b.box ? Math.min(b.box.x0, b.box.x1) : 0; y: b.box ? Math.min(b.box.y0, b.box.y1) : 0; width: b.box ? Math.abs(b.box.x1 - b.box.x0) : 0; height: b.box ? Math.abs(b.box.y1 - b.box.y0) : 0 }

        // one ring for the chosen key: it glides, it is never drawn twice
        Rectangle { id: ring; readonly property bool there: b.sel >= 0 && b.at.kx !== undefined && (!b.multi || b.ringed); readonly property bool round: there && b.at.kind !== "key"
            property real shake: 0
            visible: opacity > 0; opacity: there ? 1 : 0; Behavior on opacity { NumberAnimation { duration: Ui.quickOut } }
            property real tx: there ? b.at.kx * b.u : tx; property real ty: there ? b.at.ky * b.u : ty; property real tw: there ? b.at.kw * b.u : tw; property real th: there ? b.at.kh * b.u : th
            x: tx - 3 + shake; y: ty - 3; width: tw + 6; height: th + 6; radius: round ? width / 2 : 9
            Behavior on tx { enabled: ring.opacity > 0 && Ui.moves; SmoothedAnimation { duration: 170; velocity: -1 } }
            Behavior on ty { enabled: ring.opacity > 0 && Ui.moves; SmoothedAnimation { duration: 170; velocity: -1 } }
            Behavior on tw { enabled: ring.opacity > 0 && Ui.moves; SmoothedAnimation { duration: 170; velocity: -1 } }
            Behavior on th { enabled: ring.opacity > 0 && Ui.moves; SmoothedAnimation { duration: 170; velocity: -1 } }
            color: "transparent"; border.width: 2; border.color: Ui.light ? Ui.accent : Ui.accentText
            Rectangle { visible: b.ringed; anchors.fill: parent; anchors.margins: -4; radius: parent.radius + 4; color: "transparent"; border.width: 2; border.color: Ui.light ? "#ffffff" : "#eceeed" }
            SequentialAnimation { id: no; loops: 2; NumberAnimation { target: ring; property: "shake"; to: 5; duration: Ui.d(45) } NumberAnimation { target: ring; property: "shake"; to: -5; duration: Ui.d(70) } NumberAnimation { target: ring; property: "shake"; to: 0; duration: Ui.d(45) } } }

        MouseArea { objectName: "boardBox"; visible: b.multi; anchors.fill: parent; anchors.margins: -Math.round(b.u * 0.23); anchors.bottomMargin: -Math.round(b.u * 0.5); z: 3; preventStealing: true
            property bool moved: false; property real sx: 0; property real sy: 0
            function put(e) { return {x: e.x + x, y: e.y + y} }
            onPressed: (e) => { b.byMouse = true; b.forceActiveFocus(); var q = put(e); sx = q.x; sy = q.y; moved = false }
            onPositionChanged: (e) => { var q = put(e); if (!moved && Math.abs(q.x - sx) < 5 && Math.abs(q.y - sy) < 5) return; moved = true; b.box = {x0: sx, y0: sy, x1: q.x, y1: q.y} }
            onReleased: (e) => { var q = put(e), u = b.u, ids = board.within(sx / u, sy / u, (moved ? q.x : sx) / u, (moved ? q.y : sy) / u); b.box = null
                for (var i = 0; i < board.caseLights.length; i++) { var a = b.lampAt(i), r = 0.2
                    if (Math.min(sx, moved ? q.x : sx) / u <= a[0] + r && Math.max(sx, moved ? q.x : sx) / u >= a[0] - r && Math.min(sy, moved ? q.y : sy) / u <= a[1] + r && Math.max(sy, moved ? q.y : sy) / u >= a[1] - r) ids = ids.concat([board.caseLights[i].id]) }
                b.chosen(ids, (e.modifiers & (Qt.ShiftModifier | Qt.ControlModifier)) !== 0) }
            onCanceled: b.box = null }
        MouseArea { id: ma; anchors.fill: parent; hoverEnabled: true; enabled: !b.multi; cursorShape: b.hot >= 0 || overScreen ? Qt.PointingHandCursor : Qt.ArrowCursor
            property bool overScreen: false
            function find(e) { var x = e.x / b.u, y = e.y / b.u
                overScreen = board.screenFitted && y >= 0 && y < 1 && x >= 15.25 && x < 17.25
                if (!b.pick) return -1
                if (board.knobFitted && y >= 0 && y < 1 && x >= 17.25) return board.knob[x < 17.53 ? 0 : x < 17.97 ? 1 : 2]
                return board.hit(x, y) }
            onPositionChanged: (e) => { b.hot = find(e) } onExited: { b.hot = -1; overScreen = false }
            onPressed: (e) => { b.byMouse = true; b.forceActiveFocus(); b.low = find(e); b.hot = b.low; if (overScreen) b.screenClicked(); else if (b.pick) b.picked(b.low) }
            onReleased: b.low = -1; onCanceled: b.low = -1 }
    }
    signal screenClicked()
    property var box: null
    function lampAt(i) { return i < 3 ? [17.4 + 0.35 * i, 3.63] : [0.45 + 0.42 * (i - 3), 6.5] }
    onShakesChanged: no.restart()
    Accessible.focusable: true
}
