import QtQuick

// For when something needs looking into.
Pad {
    small: true
    titled: "OpenZoom " + backend.version
    lead: "By Athomix. Open source, GPL-3.0."
    aside: Component { Item { Btn { text: "Open on GitHub"; onClicked: Qt.openUrlExternally("https://github.com/kikitheman/OpenZoom-firmware-for-Dyna-TKL") } } }
    Two {
        a: Group { title: "About"
            Line { text: "Your data"; sub: "Nothing leaves this PC except the city for the weather, and requests to GitHub for updates, themes and word lists." }
            Line { text: "Weather"; sub: "Data by Open-Meteo.com (CC BY 4.0)" }
            Line { text: "Typeface"; sub: "Barlow by Jeremy Tribby (SIL Open Font License)" } }
        b: Group { title: "Log file"; note: "Start, connections, uploads, updates, games and errors. Never what you type, and no notification texts. Attach it when you report a problem."
            Row { spacing: 8; topPadding: 4; bottomPadding: 14
                Btn { objectName: "openLog"; kind: "main"; text: "Open log"; onClicked: backend.openLog(false) }
                Btn { text: "Open folder"; onClicked: backend.openLog(true) } } }
    }
    Two {
        a: Group { title: "Start over"
            Line { text: "This app's settings"; sub: "The keyboard is not touched"; Hold { text: "Hold to reset"; onConfirmed: backend.resetSettings() } } } }
    Group { title: "Last picture sent"
        Tx { width: parent.width; wrapMode: Text.WrapAnywhere; color: Ui.dim; font.family: "Consolas"; font.pixelSize: Ui.tiny; text: gifModel.logText === "" ? "Nothing yet." : gifModel.logText } }
}
