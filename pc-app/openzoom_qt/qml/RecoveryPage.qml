import QtQuick

Page {
    id: p
    objectName: "recoveryPage"
    title: "Recovery"
    lead: "When the keyboard or its screen does not work any more."
    Section { title: "The keyboard does not answer"; line: false; note: "In this order. Your settings stay."
        Repeater { model: [["Unplug the cable, wait five seconds, plug it in again", "Try another port or cable too: some cables only charge."], ["Hold both Shift keys and B while you plug in the cable", "The keyboard starts in flash mode: no lights, no typing. That is right."],
                ["Go to Updates and write the firmware again", "It works in flash mode too."]]
            SetRow { text: (index + 1) + ".  " + modelData[0]; sub: modelData[1]; line: index > 0 } }
        Item { width: 1; height: 10 }
        Row { spacing: 8
            MorphButton { text: "Go to Updates"; primary: true; onClicked: nav.go("updates") }
            MorphButton { text: "How to flash..."; onClicked: Qt.openUrlExternally("https://github.com/kikitheman/OpenZoom-firmware-for-Dyna-TKL/blob/main/docs/flashing.md") } } }
    Section { title: "Flash mode from here"; note: "Only needed to flash by hand."
        SetRow { text: "Start flash mode"; sub: reach.why.flash !== "" ? reach.why.flash : "The keyboard stops typing and shows up as a flash device (2E3C:DF11) until you flash it or plug the cable in again."
            HoldButton { objectName: "dfu"; text: "Flash mode"; enabled: reach.why.flash === ""; onConfirmed: kbd.enterDfu() } } }
    Section { title: "Original screen firmware"; note: "Writes the maker's screen firmware back from the backup the app made before it first replaced it."
        ScreenFlow { restoring: true } }
}
