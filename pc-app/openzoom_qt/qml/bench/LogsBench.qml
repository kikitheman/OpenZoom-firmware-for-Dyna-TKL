import QtQuick

// For when something needs looking into.
Pad {
    small: true
    titled: "OpenZoom " + backend.version
    lead: "By Athomix. Open source, GPL-3.0."
    aside: Component { Item { Btn { text: "Open on GitHub"; onClicked: Qt.openUrlExternally("https://github.com/kikitheman/OpenZoom-firmware-for-Dyna-TKL") } } }
    Two {
        a: Group { title: "About"
            Line { text: "Your data"; sub: "Nothing leaves this PC except the weather lookup and the look for updates." }
            Line { text: "Weather"; sub: "Data by Open-Meteo.com (CC BY 4.0)" }
            Line { text: "Typeface"; sub: "Barlow by Jeremy Tribby (SIL Open Font License)" } }
        b: Group { title: "Start over"
            Line { text: "This app's settings"; sub: "The keyboard is not touched"; Hold { text: "Hold to reset"; onConfirmed: backend.resetSettings() } } } }
    Group { title: "Last picture sent"
        Tx { width: parent.width; wrapMode: Text.WrapAnywhere; color: Ui.dim; font.family: "Consolas"; font.pixelSize: Ui.tiny; text: gifModel.logText === "" ? "Nothing yet." : gifModel.logText } }
}
