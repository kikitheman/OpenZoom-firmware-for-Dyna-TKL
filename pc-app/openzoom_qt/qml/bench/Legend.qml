import QtQuick

// The print on a key. A new one comes up from below while the old one leaves; asked for a third in between, it goes straight there.
Item {
    id: l
    property string text: ""
    property color ink: Ui.capInk
    property int big: 16
    property int small: 11
    property bool strong: false
    property string now: text
    readonly property string arrow: ({"→": "right", "←": "left", "↑": "up", "↓": "down"})[now] || ""
    onTextChanged: if (Ui.moves) { swap.restart() } else now = text
    SequentialAnimation { id: swap
        ParallelAnimation { NumberAnimation { target: body; property: "opacity"; to: 0; duration: 70 } NumberAnimation { target: body; property: "y"; to: -3; duration: 70 } }
        ScriptAction { script: { l.now = l.text; body.y = 5 } }
        ParallelAnimation { NumberAnimation { target: body; property: "opacity"; to: 1; duration: 140 } NumberAnimation { target: body; property: "y"; to: 0; duration: 180; easing.type: Easing.OutCubic } } }
    Item { id: body; width: parent.width; height: parent.height
        Text { visible: l.arrow === ""; width: parent.width; y: l.now.length > 1 ? Math.round(l.small * 0.22) : -Math.round(l.big * 0.1); text: l.now; textFormat: Text.PlainText; wrapMode: Text.WordWrap; maximumLineCount: 2; elide: Text.ElideRight; lineHeight: 0.92
            color: l.ink; font.family: l.now.length > 1 ? Ui.narrow : Ui.family; font.pixelSize: l.now.length > 1 ? l.small : l.big; fontSizeMode: Text.HorizontalFit; minimumPixelSize: 8; font.weight: l.strong ? Font.DemiBold : Font.Medium }
        Ic { visible: l.arrow !== ""; name: l.arrow || "up"; s: Math.round(l.big * 0.85); c: l.ink; y: 1 } }
}
