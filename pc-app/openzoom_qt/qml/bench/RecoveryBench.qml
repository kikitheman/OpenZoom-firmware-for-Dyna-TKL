import QtQuick

// When the keyboard or its screen does not work any more. The three keys to hold are marked on the keyboard.
Pad {
    id: p
    small: true
    titled: "Recovery"
    lead: "When the keyboard or its screen does not work any more. Your settings stay."
    tint: { var t = {}; board.rescue.forEach(function (i) { if (i >= 0) t[i] = {c: Ui.accent, ink: Ui.accentInk} }); return t }
    aside: Component { Note { text: "Marked: the keys to hold while you plug in the cable, both Shift keys and B." } }
    Two { share: 0.54
        a: [Group { title: "The keyboard does not answer"; note: "In this order."
                Repeater { model: [["Unplug the cable, wait five seconds, plug it in again", "Try another port or cable too: some cables only charge."], ["Hold both Shift keys and B while you plug in the cable", "The keyboard starts in flash mode: no lights, no typing. That is right."], ["Go to Updates and write the firmware again", "It works in flash mode too."]]
                    Item { width: parent.width; height: wd.height + 16
                        Rectangle { width: parent.width; height: 1; color: Ui.hair }
                        Tx { y: 8; text: index + 1; font.weight: Font.DemiBold; color: Ui.accentText }
                        Column { id: wd; x: 24; y: 8; width: parent.width - 24; Tx { width: parent.width; wrapMode: Text.WordWrap; text: modelData[0] } Note { text: modelData[1] } } } }
                Row { spacing: 8; topPadding: 8
                    Btn { kind: "main"; text: "Go to Updates"; onClicked: nav.go("updates") }
                    Btn { text: "How to flash..."; onClicked: Qt.openUrlExternally("https://github.com/kikitheman/OpenZoom-firmware-for-Dyna-TKL/blob/main/docs/flashing.md") } } }]
        b: [Group { title: "Original screen firmware"; note: "Writes the maker's screen firmware back from the backup the app made before it first replaced it."; Steps { restoring: true } },
            Group { title: "Flash mode from here"; note: reach.why.flash !== "" ? reach.why.flash : "Only needed to flash by hand. The keyboard stops typing and shows up as a flash device (2E3C:DF11) until you flash it or plug the cable in again."
                Hold { objectName: "dfu"; text: "Hold to start flash mode"; enabled: reach.why.flash === ""; onConfirmed: kbd.enterDfu() } }] }
}
