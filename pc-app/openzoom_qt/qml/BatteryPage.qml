import QtQuick

Page {
    id: p
    objectName: "batteryPage"
    title: "Battery"
    lead: "How full, how long it lasts, and what saves it."
    property var b: services.battery
    property var s: b.summary()
    property int days: 7
    property var pts: b.points(days)
    property var st: kbd.toolState()
    Connections { target: p.b; function onChanged() { p.s = p.b.summary(); p.pts = p.b.points(p.days) } }
    Connections { target: kbd; function onToolChanged() { p.st = kbd.toolState() } }
    onDaysChanged: pts = b.points(days)
    Component.onCompleted: b.refresh()
    component Tile: Column { property string label; property string value; property string sub: ""; spacing: 1
        Say { text: label } Txt { text: value; font.pixelSize: Theme.fs(24); font.weight: Font.DemiBold } Say { text: sub } }

    Item { width: parent.width; height: visible ? nt.height + 14 : 0; visible: p.s.note !== ""; Bar { id: nt; width: parent.width; text: p.s.note } }
    Row { width: parent.width; spacing: 24; bottomPadding: 20
        Tile { width: (parent.width - 48) / 3; label: "Now"; value: p.s.percent < 0 ? "–" : p.s.percent + " %"; sub: p.s.charging ? "Charging" : p.s.cable ? "On the cable" : "On battery" }
        Tile { width: (parent.width - 48) / 3; label: "Time left, about"; value: p.s.left === "" ? "–" : p.s.left; sub: p.s.left === "" ? "Not enough data yet: it needs a few hours on battery" : "At your average use" }
        Tile { width: (parent.width - 48) / 3; label: "Average use per day"; value: p.s.rate === "" ? "–" : p.s.rate; sub: p.s.rate === "" ? "" : "On battery, last 14 days" } }
    Section { title: "History"; wide: true
        Segmented { model: ["7 days", "14 days", "30 days", "90 days"]; current: [7, 14, 30, 90].indexOf(p.days); onPicked: (i) => p.days = [7, 14, 30, 90][i] }
        Item { width: 1; height: 10 }
        Item { id: plot; width: parent.width; height: 240
            property real l: 44; property real r: width - 12; property real t: 10; property real bo: height - 28
            property int hover: -1
            property int every: ({7: 1, 14: 2, 30: 5, 90: 15})[p.days]
            function px(h) { return l + (r - l) * (1 + h / (p.days * 24)) }
            function py(v) { return bo - (bo - t) * v / 100 }
            Repeater { model: [0, 25, 50, 75, 100]
                Item { y: plot.py(modelData); width: plot.width
                    Rectangle { x: plot.l; width: plot.r - plot.l; height: 1; color: Theme.border }
                    Txt { width: plot.l - 8; horizontalAlignment: Text.AlignRight; anchors.verticalCenter: parent.top; text: modelData + " %"; color: Theme.dim; font.pixelSize: Theme.fs(12) } } }
            Repeater { model: p.pts.length ? p.days / plot.every + 1 : 0
                Txt { property int ago: p.days - index * plot.every
                    x: Math.max(plot.l, Math.min(plot.r - width, plot.px(-ago * 24) - width / 2)); y: plot.bo + 8
                    text: ago === 0 ? "last record" : ago === 1 ? "1 day" : ago + " days"; color: Theme.dim; font.pixelSize: Theme.fs(12) } }
            Canvas { anchors.fill: parent; antialiasing: true
                property var pts: p.pts; property color line: Theme.accent; property color band: Theme.soft
                onPtsChanged: requestPaint(); onLineChanged: requestPaint(); onBandChanged: requestPaint(); onWidthChanged: requestPaint()
                onPaint: { var c = getContext("2d"); c.reset(); var a = pts
                    c.fillStyle = band                                      // time on the cable
                    for (var i = 0; i + 1 < a.length; i++) if (a[i][2]) c.fillRect(plot.px(a[i][0]), plot.t, plot.px(a[i + 1][0]) - plot.px(a[i][0]) + 0.5, plot.bo - plot.t)
                    c.strokeStyle = line; c.lineWidth = 2; c.lineJoin = "round"; c.beginPath()
                    for (i = 0; i < a.length; i++) { var x = plot.px(a[i][0]), y = plot.py(a[i][1]); if (i) c.lineTo(x, y); else c.moveTo(x, y) }
                    c.stroke() } }
            Rectangle { visible: p.pts.length > 0; property var e: p.pts.length ? p.pts[p.pts.length - 1] : [0, 0]        // the newest value
                x: plot.px(e[0]) - 5; y: plot.py(e[1]) - 5; width: 10; height: 10; radius: 5; color: Theme.accent; border.width: 2; border.color: Theme.bg }
            Txt { visible: p.pts.length === 0; anchors.centerIn: parent; text: "No records yet"; color: Theme.dim }
            Item { visible: plot.hover >= 0 && plot.hover < p.pts.length; anchors.fill: parent
                property var e: visible ? p.pts[plot.hover] : [0, 0, false, ""]
                Rectangle { x: plot.px(parent.e[0]); y: plot.t; width: 1; height: plot.bo - plot.t; color: Theme.dim }
                Rectangle { x: plot.px(parent.e[0]) - 5; y: plot.py(parent.e[1]) - 5; width: 10; height: 10; radius: 5; color: Theme.accent; border.width: 2; border.color: Theme.bg }
                Rectangle { x: Math.min(plot.r - width, Math.max(plot.l, plot.px(parent.e[0]) + 10)); y: plot.t + 4; width: tip.implicitWidth + 20; height: tip.implicitHeight + 12; radius: Theme.r; color: Theme.panel; border.width: 1; border.color: Theme.dim
                    Txt { id: tip; anchors.centerIn: parent; text: parent.parent.e[1] + " %" + (parent.parent.e[2] ? ", on the cable" : "") + "\n" + parent.parent.e[3]; font.pixelSize: Theme.fs(13) } } }
            MouseArea { anchors.fill: parent; hoverEnabled: true; acceptedButtons: Qt.NoButton
                onPositionChanged: (m) => { var best = -1, d = 1e9; for (var i = 0; i < p.pts.length; i++) { var q = Math.abs(plot.px(p.pts[i][0]) - m.x); if (q < d) { d = q; best = i } } plot.hover = best }
                onExited: plot.hover = -1 } }
        Row { spacing: 8; Rectangle { width: 14; height: 14; radius: 3; color: Theme.soft; border.width: 1; border.color: Theme.border; anchors.verticalCenter: parent.verticalCenter } Say { width: implicitWidth; text: "On the cable" } } }
    Section { visible: p.s.runs.length > 0; title: "Last times on battery"; note: "Compare the use per day before and after a change."; wide: true
        Repeater { model: [["From", "To", "Link", "Key lights", "Time", "Used", "Per day", "Full charge lasts"]].concat(p.s.runs.map(function (r) { return [r.from, r.to, r.how, r.lights, r.time, r.used, r.day, r.full === "" ? "–" : "about " + r.full] }))
            Item { id: tr; width: parent.width; height: 34; property bool head: index === 0; property var cells: modelData
                Rectangle { visible: index > 0; width: parent.width; height: 1; color: Theme.border }
                Row { height: parent.height; Repeater { model: tr.cells
                    Txt { width: tr.width / 8; height: 34; verticalAlignment: Text.AlignVCenter; text: modelData; elide: Text.ElideRight; color: tr.head ? Theme.dim : Theme.fg; font.pixelSize: Theme.fs(13) } } } } } }
    Section { title: "Saving it"; note: "Times for the lights and the screen are on Brightness and sleep."
        SetRow { text: "Deep sleep after"; sub: "The first key then takes a moment longer"; enabled: !!p.st.ok && !!p.st.deepOk; SpinField { objectName: "deep"; from: 1; to: kbd.deepSleepMax; value: p.st.deep || 10; onEdited: (v) => kbd.toolEdit("deep", v) } Txt { width: 26; anchors.verticalCenter: parent.verticalCenter; text: "min"; color: Theme.dim } }
        SettingToggle { visible: !!p.st.chargeOk; objectName: "chargeWeak"; text: "Charge from weak USB ports"; checked: !!p.st.charge; onToggled: (v) => kbd.setChargeWeak(v)          // only the Hall Effect board has this setting
            sub: "On: on a weak port (500 mA, such as USB-A) the key lights go off until the battery is full, because the port cannot power both. Off: the lights stay on and the keyboard only charges from a strong USB-C port (1.5 A or more). Strong ports always do both." } }
}
