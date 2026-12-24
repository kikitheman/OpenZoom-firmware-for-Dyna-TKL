import QtQuick

// How bright, and when it goes dark.
Pad {
    id: p
    need: "settings"
    property var st: kbd.toolState()
    property int level: themeModel.brightness
    Connections { target: kbd; function onToolChanged() { p.st = kbd.toolState() } }
    Connections { target: themeModel; function onExtrasChanged() { p.level = themeModel.brightness } }
    Timer { id: later; interval: 120; onTriggered: themeModel.setBrightness(p.level) }
    Two { a: Group { title: "Brightness"
            LineSlide { objectName: "screenLevel"; text: "Screen"; from: themeModel.brightnessMin; to: 100; unit: " %"; value: p.level; onMoved: (v) => { p.level = v; if (!later.running) later.start() } onFinished: (v) => { if (v !== p.level) p.level = v; later.restart() } }
            Item { width: parent.width; height: 46
                Row { anchors.right: parent.right; y: 2; spacing: 6
                    Repeater { model: [25, 50, 75, 100]; Chip { text: modelData + " %"; on: p.level === modelData; onClicked: { p.level = modelData; themeModel.setBrightness(modelData) } } }
                    Item { width: 8; height: 1 }
                    Btn { kind: "text"; text: "Read"; onClicked: themeModel.readBrightness() } } }
            LineSlide { text: "Key lights"; percent: true; enabled: board.link === "on"; value: board.light.val || 0; onMoved: (v) => kbd.setRgb("brightness", v) }
            Note { visible: text !== ""; topPadding: 6; text: themeModel.extrasMessage } }
        b: Group { title: "When you stop typing"; enabled: !!p.st.ok && !!p.st.timersOk
            Line { text: "Key lights off after"; Num { label: parent.parent.text; from: 5; to: 1275; step: 5; unit: "s"; value: p.st.lights || 60; onEdited: (v) => kbd.toolEdit("lights", v) } }
            Line { text: "Screen off after"; sub: "0: the keyboard's own time"; Num { label: "Screen off after"; from: 0; to: 255; unit: "min"; value: p.st.screen || 0; onEdited: (v) => kbd.toolEdit("screen", v) } }
            Line { text: "Dim after, on Bluetooth"; Num { label: "Dim after, on Bluetooth"; from: 1; to: 255; unit: "s"; value: p.st.dim || 20; onEdited: (v) => kbd.toolEdit("dim", v) } }
            Note { visible: !!p.st.ok && !p.st.timersOk; topPadding: 6; text: "This keyboard firmware has fixed times. Update it to change them." }
            Item { width: 1; height: 8 }
            Btn { kind: "text"; text: parent.width > 380 ? "Any key wakes everything. Deep sleep is under Battery" : "Deep sleep is under Battery"; icon2: "right"; onClicked: nav.go("battery") } } }
}
