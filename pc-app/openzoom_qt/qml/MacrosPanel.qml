import QtQuick
import QtQuick.Controls

Card { id: p
    property int cur: 0
    property int rev: 0
    Connections { target: kbd; function onMacrosChanged() { if (!ta.activeFocus) { ta.text = kbd.macroText(p.cur) } p.rev++ } }
    Component.onCompleted: ta.text = kbd.macroText(cur)
    Column { spacing: 10; width: parent.width
        Text { text: "Macros"; color: Theme.fg; font.pixelSize: Theme.fs(17); font.bold: true }
        Text { width: parent.width; wrapMode: Text.WordWrap; color: Theme.dim; font.pixelSize: Theme.fs(12)
            text: "One step per line:  type Hello   |   tap ENT   |   down LSFT   |   up LSFT   |   wait 100 (milliseconds). Key names are the QMK names without KC_ (A, ENT, F5, LCTL ...). Lines starting with # are notes. Only plain keyboard characters can be typed. Put a macro on a key from the Keymap list (category Macros)." }
        Text { visible: !kbd.macroAvailable; color: Theme.bad; font.pixelSize: Theme.fs(13); text: kbd.macroNote }
        Flow { width: parent.width; spacing: 6
            Repeater { model: kbd.macroCount
                Rectangle { width: 74; height: 30; radius: 7; color: index === p.cur ? Theme.accent : (ma.containsMouse ? Theme.btnHi : Theme.soft)
                    Text { anchors.centerIn: parent; text: "Macro " + index; font.pixelSize: Theme.fs(12); color: index === p.cur ? Theme.bg : Theme.fg }
                    MouseArea { id: ma; anchors.fill: parent; hoverEnabled: true; onClicked: { p.cur = index; ta.text = kbd.macroText(index) } } } } }
        Rectangle { width: parent.width; height: 240; radius: 10; color: Theme.btnFill; border.width: 1; border.color: ta.activeFocus ? Theme.accent : Theme.btnEdge; clip: true
            Flickable { id: fl; anchors.fill: parent; anchors.margins: 8; contentHeight: ta.height; clip: true
                TextArea.flickable: TextArea { id: ta; enabled: kbd.macroAvailable && kbd.connected; color: Theme.fg; font.family: "Consolas"; font.pixelSize: Theme.fs(13); selectionColor: Theme.accent
                    background: null; wrapMode: TextArea.NoWrap
                    onTextChanged: if (activeFocus) kbd.setMacroText(p.cur, text) }
                ScrollBar.vertical: ScrollBar { } } }
        Row { spacing: 12
            MorphButton { text: "Save macros to keyboard"; width: 260; enabled: kbd.connected && kbd.macroAvailable; onClicked: kbd.macroSave() }
            MorphButton { text: "Reload from keyboard"; width: 220; enabled: kbd.connected; onClicked: kbd.macroLoad() }
            Text { anchors.verticalCenter: parent.verticalCenter; color: Theme.dim; font.pixelSize: Theme.fs(13); text: (p.rev, kbd.macroNote) } }
        Notice { id: note; width: parent.width }
        Connections { target: kbd; function onMessage(t, ok) { note.show(t, ok) } }
    } }
