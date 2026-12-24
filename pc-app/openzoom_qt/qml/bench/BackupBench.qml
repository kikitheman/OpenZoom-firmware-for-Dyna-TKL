import QtQuick
import QtQuick.Dialogs

// Everything that is set on the keyboard in one file, and the way back to an earlier keymap.
Pad {
    id: p
    small: true
    need: "backup"
    titled: "Backup"
    lead: "Keymap, knob, macros, key pairs, advanced keys, lights, game mode, steering, smart keys, speed and sleep times in one file."
    property string path: ""
    FileDialog { id: saveDlg; fileMode: FileDialog.SaveFile; defaultSuffix: "json"; nameFilters: ["OpenZoomTKL Toolbox settings (*.json)"]; onAccepted: kbd.backupExport(selectedFile.toString()) }
    FileDialog { id: openDlg; nameFilters: ["OpenZoomTKL Toolbox settings (*.json)"]; onAccepted: p.path = selectedFile.toString() }
    aside: Component { Row { spacing: 8
        Btn { objectName: "saveBackup"; kind: "main"; text: "Save to a file..."; enabled: kbd.connected; onClicked: saveDlg.open() }
        Btn { objectName: "loadBackup"; text: "Restore..."; enabled: kbd.connected; onClicked: openDlg.open() } } }
    Notice { visible: p.path !== ""; c: Ui.ink; icon_: "undo"; text: "Replace the settings on the keyboard with " + decodeURIComponent(p.path.split("/").pop()) + "? What is on it now is saved first."
        Hold { objectName: "restoreNow"; text: "Hold to restore"; enabled: kbd.connected; onConfirmed: { kbd.backupRestore(p.path); p.path = "" } }
        Btn { text: "No"; onClicked: p.path = "" } }
    Two { share: 0.56
        a: Group { title: "Earlier keymaps"; note: "Every change to the keys and the knob is kept on this PC by itself."; Before { } }
        b: [Group { title: "Good to know"
                Line { visible: reach.link === "ble"; text: "Macros are left out over Bluetooth"; sub: "Use the cable for a full backup" }
                Line { text: "Backups made by itself"; sub: "Before a keyboard update and before a restore, in OpenZoom\\backups"; Btn { text: "Open folder"; onClicked: updater.openBackupFolder() } }
                Line { text: "Not in the file"; sub: "The screen, the battery log and what switch health measured" } },
            Group { title: "Start over"
                Line { text: "The firmware's own keymap"; Hold { text: "Hold to reset"; enabled: kbd.connected; onConfirmed: kbd.resetKeymap() } } }] }
}
