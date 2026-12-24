import QtQuick

Page {
    id: p
    objectName: "speedPage"
    title: "Speed"
    lead: "How often the keyboard reports, and how it reads a key press."
    need: "settings"
    property var st: kbd.toolState()
    Connections { target: kbd; function onToolChanged() { p.st = kbd.toolState() } }
    Section { title: "Reports per second"; note: "Only on the USB cable. A new value counts after you plug the cable in again."; line: false; visible: !p.st.ok || !!p.st.rateOk
        SetRow { text: "Polling rate"; Segmented { objectName: "rate"; enabled: !!p.st.ok; model: kbd.usbRates; current: model.indexOf(p.st.rate); onPicked: (i) => kbd.toolEdit("rate", model[i]) } } }
    Section { title: "Debounce"; note: "Ignores the short flutter of a switch's contact."; visible: !p.st.ok || !!p.st.rateOk
        SetRow { text: "Way"; sub: ({None: "Nothing is filtered: fastest, but a worn switch types double.", Eager: "The press goes out at once, then the key is ignored for the time below.", Deferred: "The key has to be still for the time below first."})[p.st.mode] || ""
            Segmented { objectName: "debounce"; enabled: !!p.st.ok; model: kbd.debounceModes; current: model.indexOf(p.st.mode); onPicked: (i) => kbd.toolEdit("mode", model[i]) } }
        SetRow { text: "Time"; SpinField { enabled: !!p.st.ok; from: 0; to: 255; value: p.st.ms || 0; onEdited: (v) => kbd.toolEdit("ms", v) } Txt { width: 26; anchors.verticalCenter: parent.verticalCenter; text: "ms"; color: Theme.dim } } }
    Say { visible: !!p.st.ok && !p.st.rateOk; text: "This board reads its keys by magnet: polling rate and debounce are fixed." }
}
