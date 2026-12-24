import QtQuick
import QtQuick.Dialogs

// The steps of writing the screen's firmware: a new version (Updates page) or the original one from its backup (Recovery page).
Column {
    id: f
    property bool restoring: false
    property bool mine: !restoring
    readonly property string stage: updater.scStage
    readonly property bool shown: mine && stage !== "idle"
    width: parent ? parent.width : 300
    spacing: 10
    function whose() { if (stage === "restorepick" || updater.scRestoring) mine = restoring; else if (["found", "ready", "writing"].indexOf(stage) >= 0) mine = !restoring }
    onStageChanged: whose()
    Component.onCompleted: whose()
    FileDialog { id: dlg; nameFilters: ["Screen backup (*.bin)", "All files (*)"]; currentFolder: updater.scBackupUrl; onAccepted: updater.scRestoreSetPath(selectedFile.toString()) }
    Txt { visible: f.mine && updater.scText !== ""; width: parent.width; wrapMode: Text.WordWrap; topPadding: 8; color: f.stage === "failed" ? Theme.bad : f.stage === "done" ? Theme.good : Theme.fg; text: updater.scText }
    Row { visible: f.shown && f.stage === "restorepick"; spacing: 8; width: parent.width
        Field { id: rpath; width: parent.width - br.width - 8; text: updater.scRestorePath; placeholder: "Backup file (.bin)"; onAccepted: updater.scRestoreAsk(text) }
        MorphButton { id: br; text: "Browse..."; onClicked: dlg.open() } }
    Row { visible: f.shown && f.stage === "restorepick"; spacing: 8
        MorphButton { text: "Use this backup"; primary: true; enabled: !updater.busy && rpath.text !== ""; onClicked: updater.scRestoreAsk(rpath.text) }
        MorphButton { text: "Cancel"; onClicked: updater.scCancelAsk() } }
    Say { visible: f.shown && f.stage === "ready"; text: "File: " + updater.scFile + (updater.scRestoring ? "" : "\nSHA-256: " + updater.scDigest) }
    Txt { visible: f.shown && f.stage === "ready"; width: parent.width; wrapMode: Text.WordWrap
        text: "What you do:\n 1. Keep the keyboard on its USB cable and close other programs that use the screen.\n 2. Hold the button below and wait until it says Done. The screen restarts by itself.\n 3. Only if this page asks for it: take the top half of the keyboard off and put it back on within 2 minutes. That is needed the first time, and when the screen hangs." }
    Say { visible: f.shown && f.stage === "ready"; text: "If the screen module has firmware that is not OpenZoom (the original one), the app first saves the whole screen module (16 MB, about an hour) in your user folder, OpenZoom\\backups. If something goes wrong halfway the screen stays dark, but nothing is broken for good: do the same steps again." }
    Bar { visible: f.shown && !updater.scRestoring && ["ready", "writing", "done"].indexOf(f.stage) >= 0; width: parent.width; bad: true
        text: "!  Original screen firmware backup: " + updater.scBackupFolder + "\n" + (updater.scHasFullBackup ? "Keep a copy of it somewhere safe: without it you cannot go back to the original firmware."
            : "If the screen still has the original firmware, it is saved there before anything is written. Keep that file: without it you cannot go back. A screen that already runs OpenZoom is not backed up again.") }
    Column { visible: f.shown && (f.stage === "writing" || f.stage === "done" || (f.stage === "failed" && updater.scStep >= 0)); spacing: 5; width: parent.width
        Say { visible: f.stage === "writing"; text: "Keep the keyboard on its USB cable and do not close the app. " + updater.closeWarning }
        Repeater { model: updater.scSteps
            Row { spacing: 8; width: parent.width
                Txt { width: 18; color: Theme.accent; text: index < updater.scStep ? "✓" : index === updater.scStep ? "▶" : "○" }
                Txt { width: parent.width - 26; wrapMode: Text.WordWrap; color: index <= updater.scStep ? Theme.fg : Theme.dim; text: (index + 1) + ". " + modelData } } }
        Item { width: parent.width; height: 22
            Rectangle { anchors.verticalCenter: parent.verticalCenter; width: parent.width - 110; height: 6; radius: 3; color: Theme.trough
                Rectangle { width: parent.width * (updater.scStep > 0 ? updater.scFrac : 0); height: parent.height; radius: 3; color: Theme.accent } }
            Say { width: 100; anchors.right: parent.right; horizontalAlignment: Text.AlignRight; anchors.verticalCenter: parent.verticalCenter; text: f.stage === "writing" ? (updater.scStep > 0 ? Math.round(updater.scFrac * 100) + " %" : "") + "  " + updater.scElapsed : "" } } }
    Flow { width: parent.width; spacing: 8
        MorphButton { visible: !f.restoring && f.stage !== "restorepick" && !updater.scRestoring; text: "Check for a new version"; enabled: !updater.busy && f.stage !== "writing"; onClicked: { f.mine = true; updater.scCheck() } }
        MorphButton { visible: f.shown && f.stage === "found"; text: "Download and check"; primary: true; enabled: !updater.busy; onClicked: updater.scDownload() }
        MorphButton { visible: f.restoring && ["found", "ready", "writing", "restorepick"].indexOf(f.stage) < 0; text: "Restore the original..."; enabled: !updater.busy; onClicked: updater.scRestorePickFile() }
        HoldButton { visible: f.shown && f.stage === "ready"; primary: true; text: updater.scRestoring ? "Hold to restore the original" : "Hold to write " + updater.scTag; enabled: !updater.busy; onConfirmed: updater.scWrite() }
        MorphButton { visible: f.shown && (f.stage === "found" || f.stage === "ready"); text: "Cancel"; enabled: !updater.busy; onClicked: updater.scCancelAsk() }
        MorphButton { visible: f.shown && f.stage === "writing"; text: "Cancel the write"; enabled: updater.scCanCancel; onClicked: updater.scCancelWrite() }
        MorphButton { visible: f.restoring || updater.scBackupSaved; text: "Open backup folder"; onClicked: updater.openBackupFolder() } }
}
