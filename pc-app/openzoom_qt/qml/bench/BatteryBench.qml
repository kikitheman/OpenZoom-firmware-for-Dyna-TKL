import QtQuick

// How full, how long it lasts, and what saves it.
Pad {
    id: p
    small: true
    property var b: services.battery
    property var s: b.summary()
    property int days: 7
    property var pts: b.points(days)
    property var st: kbd.toolState()
    readonly property var spans: [7, 14, 30, 90]
    Connections { target: p.b; function onChanged() { p.s = p.b.summary(); p.pts = p.b.points(p.days) } }
    Connections { target: kbd; function onToolChanged() { p.st = kbd.toolState() } }
    onDaysChanged: pts = b.points(days)
    Component.onCompleted: b.refresh()
    titled: s.percent < 0 ? "Battery" : s.percent + " %"
    lead: s.percent < 0 ? "Not read yet." : s.charging ? "Charging" : s.cable ? "On the cable" : "On battery"
    aside: Component { Column { width: parent ? parent.width : 300; spacing: 12
        component Fact: Item { property string name; property string value; property string sub; width: parent.width; height: Math.max(f1.height, f2.height)
            Column { id: f1; width: parent.width - f2.width - 12; Tx { text: name; color: Ui.dim } Note { visible: text !== ""; text: sub } }
            Tx { id: f2; anchors.right: parent.right; text: value; font.weight: Font.DemiBold } }
        Fact { name: "Time left, about"; value: p.s.left || "–"; sub: p.s.left === "" ? "Known after a few hours on battery" : "" }
        Fact { name: "Use per day"; value: p.s.rate || "–"; sub: "On battery, last 14 days" }
        Fact { name: "Level meter"; value: p.s.calibrated ? "Calibrated" : p.s.adjusting ? "Adjusting" : "Usual curve"; sub: p.s.calibrated ? "To your battery" : p.s.adjusting ? "Learning from your use; one full discharge is the most exact" : "It adjusts to your battery as you use it" } } }

    Notice { visible: p.s.note !== ""; text: p.s.note }
    Item { width: parent.width; height: 32
        Tx { text: "History"; font.weight: Font.DemiBold; Accessible.role: Accessible.Heading }
        Row { x: 90; spacing: 7; y: 2; Rectangle { width: 13; height: 13; radius: 3; color: plot.band; border.width: 1; border.color: Ui.groove; anchors.verticalCenter: parent.verticalCenter } Note { width: implicitWidth; text: "On the cable" } }
        Tabs { objectName: "span"; anchors.right: parent.right; label: "How far back"; model: ["7 days", "14 days", "30 days", "90 days"]; gap: 20; px: Ui.small; current: p.spans.indexOf(p.days); onPicked: (i) => p.days = p.spans[i] } }
    Item { id: plot; width: parent.width; height: 190
        readonly property color band: Ui.a(Ui.ink, Ui.light ? 0.07 : 0.09)
        property real l: 44; property real r: width - 8; property real t: 10; property real bo: height - 26
        property int hover: -1
        property int every: ({7: 1, 14: 2, 30: 5, 90: 15})[p.days]
        Accessible.role: Accessible.Graphic; Accessible.name: "Battery level over the last " + p.days + " days"
        function px(h) { return l + (r - l) * (1 + h / (p.days * 24)) }
        function py(v) { return bo - (bo - t) * v / 100 }
        Repeater { model: [0, 50, 100]
            Item { y: plot.py(modelData); width: plot.width
                Rectangle { x: plot.l; width: plot.r - plot.l; height: 1; color: Ui.hair }
                Tx { width: plot.l - 10; horizontalAlignment: Text.AlignRight; anchors.verticalCenter: parent.top; text: modelData + " %"; color: Ui.dim; font.pixelSize: Ui.tiny } } }
        Repeater { model: p.pts.length ? p.days / plot.every + 1 : 0
            Tx { property int ago: p.days - index * plot.every
                x: Math.max(plot.l, Math.min(plot.r - width, plot.px(-ago * 24) - width / 2)); y: plot.bo + 7
                text: ago === 0 ? "last record" : ago === 1 ? "1 day" : ago + " days"; color: Ui.dim; font.pixelSize: Ui.tiny } }
        Canvas { anchors.fill: parent; antialiasing: true
            property var pts: p.pts; property color line: Ui.accentText; property color band: plot.band
            onPtsChanged: requestPaint(); onLineChanged: requestPaint(); onBandChanged: requestPaint(); onWidthChanged: requestPaint()
            onPaint: { var c = getContext("2d"); c.reset(); var a = pts
                c.fillStyle = band
                for (var i = 0, from = -1; i < a.length; i++) { if (a[i][2] && from < 0) from = i; if (from >= 0 && (!a[i][2] || i === a.length - 1)) { c.fillRect(plot.px(a[from][0]), plot.t, plot.px(a[i][0]) - plot.px(a[from][0]), plot.bo - plot.t); from = -1 } }
                c.strokeStyle = line; c.lineWidth = 2; c.lineJoin = "round"; c.beginPath()
                for (i = 0; i < a.length; i++) { var x = plot.px(a[i][0]), y = plot.py(a[i][1]); if (i) c.lineTo(x, y); else c.moveTo(x, y) }
                c.stroke() } }
        component Dot: Rectangle { property var e: [0, 0]; x: plot.px(e[0]) - 5; y: plot.py(e[1]) - 5; width: 10; height: 10; radius: 5; color: Ui.accentText; border.width: 2; border.color: Ui.bench1 }
        Dot { visible: p.pts.length > 0; e: p.pts.length ? p.pts[p.pts.length - 1] : [0, 0] }
        Tx { visible: p.pts.length === 0; x: plot.l; width: plot.r - plot.l; horizontalAlignment: Text.AlignHCenter; y: 66; text: "Nothing recorded yet. The app writes the level down while it runs."; color: Ui.dim }
        Item { id: hov; visible: plot.hover >= 0 && plot.hover < p.pts.length; anchors.fill: parent
            property var e: visible ? p.pts[plot.hover] : [0, 0, false, ""]
            Rectangle { x: plot.px(hov.e[0]); y: plot.t; width: 1; height: plot.bo - plot.t; color: Ui.dim }
            Dot { e: hov.e }
            Rectangle { x: plot.px(hov.e[0]) + 12 + width > plot.r ? plot.px(hov.e[0]) - width - 12 : plot.px(hov.e[0]) + 12; y: plot.t + 4; width: tip.implicitWidth + 20; height: tip.implicitHeight + 12; radius: Ui.r; color: Ui.slab; border.width: 1; border.color: Ui.groove
                Tx { id: tip; anchors.centerIn: parent; text: hov.e[1] + " %" + (hov.e[2] ? ", on the cable" : "") + "\n" + hov.e[3]; font.pixelSize: Ui.small } } }
        MouseArea { anchors.fill: parent; hoverEnabled: true; acceptedButtons: Qt.NoButton
            onPositionChanged: (m) => { var best = -1, d = 1e9; for (var i = 0; i < p.pts.length; i++) { var q = Math.abs(plot.px(p.pts[i][0]) - m.x); if (q < d) { d = q; best = i } } plot.hover = best }
            onExited: plot.hover = -1 } }
    Item { width: 1; height: 18 }
    Group { visible: p.s.runs.length > 0; title: "Last times on battery"; note: "Compare the use per day before and after a change."
        Repeater { model: [["From", "To", "Link", "Key lights", "Time", "Used", "Per day", "Full charge lasts"]].concat(p.s.runs.map(function (r) { return [r.from, r.to, r.how, r.lights, r.time, r.used, r.day, r.full === "" ? "–" : "about " + r.full] }))
            Item { id: tr; width: parent.width; height: head ? 26 : 34; property bool head: index === 0; property var cells: modelData
                Rectangle { visible: index > 0; width: parent.width; height: 1; color: Ui.hair }
                Row { height: parent.height; Repeater { model: tr.cells
                    Tx { width: tr.width / 8; height: tr.height; rightPadding: 8; verticalAlignment: Text.AlignVCenter; text: modelData; elide: Text.ElideRight; color: tr.head ? Ui.dim : Ui.ink; font.pixelSize: Ui.small } } } } } }
    Two {
        a: Group { title: "Saving it"
            Line { text: "Deep sleep after"; sub: "The first key then takes a moment longer"; enabled: !!p.st.ok && !!p.st.deepOk; Num { objectName: "deep"; label: "Deep sleep after"; from: 1; to: kbd.deepSleepMax; value: p.st.deep || 10; unit: "min"; onEdited: (v) => kbd.toolEdit("deep", v) } }
            Line { text: "Lights and screen off sooner"; Btn { kind: "text"; text: "Brightness and sleep"; icon2: "right"; onClicked: nav.go("sleep") } } }
        b: Group { visible: !!p.st.chargeOk; title: "Charging"                   // only the Hall Effect board has this setting
            LineFlip { objectName: "chargeWeak"; text: "Charge from weak USB ports"; on: !!p.st.charge; onToggled: (v) => kbd.setChargeWeak(v)
                sub: "On: on a weak port (500 mA, such as USB-A) the key lights go off until the battery is full. Off: the lights stay on and it only charges from a strong USB-C port (1.5 A or more). Strong ports always do both." } } }
}
