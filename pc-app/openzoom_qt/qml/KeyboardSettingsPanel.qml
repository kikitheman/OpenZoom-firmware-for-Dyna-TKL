import QtQuick
import QtQuick.Dialogs

Column { id: p
    spacing: 14
    property var st: kbd.toolState()
    property string rate: st.rate || ""
    property string dmode: st.mode || ""
    property int ms: st.ms || 0
    property int deep: st.deep || 10
    property int lights: st.lights || 60
    property int screen: st.screen || 0
    property int dim: st.dim || 20
    Connections { target: kbd; function onToolChanged() { p.st = kbd.toolState(); p.rate = p.st.rate || ""; p.dmode = p.st.mode || ""; p.ms = p.st.ms || 0
        p.deep = p.st.deep || 10; p.lights = p.st.lights || 60; p.screen = p.st.screen || 0; p.dim = p.st.dim || 20 } }
    FileDialog { id: saveDlg; fileMode: FileDialog.SaveFile; defaultSuffix: "json"; nameFilters: ["OpenZoomTKL Toolbox settings (*.json)"]; onAccepted: kbd.backupExport(selectedFile.toString()) }
    FileDialog { id: openDlg; nameFilters: ["OpenZoomTKL Toolbox settings (*.json)"]; onAccepted: restore.path = selectedFile.toString() }
    Card { width: parent.width
        Column { spacing: 8; width: parent.width
            Text { text: "Keyboard"; color: Theme.fg; font.pixelSize: Theme.fs(17); font.bold: true }
            Text { width: parent.width; wrapMode: Text.WordWrap; color: Theme.dim; font.pixelSize: Theme.fs(12)
                text: "Needs the USB cable and a connected keyboard. Debounce applies at once. A new USB rate applies after re-plugging the cable." }
            Text { visible: !p.st.ok; color: Theme.bad; font.pixelSize: Theme.fs(13); text: "Connect the keyboard first (Keyboard page)." }
            Row { spacing: 12; height: 38
                Text { anchors.verticalCenter: parent.verticalCenter; width: 170; text: "USB polling rate"; color: Theme.fg; font.pixelSize: Theme.fs(14) }
                Dropdown { anchors.verticalCenter: parent.verticalCenter; width: 180; model: kbd.usbRates; current: p.rate; onPicked: (v) => p.rate = v } }
            Row { spacing: 12; height: 38
                Text { anchors.verticalCenter: parent.verticalCenter; width: 170; text: "Debounce mode"; color: Theme.fg; font.pixelSize: Theme.fs(14) }
                Dropdown { anchors.verticalCenter: parent.verticalCenter; width: 180; model: kbd.debounceModes; current: p.dmode; onPicked: (v) => p.dmode = v } }
            Row { spacing: 12; height: 38
                Text { anchors.verticalCenter: parent.verticalCenter; width: 170; text: "Debounce (ms)"; color: Theme.fg; font.pixelSize: Theme.fs(14) }
                SpinField { anchors.verticalCenter: parent.verticalCenter; from: 0; to: 255; value: p.ms; onEdited: (v) => p.ms = v } }
            Row { spacing: 12; height: 38; opacity: p.st.deepOk ? 1 : 0.4
                Text { anchors.verticalCenter: parent.verticalCenter; width: 170; text: "Deep sleep after (min)"; color: Theme.fg; font.pixelSize: Theme.fs(14) }
                SpinField { anchors.verticalCenter: parent.verticalCenter; from: 1; to: kbd.deepSleepMax; value: p.deep; onEdited: (v) => p.deep = v } }
            Row { spacing: 12; height: 38; opacity: p.st.timersOk ? 1 : 0.4
                Text { anchors.verticalCenter: parent.verticalCenter; width: 170; text: "Lights off after (s)"; color: Theme.fg; font.pixelSize: Theme.fs(14) }
                SpinField { anchors.verticalCenter: parent.verticalCenter; from: 5; to: 1275; step: 5; value: p.lights; onEdited: (v) => p.lights = v } }
            Row { spacing: 12; height: 38; opacity: p.st.timersOk ? 1 : 0.4
                Text { anchors.verticalCenter: parent.verticalCenter; width: 170; text: "Screen off after (min, 0 = default)"; color: Theme.fg; font.pixelSize: Theme.fs(13); wrapMode: Text.WordWrap }
                SpinField { anchors.verticalCenter: parent.verticalCenter; from: 0; to: 255; value: p.screen; onEdited: (v) => p.screen = v } }
            Row { spacing: 12; height: 38; opacity: p.st.timersOk ? 1 : 0.4
                Text { anchors.verticalCenter: parent.verticalCenter; width: 170; text: "Bluetooth dim after (s)"; color: Theme.fg; font.pixelSize: Theme.fs(14) }
                SpinField { anchors.verticalCenter: parent.verticalCenter; from: 1; to: 255; value: p.dim; onEdited: (v) => p.dim = v } }
            MorphButton { text: "Apply and save"; width: 220; enabled: kbd.connected && p.st.ok
                onClicked: kbd.toolApply({rate: p.rate, mode: p.dmode, ms: p.ms, deep: p.deep, lights: p.lights, screen: p.screen, dim: p.dim}) }
        } }
    Card { width: parent.width
        Column { spacing: 10; width: parent.width
            Text { text: "Backup and flash mode"; color: Theme.fg; font.pixelSize: Theme.fs(17); font.bold: true }
            Text { width: parent.width; wrapMode: Text.WordWrap; color: Theme.dim; font.pixelSize: Theme.fs(12)
                text: "A backup holds the keymap, knob, layout options, lighting and the settings above (not per-key colours or the screen). Restoring writes them to the keyboard." }
            Flow { width: parent.width; spacing: 10
                MorphButton { text: "Save settings to file..."; width: 230; enabled: kbd.connected; onClicked: saveDlg.open() }
                MorphButton { text: "Restore settings from file..."; width: 260; enabled: kbd.connected; onClicked: openDlg.open() }
                MorphButton { text: "Update firmware..."; width: 230; enabled: updater.windows && !updater.busy && updater.kbStage !== "flashing"
                    onClicked: { updater.kbCheck(); kbd.wantTab = "Firmware update" } }          // looks for the newest release, then asks before flashing
                MorphButton { text: "How to flash..."; width: 200; onClicked: Qt.openUrlExternally("https://github.com/kikitheman/OpenZoom-firmware-for-Dyna-TKL/blob/main/docs/flashing.md") } }
            Row { id: restore; property string path: ""; visible: path !== ""; spacing: 12
                Text { anchors.verticalCenter: parent.verticalCenter; color: Theme.fg; font.pixelSize: Theme.fs(13); text: "Replace the keymap, lighting and settings on the keyboard with this file?" }
                HoldButton { text: "Restore"; onConfirmed: { kbd.backupRestore(restore.path); restore.path = "" } } }
            Row { spacing: 12
                HoldButton { text: "Enter flash mode (DFU)"; enabled: kbd.connected; onConfirmed: kbd.enterDfu() }
                Text { anchors.verticalCenter: parent.verticalCenter; width: 420; wrapMode: Text.WordWrap; color: Theme.dim; font.pixelSize: Theme.fs(12)
                    text: "The keyboard stops working as a keyboard and shows up as a flash device (2E3C:DF11) until you flash it or re-plug the cable." } }
            Notice { id: note; width: parent.width }
            Connections { target: kbd; function onMessage(t, ok) { note.show(t, ok) } }
        } }
}
