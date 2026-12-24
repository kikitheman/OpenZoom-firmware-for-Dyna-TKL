import QtQuick

Page {
    objectName: "logsPage"
    title: "Logs and about"
    lead: "For when something needs looking into."
    Section { title: "About"; line: false
        SetRow { text: "OpenZoomTKL Toolbox " + backend.version; sub: "By Athomix. Open source, GPL-3.0"; strong: true
            MorphButton { text: "Open on GitHub"; onClicked: Qt.openUrlExternally("https://github.com/kikitheman/OpenZoom-firmware-for-Dyna-TKL") } }
        SetRow { text: "Your data"; sub: "Nothing leaves this PC except the weather lookup and the look for updates." }
        SetRow { text: "Weather"; sub: "Data by Open-Meteo.com (CC BY 4.0)" } }
    Section { title: "Last picture upload"
        Txt { width: parent.width; topPadding: 10; wrapMode: Text.WrapAnywhere; color: Theme.dim; font.family: "Consolas"; font.pixelSize: Theme.fs(12); text: gifModel.logText === "" ? "Nothing yet." : gifModel.logText } }
    Section { title: "Start over"
        SetRow { text: "This app's settings"; sub: "The keyboard is not touched"; HoldButton { text: "Reset to defaults"; onConfirmed: backend.resetSettings() } } }
}
