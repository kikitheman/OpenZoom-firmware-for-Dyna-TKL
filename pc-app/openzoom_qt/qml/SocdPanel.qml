import QtQuick

Card { id: p
    property var st: kbd.socdState()
    property var pairs: st.pairs
    property bool en: st.enabled
    property string mode: st.mode
    Connections { target: kbd; function onSocdChanged() { p.st = kbd.socdState(); p.pairs = p.st.pairs; p.en = p.st.enabled; p.mode = p.st.mode } }
    function auto() { if (kbd.connected && kbd.socdAvailable) kbd.socdAuto(p.en, p.mode, p.pairs) }
    function setPair(i, side, v) { var a = JSON.parse(JSON.stringify(pairs)); a[i][side] = v; pairs = a; auto() }
    Column { spacing: 10; width: parent.width
        Text { text: "SOCD cleaning"; color: Theme.fg; font.pixelSize: Theme.fs(17); font.bold: true }
        Text { width: parent.width; wrapMode: Text.WordWrap; color: Theme.dim; font.pixelSize: Theme.fs(13)
            text: "For games: when both keys of a pair are held (left and right, up and down), the keyboard decides what the PC sees, so the game never gets both. Needs the USB cable. A key for switching it on and off is in the Keymap list under OpenZoom (SOCD on/off). Built, not yet tested on hardware." }
        Text { visible: !kbd.socdAvailable; color: Theme.bad; font.pixelSize: Theme.fs(13); text: kbd.connected ? "This firmware has no SOCD setting." : "Connect the keyboard first." }
        SettingToggle { text: "SOCD cleaning on"; checked: p.en; onToggled: (v) => { p.en = v; p.auto() } }
        Row { spacing: 12; height: 38
            Text { anchors.verticalCenter: parent.verticalCenter; width: 120; text: "When both are held"; color: Theme.fg; font.pixelSize: Theme.fs(14); wrapMode: Text.WordWrap }
            Dropdown { anchors.verticalCenter: parent.verticalCenter; width: 280; model: kbd.socdModes; current: p.mode; onPicked: (v) => { p.mode = v; p.auto() } } }
        Repeater { model: kbd.socdPairCount
            Row { spacing: 12; height: 38; property int pi: index
                Text { anchors.verticalCenter: parent.verticalCenter; width: 60; text: "Pair " + (index + 1); color: Theme.fg; font.pixelSize: Theme.fs(14) }
                Dropdown { anchors.verticalCenter: parent.verticalCenter; width: 130; model: kbd.socdKeys; popupHeight: 300; current: p.pairs[index] ? p.pairs[index][0] : "(none)"; onPicked: (v) => p.setPair(parent.pi, 0, v) }
                Text { anchors.verticalCenter: parent.verticalCenter; text: "and"; color: Theme.dim; font.pixelSize: Theme.fs(13) }
                Dropdown { anchors.verticalCenter: parent.verticalCenter; width: 130; model: kbd.socdKeys; popupHeight: 300; current: p.pairs[index] ? p.pairs[index][1] : "(none)"; onPicked: (v) => p.setPair(parent.pi, 1, v) } } }
        Row { spacing: 12
            MorphButton { text: "Use A/D and W/S"; width: 200; enabled: kbd.connected && kbd.socdAvailable
                onClicked: { p.pairs = [["A", "D"], ["W", "S"], ["(none)", "(none)"], ["(none)", "(none)"]]; p.en = true } }
            MorphButton { text: "Apply and save"; width: 220; enabled: kbd.connected && kbd.socdAvailable; onClicked: kbd.socdApply(p.en, p.mode, p.pairs) } }
        Notice { id: note; width: parent.width }
        Connections { target: kbd; function onMessage(t, ok) { note.show(t, ok) } }
    } }
