import QtQuick

Item {
    id: p
    property int tab: 0
    Column { spacing: 16; width: parent.width
        Segmented { model: ["Keymap", "Lighting", "Macros", "Advanced keys"]; current: p.tab; onPicked: (i) => p.tab = i }
        Card { width: parent.width
            Column { spacing: 12; width: parent.width
                Text { text: "Keyboard"; color: Theme.fg; font.pixelSize: 17; font.bold: true }
                Skeleton { width: parent.width; lines: [0.4, 0.65]; loading: backend.busy
                    Text { text: backend.info; color: Theme.fg; font.pixelSize: 15 } }
                MorphButton { id: conn; text: "Connect / refresh"; width: 280; progress: backend.progress; enabled: !backend.busy
                    onClicked: { begin(); backend.connect() }
                    Connections { target: backend; function onConnectFinished(ok, text) { conn.finish(ok ? "Connected" : "Not found", ok) } } }
            } }
        Text { text: ["Keymap", "Lighting", "Macros", "Advanced keys"][p.tab] + " page: not ported yet in this preview."; color: Theme.dim; font.pixelSize: 14 }
    }
}
