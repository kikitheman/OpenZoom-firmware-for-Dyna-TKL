import QtQuick

Page {
    id: p
    objectName: "updatesPage"
    title: "Updates"
    lead: "Newer firmware for the keyboard and its screen. Nothing is written until you hold the button."
    need: "updates"
    readonly property string stage: updater.kbStage
    component Check: SetRow { property string state: "Ready"; line: y > 1
        Txt { anchors.verticalCenter: parent.verticalCenter; text: parent.parent.state; font.weight: Font.DemiBold; color: text === "Missing" ? Theme.bad : text === "Ready" ? Theme.good : Theme.dim } }
    Section { title: "Keyboard firmware"; note: "Looks on GitHub, downloads, checks the checksum, then asks."; line: false
        Bar { visible: !updater.windows; width: parent.width; text: "Updating from the app works on Windows only. Use the steps in docs/flashing.md." }
        Check { text: "USB cable"; sub: reach.link === "usb" ? "Connected" : "The update goes through the cable"; state: reach.link === "usb" ? "Ready" : "Missing" }
        Check { text: "The right file for this board"; sub: p.stage === "ready" ? updater.kbFile + "\nSHA-256: " + updater.kbDigest : "Checked after the download"; state: p.stage === "ready" ? "Ready" : "Waiting" }
        Check { text: "A backup of your settings"; sub: "Saved to a file by itself, right before the update"; state: "By itself" }
        Check { text: "If the keyboard does not come back"; sub: "Nothing is lost: hold both Shift keys and B while you plug in the cable, then update again. See Recovery."; state: "Know this" }
        Txt { visible: updater.kbText !== ""; width: parent.width; wrapMode: Text.WordWrap; topPadding: 10; color: p.stage === "failed" ? Theme.bad : p.stage === "done" ? Theme.good : Theme.fg; text: updater.kbText }
        Item { width: 1; height: 12 }
        Flow { width: parent.width; spacing: 8
            MorphButton { objectName: "kbCheck"; text: "Check for a new version"; primary: ["found", "ready"].indexOf(p.stage) < 0; enabled: !updater.busy && updater.windows && p.stage !== "flashing"; onClicked: updater.kbCheck() }
            MorphButton { visible: p.stage === "found"; text: "Download and check"; primary: true; enabled: !updater.busy; onClicked: updater.kbDownload() }
            HoldButton { objectName: "kbFlash"; visible: p.stage === "ready"; primary: true; text: "Hold to update to " + updater.kbTag; enabled: !updater.busy && reach.link !== "ble"; onConfirmed: updater.kbFlash() }
            MorphButton { visible: p.stage === "found" || p.stage === "ready"; text: "Cancel"; enabled: !updater.busy; onClicked: updater.kbCancel() } } }
    Section { title: "Screen firmware"; note: "Goes through the keyboard, by cable. Update the keyboard first if this page says so. At your own risk, see the disclaimer."
        SetRow { text: "What the screen has"; sub: themeModel.fwMessage; MorphButton { text: "Check"; onClicked: themeModel.checkFirmware(true) } }
        SettingRow { key: "screen_update_check"; label: "Look once a day"; sub: "Only a notice, nothing is downloaded" }
        ScreenFlow { } }
}
