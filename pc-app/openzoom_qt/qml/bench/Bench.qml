import QtQuick
import QtQuick.Controls.Basic as C
import ".." as Now

// The new window (docs/ux-keyboard-first.md): the keyboard in the middle, the bench below it changes with the page.
C.ApplicationWindow {
    id: win
    width: 1280; height: 840; minimumWidth: 1000; minimumHeight: 660
    visible: true
    title: "OpenZoomTKL Toolbox"
    color: Ui.bench0
    font.family: Ui.family; font.pixelSize: Ui.body
    onAfterAnimating: if (Ui.glass) Now.Theme.frame()

    onClosing: (close) => { if (shell.quitting) return; if (updater.writing) { close.accepted = false; win.askQuit(); return } if (shell.closeToTray()) { close.accepted = false; shell.hideToTray() } else shell.quit_app() }
    function askQuit() { if (!win.visible) shell.show_window(); quitAsk.open() }
    Connections { target: shell; function onQuitConfirmRequested() { win.askQuit() } }
    readonly property bool seen: visibility !== Window.Hidden && visibility !== Window.Minimized
    onSeenChanged: themeModel.setPreviewShown(seen)         // the small screen moves on every page, and stands still while the window is minimised or in the tray
    Component.onCompleted: { win.dress(); kb.byMouse = true; kb.forceActiveFocus(); Now.Theme.scene = scene; themeModel.setPreviewShown(seen); themeModel.playFromStart() }

    // the title bar above the window has the colour the window begins with, so the two are one surface
    function dress() { titlebar.dress(win, Ui.veiled ? Qt.tint(Ui.bench0, Ui.veil) : Ui.bench0, Ui.hair, Ui.light) }
    Connections { target: Ui; function onBench0Changed() { win.dress() } function onLightChanged() { win.dress() } function onVeiledChanged() { win.dress() } }

    readonly property bool keymap: nav.page === "keymap"
    readonly property Item now: { var i = win.pages.indexOf(nav.page); var q = i >= 0 && places.count > i ? places.itemAt(i) : null; return q ? q.item : null }      // the page on the bench; null: it is the keymap
    readonly property bool small: !keymap && (now ? now.small : smallWas)
    property bool smallWas: false
    onNowChanged: if (now) smallWas = now.small; else if (keymap) smallWas = false
    property int keySel: -1
    property bool ready: false                  // the first picture is there: from now on things move
    Timer { interval: 400; running: true; onTriggered: win.ready = true }
    property var last: ({})                     // the page each section was left on
    readonly property var tabs: win.areas[nav.section].tabs
    readonly property int tab: tabs.findIndex(function (x) { return x.key === nav.page + (nav.part ? ":" + nav.part : "") || (x.key === nav.page && !tabs.some(function (y) { return y.key === nav.page + ":" + nav.part })) })
    property int lastAt: 0                      // where the page lies that was shown before
    property int nowAt: 0
    // read once: asking Python for these lists at every change of page cost 40 ms
    readonly property var areas: nav.sections
    readonly property var pages: nav.pages
    readonly property var orders: { var t = {}, ps = pages; win.areas.forEach(function (q, i) { q.pages.forEach(function (x) { t[x.key] = i * 10 + ps.indexOf(x.key) / 100 }) }); return t }
    function order(page) { return orders ? orders[page] || 0 : 0 }
    function section(i) { nav.go(last[i] || win.areas[i].tabs[0].key) }
    Connections { target: nav; function onChanged() { win.last[nav.section] = nav.page + (nav.part ? ":" + nav.part : ""); var o = win.order(nav.page); if (o !== win.nowAt) { win.lastAt = win.nowAt; win.nowAt = o } } }

    // a key is a whole number of screen pixels in every quarter, so all edges are sharp at every scaling
    readonly property real dpr: Screen.devicePixelRatio
    readonly property real u: Math.max(40, Math.min(84, Math.floor(Math.min((width - 64) / 18.71, (height - 70) * 0.505 / 7.3) * dpr / 4) * 4 / dpr))
    readonly property real uSmall: Math.max(22, Math.floor(u * 0.62 * dpr / 4) * 4 / dpr)
    Binding { target: Ui; property: "besideX"; value: Math.round(win.uSmall * 18.71 + 26) }
    Binding { target: Ui; property: "besideH"; value: Math.round(win.uSmall * 7.3) }

    Trio { id: three; objectName: "trio"; connecting: board.link === "busy"; saving: kbd.saving; on: board.link === "on"; seen: win.seen }

    Item { id: scene; anchors.fill: parent
        Rectangle { anchors.fill: parent; gradient: Gradient { GradientStop { position: 0; color: Ui.bench0 } GradientStop { position: 1; color: Ui.bench1 } } }
        Image { visible: Ui.glass; anchors.fill: parent; fillMode: Image.PreserveAspectCrop; source: Ui.glass ? "image://backdrop/" + (Ui.light ? "light/" : "dark/") + String(Ui.accent).slice(-6) : "" }
        Rectangle { visible: Ui.glass; width: parent.width; height: 90; gradient: Gradient { GradientStop { position: 0; color: Ui.bench0 } GradientStop { position: 1; color: Qt.alpha(Ui.bench0, 0) } } }      // into the colour of the title bar

        // ---- the top line
        Item { id: head; x: 32; width: parent.width - 64; height: 54
            Column { anchors.verticalCenter: parent.verticalCenter
                Tx { text: "OpenZoom"; font.pixelSize: Ui.head; font.weight: Font.DemiBold }
                Tx { objectName: "credit"; text: "By Athomix"; font.pixelSize: Ui.tiny; color: Ui.dim } }
            Tabs { id: sections; objectName: "sections"; label: "Sections"; anchors.horizontalCenter: parent.horizontalCenter; y: 14; px: Ui.head; gap: win.width < 1160 ? 26 : 40
                model: win.areas.slice(0, 4).map(function (s) { return s.name }); current: nav.section < 4 ? nav.section : -1; onPicked: (i) => win.section(i) }
            Row { anchors.right: parent.right; anchors.verticalCenter: parent.verticalCenter; spacing: 6
                component Word: C.AbstractButton { id: wd; property string page: ""; default property alias parts: r.data
                    height: 36; width: r.width + 20; hoverEnabled: true; focusPolicy: Qt.StrongFocus; HoverHandler { cursorShape: Qt.PointingHandCursor }
                    background: Rectangle { radius: Ui.r; color: wd.hovered || (menu.item && menu.item.visible) ? Ui.hover : "transparent"; Behavior on color { ColorAnimation { duration: Ui.press } } }
                    Row { id: r; x: 10; anchors.verticalCenter: parent.verticalCenter; spacing: 9 }
                    onClicked: page !== "" ? nav.go(page) : menu.item.visible ? menu.item.close() : menu.item.open()
                    Loader { id: menu; active: wd.page === ""; sourceComponent: Component { Rare { parent: wd; y: wd.height + 6; x: wd.width - width } } }
                    Ring { on: wd.visualFocus } }
                Word { objectName: "keyboardWord"; page: "connection"; Accessible.name: "Keyboard: " + board.linkSays.short
                    property var bat: services.battery.summary()
                    id: kw
                    Connections { target: services.battery; function onChanged() { kw.bat = services.battery.summary() } }
                    Row { id: lamps; anchors.verticalCenter: parent.verticalCenter; spacing: 1
                        Repeater { model: 3; Lamp { s: 6.5; soft: false; fill: [three.a, three.b, three.c][index] } } }
                    Tx { objectName: "linkWord"; anchors.verticalCenter: parent.verticalCenter; text: updater.writing ? "Updating" : board.linkSays.short; Accessible.ignored: true }
                    Tx { visible: board.link === "on" && kw.bat.percent >= 0; anchors.verticalCenter: parent.verticalCenter; text: kw.bat.percent + " %" + (kw.bat.charging && win.width >= 1160 ? ", charging" : ""); color: Ui.dim; Accessible.ignored: true } }
                Word { objectName: "prefMenu"; Accessible.name: "Preferences"
                    Tx { text: "Preferences"; color: nav.section >= 4 ? Ui.ink : Ui.dim; font.weight: nav.section >= 4 ? Font.DemiBold : Font.Normal; Accessible.ignored: true } Ic { name: "fold"; s: 13; c: Ui.dim; anchors.verticalCenter: parent.verticalCenter } } } }

        // ---- the keyboard: it never leaves; for long pages it goes to the left and makes room
        Board { id: kb; objectName: "board"; u: win.u; transformOrigin: Item.TopLeft; y: 62
            x: win.small ? Math.round(benchBox.x - win.uSmall * 0.23) : Math.round((parent.width - width) / 2); scale: win.small ? win.uSmall / win.u : 1
            Behavior on x { enabled: Ui.moves && win.ready; NumberAnimation { duration: Ui.turn; easing.type: Easing.OutCubic } }
            Behavior on scale { enabled: Ui.moves && win.ready; NumberAnimation { duration: Ui.turn; easing.type: Easing.OutCubic } }
            awake: board.link === "on"; trio: three; lively: win.seen && (nav.section === 1 || (win.active && !(backend.animations, board.still)))
            glow: nav.section === 1 || over !== null ? 0.72 : 0.34; Behavior on glow { NumberAnimation { duration: Ui.turn } }
            pick: win.keymap || (win.now !== null && win.now.pick); multi: !win.keymap && win.now !== null && win.now.multi; many: multi ? win.now.many : ({})
            over: !win.keymap && win.now !== null ? win.now.over : null; tint: !win.keymap && win.now !== null ? win.now.tint : ({})
            note: win.keymap ? keys.note : ""
            onPicked: (i) => { if (win.keymap) sel = i; else if (win.now) win.now.picked(i) }
            onChosen: (ids, add) => { if (win.now) win.now.chosen(ids, add) }
            onEntered: if (win.keymap) keys.focusJobs()
            onScreenClicked: nav.go("pages") }
        Binding { target: kb; property: "sel"; value: win.now && (win.now.pick || win.now.multi) ? win.now.sel : -1; when: !win.keymap }
        Binding { target: board; property: "layer"; value: win.now ? win.now.lay : 0; when: !win.keymap }

        // ---- the bench
        Rectangle { visible: Ui.glass; anchors.fill: benchBox; anchors.margins: -18; anchors.bottomMargin: -14; radius: 18; color: Ui.pane; border.width: 1; border.color: Ui.paneEdge }
        Item { id: benchBox; objectName: "benchBox"; x: Math.round((parent.width - kb.width) / 2) + Math.round(win.u * 0.23); width: kb.width - Math.round(win.u * 0.46); height: parent.height - top0 - (Ui.glass ? 34 : 0)
            readonly property real top0: 62 + Math.round(win.small ? win.uSmall * 7.3 + 30 : kb.height + 34); y: top0
            Behavior on y { enabled: Ui.moves && win.ready; NumberAnimation { duration: Ui.turn; easing.type: Easing.OutCubic } }
            Tabs { objectName: "pageTabs"; label: win.areas[nav.section].name; model: win.tabs.map(function (x) { return x.name }); current: win.tab; gap: win.width < 1160 ? 22 : 28; onPicked: (i) => nav.go(win.tabs[i].key) }
            Tabs { objectName: "layers"; visible: win.keymap; label: "Layers"; anchors.right: parent.right; model: board.layerNames; current: board.layer; gap: win.width < 1160 ? 18 : 24; onPicked: (i) => board.layer = i
                marks: board.layerNames.map(function (n, i) { return keys.changed.some(function (c) { return c.layer === i }) }) }
            Loader { anchors.right: parent.right; height: 34; sourceComponent: !win.keymap && win.now ? win.now.corner : null }
            Rectangle { y: 37; width: parent.width; height: 1; color: Ui.hair }

            // a page comes from the side it lies on; what is on its way can be turned round at any moment
            component Place: Item { id: pl; property bool here: false; property int side: 1
                y: 54; width: parent.width; height: parent.height - y; visible: opacity > 0; enabled: here; opacity: here ? 1 : 0; x: here ? 0 : 30 * side
                Behavior on opacity { NumberAnimation { duration: pl.here ? Ui.turn : Ui.d(90) } }
                Behavior on x { NumberAnimation { duration: pl.here ? Ui.turn : Ui.d(90); easing.type: Easing.OutCubic } } }
            Place { here: win.keymap; side: -1
                KeysBench { id: keys; objectName: "keysBench"; anchors.fill: parent; under: footBar.open ? 64 : 0; sel: win.keymap ? kb.sel : win.keySel
                    onWantKey: (i) => kb.sel = i
                    onWantBoard: { kb.byMouse = false; kb.forceActiveFocus() }
                    onProblemChanged: if (problem !== "") kb.shakes++ } }
            Repeater { id: places; model: win.pages
                Place { here: nav.page === modelData && modelData !== "keymap" && ld.status === Loader.Ready; side: win.order(modelData) < win.lastAt ? -1 : 1
                    readonly property bool wanted: nav.page === modelData && modelData !== "keymap"
                    property alias item: ld.item
                    readonly property bool making: ld.status === Loader.Loading
                    onWantedChanged: if (wanted) ld.active = true
                    function make() { if (modelData !== "keymap") ld.active = true }
                    Component.onCompleted: if (wanted) ld.active = true
                    Loader { id: ld; objectName: "page_" + modelData; anchors.fill: parent; active: false; asynchronous: true; source: modelData.charAt(0).toUpperCase() + modelData.slice(1) + "Bench.qml"
                        onLoaded: item.under = Qt.binding(function () { return footBar.open ? 64 : 0 }) } } } }
        // the other pages are made one after the other while nothing else happens, so that the first look at them is as quick as the second
        Timer { property int n: 0; interval: 260; repeat: true; running: win.ready && n < places.count; onTriggered: if (win.seen && !busy()) places.itemAt(n++).make()
            function busy() { for (var i = 0; i < places.count; i++) if (places.itemAt(i).making) return true; return false } }     // on a slow PC they piled up, and the page you chose waited behind them
    }
    // a worn switch, told once
    Slab { visible: services.smart.warning !== ""; width: Math.min(620, parent.width - 48); height: 50; anchors.horizontalCenter: parent.horizontalCenter; y: 56
        Ic { x: 18; name: "warn"; c: Ui.warn; anchors.verticalCenter: parent.verticalCenter }
        Tx { x: 44; width: parent.width - 220; elide: Text.ElideRight; text: services.smart.warning; anchors.verticalCenter: parent.verticalCenter }
        Row { anchors.right: parent.right; anchors.rightMargin: 10; anchors.verticalCenter: parent.verticalCenter; spacing: 8; Btn { text: "Show"; onClicked: nav.go("health") } Btn { text: "OK"; onClicked: services.smart.warningSeen() } } }
    Foot { id: footBar }

    Ask { id: quitAsk; title: "Quit while writing?"; text: updater.closeWarning; yes: "Stop and quit"; no: "Keep writing"; bad: true; onAccepted: shell.stopWritingAndQuit() }
}
