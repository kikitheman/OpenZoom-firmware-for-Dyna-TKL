import QtQuick
import QtQuick.Dialogs

// Writing the screen's firmware, step by step: a new version (Updates) or the original one from its backup (Recovery).
Column {
    id: f
    property bool restoring: false
    property bool mine: !restoring
    readonly property string stage: updater.scStage
    readonly property bool shown: mine && stage !== "idle"
    width: parent ? parent.width : 300; spacing: 12
    function whose() { if (stage === "restorepick" || updater.scRestoring) mine = restoring; else if (["found", "ready", "writing"].indexOf(stage) >= 0) mine = !restoring }
    onStageChanged: whose()
    Component.onCompleted: whose()
    FileDialog { id: dlg; nameFilters: ["Screen backup (*.bin)", "All files (*)"]; currentFolder: updater.scBackupUrl; onAccepted: updater.scRestoreSetPath(selectedFile.toString()) }
    Notice { visible: f.mine && updater.scText !== ""; icon_: f.stage === "failed" ? "warn" : f.stage === "done" ? "check" : "right"; c: f.stage === "failed" ? Ui.bad : f.stage === "done" ? Ui.good : Ui.ink; text: updater.scText }
    Row { visible: f.shown && f.stage === "restorepick"; spacing: 8; width: parent.width
        Entry { id: rpath; width: Math.min(420, parent.width - 120); text: updater.scRestorePath; placeholderText: "Backup file (.bin)"; Accessible.name: "Backup file"; onAccepted: updater.scRestoreAsk(text) }
        Btn { text: "Browse..."; onClicked: dlg.open() } }
    Column { visible: f.shown && f.stage === "ready"; width: parent.width; spacing: 6
        Repeater { model: ["Keep the keyboard on its USB cable and close other programs that use the screen.", "Hold the button below and wait until it says Done. The screen restarts by itself.",
                "Only if this page asks for it: take the top half of the keyboard off and put it back on within 2 minutes. That is needed the first time, and when the screen hangs."]
            Item { width: f.width; height: tt.height; Tx { text: index + 1; color: Ui.dim } Tx { id: tt; x: 24; width: parent.width - 24; wrapMode: Text.WordWrap; lineHeight: 1.1; text: modelData } } }
        Note { topPadding: 4; text: "If the screen module has firmware that is not OpenZoom (the original one), the app first saves the whole screen module (16 MB, about an hour) in your user folder, OpenZoom\\backups. If something goes wrong halfway the screen stays dark, but nothing is broken for good: do the same steps again." }
        Note { text: "File: " + updater.scFile + (updater.scRestoring ? "" : "\nSHA-256: " + updater.scDigest); wrapMode: Text.WrapAnywhere } }
    Notice { visible: f.shown && !updater.scRestoring && ["ready", "writing", "done"].indexOf(f.stage) >= 0; c: Ui.bad
        text: "Original screen firmware backup: " + updater.scBackupFolder + "\n" + (updater.scHasFullBackup ? "Keep a copy of it somewhere safe: without it you cannot go back to the original firmware."
            : "If the screen still has the original firmware, it is saved there before anything is written. Keep that file: without it you cannot go back. A screen that already runs OpenZoom is not backed up again.") }
    Column { visible: f.shown && (f.stage === "writing" || f.stage === "done" || (f.stage === "failed" && updater.scStep >= 0)); spacing: 6; width: parent.width
        Repeater { model: updater.scSteps
            Item { id: sr; width: f.width; height: st_.height; readonly property int how: index < updater.scStep || f.stage === "done" ? 2 : index === updater.scStep ? 1 : 0
                Ic { visible: sr.how > 0; name: sr.how === 2 ? "check" : f.stage === "failed" ? "warn" : "right"; c: sr.how === 1 && f.stage === "failed" ? Ui.bad : Ui.accentText; y: 2 }
                Tx { id: st_; x: 24; width: parent.width - 24; wrapMode: Text.WordWrap; color: sr.how ? Ui.ink : Ui.dim; font.weight: sr.how === 1 ? Font.DemiBold : Font.Normal; text: modelData } } }
        Item { width: parent.width; height: 26; visible: f.stage === "writing"
            Rectangle { id: tr; anchors.verticalCenter: parent.verticalCenter; width: parent.width - 130; height: 6; radius: 3; color: Ui.groove
                Accessible.role: Accessible.ProgressBar; Accessible.name: "Progress, " + pc.text
                Rectangle { width: parent.width * (updater.scStep > 0 ? updater.scFrac : 0); height: parent.height; radius: 3; color: Ui.accentText } }
            Tx { id: pc; anchors.right: parent.right; anchors.verticalCenter: parent.verticalCenter; color: Ui.dim; text: (updater.scStep > 0 ? Math.round(updater.scFrac * 100) + " %" : "") + "   " + updater.scElapsed } }
        Note { visible: f.stage === "writing"; text: "Keep the keyboard on its USB cable and do not close the app. " + updater.closeWarning } }
    Flow { width: parent.width; spacing: 8
        Btn { objectName: "scCheck"; visible: !f.restoring && ["restorepick", "writing"].indexOf(f.stage) < 0 && !updater.scRestoring; text: "Check for a new version"; enabled: !updater.busy; onClicked: { f.mine = true; updater.scCheck() } }
        Btn { visible: f.shown && f.stage === "found"; kind: "main"; text: "Download and check"; enabled: !updater.busy; onClicked: updater.scDownload() }
        Btn { objectName: "scRestore"; visible: f.restoring && ["found", "ready", "writing", "restorepick"].indexOf(f.stage) < 0; text: "Restore the original..."; enabled: !updater.busy; onClicked: updater.scRestorePickFile() }
        Btn { visible: f.shown && f.stage === "restorepick"; kind: "main"; text: "Use this backup"; enabled: !updater.busy && rpath.text !== ""; onClicked: updater.scRestoreAsk(rpath.text) }
        Btn { visible: f.shown && f.stage === "restorepick"; text: "Cancel"; onClicked: updater.scCancelAsk() }
        Hold { objectName: "scWrite"; visible: f.shown && f.stage === "ready"; bad: updater.scRestoring; kind: updater.scRestoring ? "" : "main"; text: updater.scRestoring ? "Hold to restore the original" : "Hold to write " + updater.scTag; enabled: !updater.busy; onConfirmed: updater.scWrite() }
        Btn { visible: f.shown && (f.stage === "found" || f.stage === "ready"); text: "Cancel"; enabled: !updater.busy; onClicked: updater.scCancelAsk() }
        Btn { visible: f.shown && f.stage === "writing"; text: "Cancel the write"; enabled: updater.scCanCancel; onClicked: updater.scCancelWrite() }
        Btn { visible: f.restoring || updater.scBackupSaved; kind: "text"; text: "Open backup folder"; onClicked: updater.openBackupFolder() } }
}
