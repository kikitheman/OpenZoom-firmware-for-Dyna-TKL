import QtQuick

// Newer firmware for the keyboard and for its screen, and the newer app.
Pad {
    id: p
    small: true
    need: at === 2 ? "" : "updates"
    titled: "Updates"
    lead: "Newer firmware for the keyboard and its screen, and the newest app. Nothing is written until you hold the button."
    side: ["Keyboard", "Screen", "App"]
    readonly property string stage: updater.kbStage
    // what is being written lies open: the screen part starts there by itself
    Connections { target: updater; function onChanged() { if (updater.scStage === "writing" && !updater.scRestoring && p.at !== 1) p.at = 1 } }
    component Ready: Line { id: rd; property int how: 0; property string says: ""           // 0 later, 1 ready, 2 missing
        Ic { visible: rd.how > 0; anchors.verticalCenter: parent.verticalCenter; name: rd.how === 1 ? "check" : "warn"; c: rd.how === 1 ? Ui.good : Ui.bad }
        Tx { anchors.verticalCenter: parent.verticalCenter; text: rd.says; color: rd.how === 1 ? Ui.good : rd.how === 2 ? Ui.bad : Ui.dim } }
    Connections { target: backend; function onSettingChanged(k) { if (k === "beta_releases") themeModel.forgetFirmware() } }
    Opt { objectName: "beta"; rule: false; from: "app"; key: "beta_releases"; text: "Get beta releases"; sub: "Early versions for testing, for the keyboard, the screen, the app and the themes. They can have faults. Off: only finished releases" }
    Item { width: 1; height: 14 }
    Leaf { here: p.at === 0
        Group { title: "Keyboard firmware"; note: "Looks on GitHub, downloads, checks the file, then asks."
            Notice { visible: !updater.windows; text: "Updating from the app works on Windows only. Use the steps in docs/flashing.md." }
            Notice { visible: updater.kbText !== ""; icon_: p.stage === "failed" ? "warn" : p.stage === "done" ? "check" : "right"; c: p.stage === "failed" ? Ui.bad : p.stage === "done" ? Ui.good : Ui.ink; text: updater.kbText }
            Flow { width: parent.width; spacing: 8; topPadding: 4; bottomPadding: 18
                Btn { objectName: "kbCheck"; kind: ["found", "ready"].indexOf(p.stage) < 0 ? "main" : ""; text: "Check for a new version"; busy: p.stage === "flashing"; enabled: !updater.busy && updater.windows && p.stage !== "flashing"; onClicked: updater.kbCheck() }
                Btn { visible: p.stage === "found"; kind: "main"; text: "Download and check"; enabled: !updater.busy; onClicked: updater.kbDownload() }
                Hold { objectName: "kbFlash"; visible: p.stage === "ready"; bad: false; kind: "main"; text: "Hold to update to " + updater.kbTag; enabled: !updater.busy && reach.link !== "ble"; onConfirmed: updater.kbFlash() }
                Btn { visible: p.stage === "found" || p.stage === "ready"; text: "Cancel"; enabled: !updater.busy; onClicked: updater.kbCancel() } }
            Ready { text: "USB cable"; sub: reach.link === "usb" ? "" : "The update goes through the cable"; how: reach.link === "usb" ? 1 : 2; says: reach.link === "usb" ? "Connected" : "Missing" }
            Ready { text: "The right file for this board"; sub: p.stage === "ready" ? updater.kbFile + "\nSHA-256: " + updater.kbDigest : ""; how: p.stage === "ready" ? 1 : 0; says: p.stage === "ready" ? "Checked" : "After the download" }
            Ready { text: "A backup of your settings"; says: "By itself, right before the update" }
            Line { text: "If the keyboard does not come back"; sub: "With the cable in, hold both Shift keys and press B, then update again. More ways are under Recovery."; Btn { kind: "text"; text: "Recovery"; icon2: "right"; onClicked: nav.go("recovery") } } } }
    Leaf { here: p.at === 1
        Column { width: parent ? parent.width : 600
            Group { title: "Screen firmware"; note: "Goes through the keyboard, by cable. Update the keyboard first if this page says so. At your own risk, see the disclaimer."
                Steps { bottomPadding: 14 }
                Line { text: "What the screen has"; sub: themeModel.fwMessage; Btn { text: "Look"; onClicked: themeModel.checkFirmware(true) } }
                Opt { from: "app"; key: "screen_update_check"; text: "Look for a new version once a day"; sub: "Only a notice, nothing is downloaded" } } } }
    Leaf { here: p.at === 2
        Group { title: "This app"; note: "You have version " + backend.version + ". The new one comes from GitHub into your Downloads folder and is checked; this app is not changed."
            Notice { visible: updater.appText !== ""; icon_: updater.appStage === "failed" ? "warn" : updater.appStage === "done" ? "check" : "right"; c: updater.appStage === "failed" ? Ui.bad : updater.appStage === "done" ? Ui.good : Ui.ink; text: updater.appText }
            Flow { width: parent.width; spacing: 8; topPadding: 4
                Btn { objectName: "appCheck"; kind: updater.appStage === "found" ? "" : "main"; text: "Check for a new version"; enabled: !updater.busy; onClicked: updater.appCheck() }
                Btn { objectName: "appGet"; visible: updater.appStage === "found"; kind: "main"; text: "Download"; enabled: !updater.busy; onClicked: updater.appDownload() }
                Btn { visible: updater.appStage === "done"; text: "Show the file"; onClicked: updater.appShow() } } } }
}
