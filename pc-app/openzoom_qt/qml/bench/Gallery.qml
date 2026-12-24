import QtQuick

// Development only: every control in every state, to be looked at in both looks.
Rectangle {
    id: g
    gradient: Gradient { GradientStop { position: 0; color: Ui.bench0 } GradientStop { position: 1; color: Ui.bench1 } }
    readonly property var states: ["", "hover", "press", "focus", "off"]
    component Head: Tx { font.pixelSize: Ui.small; color: Ui.dim; height: 24; verticalAlignment: Text.AlignVCenter }
    component Name: Tx { width: 130; height: 46; verticalAlignment: Text.AlignVCenter; color: Ui.dim }
    Flickable { anchors.fill: parent; anchors.margins: 32; contentHeight: all.height; clip: false
        Column { id: all; spacing: 26; width: parent.width
            Tx { text: "Controls"; font.pixelSize: Ui.title; font.weight: Font.DemiBold }
            Grid { columns: 6; columnSpacing: 26; rowSpacing: 6; verticalItemAlignment: Grid.AlignVCenter
                Head { text: " "; width: 130 } Head { text: "At rest" } Head { text: "Pointer on it" } Head { text: "Pressed" } Head { text: "Keyboard focus" } Head { text: "Not possible now" }
                Name { text: "Main button" } Repeater { model: g.states; Btn { text: "Save to keyboard"; kind: "main"; show: modelData; enabled: modelData !== "off" } }
                Name { text: "Button" } Repeater { model: g.states; Btn { text: "Put back"; icon_: "undo"; show: modelData; enabled: modelData !== "off" } }
                Name { text: "Word" } Repeater { model: g.states; Btn { text: "Change"; kind: "text"; show: modelData; enabled: modelData !== "off" } }
                Name { text: "Switch, on" } Repeater { model: g.states; Flip { checked: true; show: modelData; enabled: modelData !== "off" } }
                Name { text: "Switch, off" } Repeater { model: g.states; Flip { show: modelData; enabled: modelData !== "off" } }
                Name { text: "Slider" } Repeater { model: g.states; Slide { width: 140; value: 0.6; show: modelData; enabled: modelData !== "off" } }
                Name { text: "List" } Repeater { model: g.states; Drop { width: 140; model: ["Nothing", "Ctrl", "Shift"]; current: "Ctrl"; show: modelData; enabled: modelData !== "off" } }
                Name { text: "Text" } Repeater { model: g.states; Entry { width: 140; icon_: "find"; placeholderText: "Search"; show: modelData; enabled: modelData !== "off" } }
                Name { text: "Key" } Repeater { model: g.states; Chip { text: "Left Ctrl"; show: modelData; can: modelData !== "off" } }
                Name { text: "Key, chosen" } Repeater { model: g.states; Chip { text: "Left Ctrl"; on: true; show: modelData; can: modelData !== "off" } } }
            Row { spacing: 40
                Column { spacing: 10; Head { text: "Working, dangerous, wrong" }
                    Row { spacing: 12; Btn { text: "Sending"; busy: true } Hold { text: "Hold to erase"; part: 0.45 } Entry { width: 130; text: "0xZZ"; wrong: true } } }
                Column { spacing: 10; Head { text: "Lamps: none, on its way, connected" } Row { spacing: 14; Lamp { fill: 0; s: 9 } Busy { s: 9 } Lamp { s: 9 } } }
                Column { spacing: 10; Head { text: "Icons" } Row { spacing: 12; Repeater { model: ["up", "down", "left", "right", "check", "close", "find", "fold", "go", "warn", "undo", "plug", "turnleft", "push", "turnright", "minus", "plus"]; Ic { name: modelData } } } } }
            Row { spacing: 40
                Colour { hue: 20; sat: 200; onMoved: (h, s) => { hue = h; sat = s } }
                Tabs { model: ["Base", "Fn", "Layer 2"]; onPicked: (i) => current = i; marks: [false, true, false] }
                Item { width: 220; height: 90; Slab { anchors.fill: parent } Tx { anchors.centerIn: parent; text: "Lists and questions" } } } } }
}
