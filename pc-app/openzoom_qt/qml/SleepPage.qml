import QtQuick

Page {
    id: p
    objectName: "sleepPage"
    title: "Brightness and sleep"
    lead: "How bright, and when it goes dark."
    need: "settings"
    property var st: kbd.toolState()
    property int rev: 0
    property int level: themeModel.brightness
    Connections { target: kbd; function onToolChanged() { p.st = kbd.toolState() } function onDataChanged() { p.rev++ } }
    Connections { target: themeModel; function onExtrasChanged() { p.level = themeModel.brightness } }
    Timer { id: later; interval: 250; onTriggered: themeModel.setBrightness(p.level) }
    Section { title: "Brightness"; line: false
        LabeledSlider { label: "Screen"; objectName: "screenLevel"; sub: themeModel.extrasMessage; from: themeModel.brightnessMin; to: 100; unit: " %"; value: p.level; onMoved: (v) => { p.level = v; later.restart() } }
        SetRow { text: "Screen, quick choice"
            Repeater { model: [25, 50, 75, 100]; Chip { height: 34; text: modelData + " %"; on: p.level === modelData; onClicked: { p.level = modelData; themeModel.setBrightness(modelData) } } }
            MorphButton { text: "Read"; onClicked: themeModel.readBrightness() } }
        LabeledSlider { label: "Key lights"; percent: true; enabled: kbd.connected; value: { p.rev; return kbd.rgbValue("brightness") } onMoved: (v) => kbd.setRgb("brightness", v) } }
    Section { title: "When you stop typing"; note: "Any key wakes everything. Deep sleep is on the Battery page."; enabled: !!p.st.ok && !!p.st.timersOk
        SetRow { text: "Key lights off after"; SpinField { from: 5; to: 1275; step: 5; value: p.st.lights || 60; onEdited: (v) => kbd.toolEdit("lights", v) } Txt { width: 26; anchors.verticalCenter: parent.verticalCenter; text: "s"; color: Theme.dim } }
        SetRow { text: "Screen off after"; sub: "0: the keyboard's own time"; SpinField { from: 0; to: 255; value: p.st.screen || 0; onEdited: (v) => kbd.toolEdit("screen", v) } Txt { width: 26; anchors.verticalCenter: parent.verticalCenter; text: "min"; color: Theme.dim } }
        SetRow { text: "Dim after, on Bluetooth"; SpinField { from: 1; to: 255; value: p.st.dim || 20; onEdited: (v) => kbd.toolEdit("dim", v) } Txt { width: 26; anchors.verticalCenter: parent.verticalCenter; text: "s"; color: Theme.dim } }
        Say { visible: !!p.st.ok && !p.st.timersOk; topPadding: 6; text: "This keyboard firmware has fixed times. Update it on the Updates page." } }
}
