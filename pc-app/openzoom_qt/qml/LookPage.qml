import QtQuick

Page {
    id: page
    objectName: "lookPage"
    title: "Appearance"
    lead: "How this app looks."
    property bool restart: false
    Connections { target: backend; function onRestartNeeded() { page.restart = true } }
    Section { title: "Colours"; line: false
        SettingRow { kind: "choice"; key: "theme"; label: "Look"; choices: ["light", "dark", "system"]; names: ["Light", "Dark", "As Windows"] }
        SettingRow { kind: "choice"; key: "style"; label: "Style"; sub: "Glass: see-through sheets over a soft picture in your accent colour"; choices: ["flat", "glass"]; names: ["Flat", "Glass"] }
        SetRow { text: "Accent colour"; sub: "The first one is the app's own"
            Repeater { model: backend.accents
                Rectangle { objectName: "accent" + index; width: 26; height: 26; radius: 13; anchors.verticalCenter: parent.verticalCenter; color: modelData[2]; activeFocusOnTab: true
                    readonly property bool on: Qt.colorEqual(modelData[2], Theme.accent)
                    Accessible.role: Accessible.Button; Accessible.name: modelData[0]; Accessible.onPressAction: backend.set("accent", modelData[1])
                    Keys.onSpacePressed: backend.set("accent", modelData[1])
                    Rectangle { anchors.fill: parent; anchors.margins: -4; radius: 17; color: "transparent"; border.width: 2; border.color: parent.on || parent.activeFocus ? Theme.fg : "transparent" }
                    MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: backend.set("accent", modelData[1]) } } } }
        SetRow { text: "Another colour"
            Field { id: hex; width: 100; text: backend.accent; placeholder: "#rrggbb" }
            MorphButton { text: "Use"; onClicked: { var v = hex.text.trim(); if (/^#[0-9a-fA-F]{6}$/.test(v)) backend.set("accent", v.toLowerCase()) } } } }
    Section { title: "Text and size"
        SetRow { text: "Typeface"; Dropdown { width: 220; model: backend.fontFamilies; popupHeight: 320; current: backend.get("ui_font") === "" ? "(system default)" : backend.get("ui_font"); onPicked: (v) => { backend.set("ui_font", v === "(system default)" ? "" : v); current = v } } }
        SettingRow { kind: "spin"; key: "font_size"; label: "Font size"; from: 9; to: 24; unit: "px" }
        SettingRow { kind: "spin"; key: "ui_scale"; label: "Size of everything"; sub: "Counts after a restart of the app"; from: 75; to: 200; step: 5; unit: "%" }
        SetRow { visible: page.restart; text: "The new size needs a restart"; MorphButton { text: "Restart the app"; primary: true; onClicked: shell.restart() } } }
    Section { title: "Motion"; SettingRow { key: "animations"; label: "Smooth animations" } }
}
