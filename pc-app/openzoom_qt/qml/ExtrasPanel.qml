import QtQuick

Card { id: p
    property int sec: 0
    property int rev: 0
    Connections { target: kbd; function onExtrasChanged() { p.rev++ } }
    Column { spacing: 10; width: parent.width
        Text { text: "Advanced keys"; color: Theme.fg; font.pixelSize: Theme.fs(17); font.bold: true }
        Text { width: parent.width; wrapMode: Text.WordWrap; color: Theme.dim; font.pixelSize: Theme.fs(12)
            text: "Write keys as their QMK names without KC_ (A, ENT, F5), with modifiers (Ctrl+Shift+A), Macro 3, TD 0, or a hex code (0x1234). Leave a row empty to switch it off." }
        Text { visible: !kbd.extrasAvailable; color: Theme.bad; font.pixelSize: Theme.fs(13); text: kbd.extrasNote }
        Segmented { model: kbd.extraSections.map(function (s) { return s.title }); current: p.sec; onPicked: (i) => p.sec = i }
        Text { width: parent.width; wrapMode: Text.WordWrap; color: Theme.dim; font.pixelSize: Theme.fs(13); text: kbd.extraSections[p.sec].note }
        Column { spacing: 4
            Row { spacing: 8
                Item { width: 24; height: 1 }
                Repeater { model: kbd.extraSections[p.sec].cols; Text { width: 130; text: modelData; color: Theme.dim; font.pixelSize: Theme.fs(12) } } }
            Repeater { model: kbd.extraRowCount
                Row { spacing: 8; property int ri: index
                    Text { width: 24; anchors.verticalCenter: parent.verticalCenter; text: index; color: Theme.dim; font.pixelSize: Theme.fs(13) }
                    Repeater { model: kbd.extraSections[p.sec].cols.length
                        Field { id: ef; width: 130; enabled: kbd.connected && kbd.extrasAvailable
                            function cell() { return kbd.extraRow(kbd.extraSections[p.sec].table, parent.ri)[index] || "" }
                            text: { p.rev; p.sec; return cell() }
                            onTextChanged: kbd.setExtra(kbd.extraSections[p.sec].table, parent.ri, index, text)
                            // typing breaks the binding above: another section, or what was read from the keyboard, still shows
                            Connections { target: p; function onSecChanged() { ef.text = ef.cell() } function onRevChanged() { ef.text = ef.cell() } } } } } } }
        Row { spacing: 12
            MorphButton { text: "Save to keyboard"; width: 220; enabled: kbd.connected && kbd.extrasAvailable; onClicked: kbd.extrasSave() }
            MorphButton { text: "Reload from keyboard"; width: 220; enabled: kbd.connected; onClicked: kbd.extrasLoad() } }
        Notice { id: note; width: parent.width }
        Connections { target: kbd; function onMessage(t, ok) { note.show(t, ok) } }
    } }
