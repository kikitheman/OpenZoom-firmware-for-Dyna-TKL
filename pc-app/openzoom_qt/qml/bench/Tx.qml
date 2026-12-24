import QtQuick

// Text of the new window.
Text {
    color: Ui.ink
    font.family: Ui.family; font.pixelSize: Ui.body; font.features: ({"tnum": 1})
    textFormat: Text.PlainText
    linkColor: Ui.accentText
    Accessible.role: Accessible.StaticText; Accessible.name: text; Accessible.ignored: text === ""
}
