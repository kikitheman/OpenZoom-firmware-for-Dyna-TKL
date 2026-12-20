import QtQuick
import QtQuick.Dialogs

Column { id: p
    spacing: 14
    readonly property bool kbAsk: updater.kbStage === "found" || updater.kbStage === "ready"
    readonly property bool scAsk: updater.scStage === "found" || updater.scStage === "ready"
    Card { width: parent.width
        Column { spacing: 10; width: parent.width
            Text { text: "Keyboard firmware"; color: Theme.fg; font.pixelSize: Theme.fs(17); font.bold: true }
            Text { width: parent.width; wrapMode: Text.WordWrap; color: Theme.dim; font.pixelSize: Theme.fs(12)
                text: "Looks for the newest release on GitHub, downloads it, checks its checksum and then asks before flashing it with the flasher that comes in the release. Nothing is changed on the keyboard until you confirm the last step." }
            Text { visible: !updater.windows; width: parent.width; wrapMode: Text.WordWrap; color: Theme.bad; font.pixelSize: Theme.fs(13)
                text: "Updating from the app works on Windows only. Use the steps in docs/flashing.md." }
            MorphButton { text: "How to flash..."; width: 200; onClicked: Qt.openUrlExternally("https://github.com/kikitheman/OpenZoom-firmware-for-Dyna-TKL/blob/main/docs/flashing.md") }
            Text { visible: updater.kbStage !== "idle" || updater.kbText !== ""; width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: Theme.fs(13)
                color: updater.kbStage === "failed" ? Theme.bad : updater.kbStage === "done" ? Theme.good : Theme.fg; text: updater.kbText }
            Text { visible: updater.kbStage === "ready"; width: parent.width; wrapMode: Text.WordWrap; color: Theme.dim; font.pixelSize: Theme.fs(12)
                text: "File: " + updater.kbFile + "\nSHA-256: " + updater.kbDigest }
            Flow { width: parent.width; spacing: 10
                MorphButton { text: "Check for a new version"; width: 260; enabled: !updater.busy && updater.windows && updater.kbStage !== "flashing"
                    onClicked: updater.kbCheck() }
                MorphButton { visible: updater.kbStage === "found"; text: "Download and check"; width: 230; enabled: !updater.busy
                    onClicked: updater.kbDownload() }
                HoldButton { visible: updater.kbStage === "ready"; text: "Flash firmware " + updater.kbTag; enabled: !updater.busy
                    onConfirmed: updater.kbFlash() }
                MorphButton { visible: p.kbAsk; text: "Cancel"; width: 140; enabled: !updater.busy; onClicked: updater.kbCancel() } }
        } }
    FileDialog { id: restoreDlg; nameFilters: ["Screen backup (*.bin)", "All files (*)"]; currentFolder: updater.scBackupUrl
        onAccepted: updater.scRestoreSetPath(selectedFile.toString()) }
    Card { width: parent.width
        Column { spacing: 10; width: parent.width
            Text { text: "Screen firmware"; color: Theme.fg; font.pixelSize: Theme.fs(17); font.bold: true }
            Text { width: parent.width; wrapMode: Text.WordWrap; color: Theme.dim; font.pixelSize: Theme.fs(12)
                text: "Writes the OpenZoom firmware of the screen module through the keyboard. Needs the USB cable and a keyboard firmware that supports it (update the keyboard first if it says so). Use at your own risk, see the disclaimer." }
            Text { visible: updater.scStage !== "idle" || updater.scText !== ""; width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: Theme.fs(13)
                color: updater.scStage === "failed" ? Theme.bad : updater.scStage === "done" ? Theme.good : Theme.fg; text: updater.scText }
            Column { visible: updater.scStage === "restorepick"; spacing: 8; width: parent.width
                Row { spacing: 10; width: parent.width
                    Field { id: rpath; width: parent.width - 150; text: updater.scRestorePath; placeholder: "Backup file (.bin)"
                        onAccepted: updater.scRestoreAsk(text) }
                    MorphButton { text: "Browse..."; width: 140; onClicked: restoreDlg.open() } }
                Row { spacing: 10
                    MorphButton { text: "Use this backup"; width: 220; enabled: !updater.busy && rpath.text !== ""; onClicked: updater.scRestoreAsk(rpath.text) }
                    MorphButton { text: "Cancel"; width: 140; onClicked: updater.scCancelAsk() } } }
            Column { visible: updater.scStage === "ready"; spacing: 6; width: parent.width
                Text { width: parent.width; wrapMode: Text.WordWrap; color: Theme.dim; font.pixelSize: Theme.fs(12)
                    text: "File: " + updater.scFile + (updater.scRestoring ? "" : "\nSHA-256: " + updater.scDigest) }
                Text { width: parent.width; wrapMode: Text.WordWrap; color: Theme.fg; font.pixelSize: Theme.fs(13)
                    text: "What you do:\n 1. Keep the keyboard on its USB cable and close other programs that use the screen.\n 2. Remove the top half of the keyboard so the screen is disconnected.\n 3. Hold the button below. When this page asks, put the top half back on within 2 minutes and wait until it says Done." }
                Text { width: parent.width; wrapMode: Text.WordWrap; color: Theme.dim; font.pixelSize: Theme.fs(12)
                    text: "If the screen module has firmware that is not OpenZoom (the original one), the app first saves the whole screen module (16 MB, about an hour) in your user folder, OpenZoom\\backups. Keep that file: it is the only way back to the original look. If something goes wrong halfway the screen stays dark, but nothing is broken for good: do the same steps again." } }
            Rectangle { visible: !updater.scRestoring && ["ready", "writing", "done"].indexOf(updater.scStage) >= 0
                width: parent.width; height: warn.implicitHeight + 20; radius: 8; color: "transparent"; border.color: Theme.bad; border.width: 1
                Text { id: warn; x: 10; y: 10; width: parent.width - 20; wrapMode: Text.WordWrap; color: Theme.fg; font.pixelSize: Theme.fs(13)
                    text: "⚠ Original screen firmware backup: " + updater.scBackupFolder + "\n" + (updater.scHasFullBackup
                        ? "Keep a copy of it somewhere safe: without it you cannot go back to the original firmware."
                        : "If the screen still has the original firmware, it is saved there before anything is written. Keep that file: without it you cannot go back. A screen that already runs OpenZoom is not backed up again.") } }
            Column { visible: updater.scStage === "writing" || updater.scStage === "done" || (updater.scStage === "failed" && updater.scStep >= 0); spacing: 4; width: parent.width
                Text { visible: updater.scStage === "writing"; width: parent.width; wrapMode: Text.WordWrap; color: Theme.dim; font.pixelSize: Theme.fs(12)
                    text: "Keep the keyboard on its USB cable and do not close the app. " + updater.closeWarning }
                Repeater { model: updater.scSteps
                    Row { spacing: 8
                        Text { width: 18; font.pixelSize: Theme.fs(13); color: Theme.accent; text: index < updater.scStep ? "✓" : index === updater.scStep ? "▶" : "○" }
                        Text { width: p.width - 80; wrapMode: Text.WordWrap; font.pixelSize: Theme.fs(13); color: index <= updater.scStep ? Theme.fg : Theme.dim; text: (index + 1) + ". " + modelData } } }
                Item { width: parent.width; height: 22
                    Rectangle { anchors.verticalCenter: parent.verticalCenter; width: parent.width - 110; height: 8; radius: 4; color: Theme.btn
                        Rectangle { width: parent.width * (updater.scStep > 0 ? updater.scFrac : 0); height: parent.height; radius: 4; color: Theme.accent } }
                    Text { anchors.right: parent.right; anchors.verticalCenter: parent.verticalCenter; font.pixelSize: Theme.fs(12); color: Theme.dim
                        text: updater.scStage === "writing" ? (updater.scStep > 0 ? Math.round(updater.scFrac * 100) + "%" : "") + "  " + updater.scElapsed : "" } } }
            Flow { width: parent.width; spacing: 10
                MorphButton { visible: updater.scStage !== "restorepick"; text: "Check for a new version"; width: 260; enabled: !updater.busy && updater.scStage !== "writing"
                    onClicked: updater.scCheck() }
                MorphButton { visible: updater.scStage === "found"; text: "Download and check"; width: 230; enabled: !updater.busy
                    onClicked: updater.scDownload() }
                MorphButton { visible: !p.scAsk && ["writing", "restorepick"].indexOf(updater.scStage) < 0; text: "Restore original screen firmware..."; width: 320
                    enabled: !updater.busy; onClicked: updater.scRestorePickFile() }
                HoldButton { visible: updater.scStage === "ready"; text: updater.scRestoring ? "Restore original screen firmware" : "Write screen firmware " + updater.scTag; enabled: !updater.busy
                    onConfirmed: updater.scWrite() }
                MorphButton { visible: p.scAsk; text: "Cancel"; width: 140; enabled: !updater.busy; onClicked: updater.scCancelAsk() }
                MorphButton { visible: updater.scStage === "writing"; text: "Cancel the write"; width: 200; enabled: updater.scCanCancel
                    onClicked: updater.scCancelWrite() }
                MorphButton { visible: updater.scBackupSaved; text: "Open backup folder"; width: 220; onClicked: updater.openBackupFolder() } }
        } }
}
