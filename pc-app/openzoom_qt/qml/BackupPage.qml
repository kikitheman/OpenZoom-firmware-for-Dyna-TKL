import QtQuick
import QtQuick.Dialogs

Page {
    id: p
    objectName: "backupPage"
    title: "Backup and history"
    lead: "Keep everything you set on the keyboard in a file, and go back to an earlier keymap."
    need: "backup"
    property string path: ""
    FileDialog { id: saveDlg; fileMode: FileDialog.SaveFile; defaultSuffix: "json"; nameFilters: ["OpenZoomTKL Toolbox settings (*.json)"]; onAccepted: kbd.backupExport(selectedFile.toString()) }
    FileDialog { id: openDlg; nameFilters: ["OpenZoomTKL Toolbox settings (*.json)"]; onAccepted: p.path = selectedFile.toString() }
    Section { title: "Everything in one file"; line: false; note: "Keymap, knob, macros, key pairs, advanced keys, all lights, game mode, steering, smart keys, speed and sleep times."
        SetRow { text: "Save the settings to a file"; sub: reach.link === "ble" ? "Over Bluetooth the macros are left out: use the cable for a full backup" : ""; MorphButton { text: "Save..."; primary: true; enabled: kbd.connected; onClicked: saveDlg.open() } }
        SetRow { text: "Restore from a file"; sub: "What is on the keyboard now is saved first"; MorphButton { text: "Choose..."; enabled: kbd.connected; onClicked: openDlg.open() } }
        SetRow { visible: p.path !== ""; text: "Replace the settings on the keyboard?"; sub: decodeURIComponent(p.path.split("/").pop())
            HoldButton { text: "Restore"; enabled: kbd.connected; onConfirmed: { kbd.backupRestore(p.path); p.path = "" } }
            MorphButton { text: "No"; onClicked: p.path = "" } }
        SetRow { text: "Backups made by itself"; sub: "Before a keyboard update and before a restore, in your user folder, OpenZoom\\backups"; MorphButton { text: "Open folder"; onClicked: updater.openBackupFolder() } }
        Say { topPadding: 6; text: "Not in it: the screen, the battery log and what switch health measured." } }
    Section { title: "Earlier keymaps"; note: "Every change to the keys and the knob is kept on this PC by itself. Click one to see what putting it back would change."
        EarlierKeymaps { few: 8 } }
    Section { title: "Start over"
        SetRow { text: "Keymap back to the firmware's own"; HoldButton { text: "Reset keymap"; enabled: kbd.connected; onConfirmed: kbd.resetKeymap() } } }
}
