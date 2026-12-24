import QtQuick

// How often the keyboard reports, and how it reads a key press.
Pad {
    id: p
    small: true
    need: "settings"
    titled: "Speed"
    lead: st.ok && !st.rateOk ? "This board reads its keys by magnet: reports and debounce are fixed." : "How often the keyboard reports, and how it reads a key press."
    property var st: kbd.toolState()
    Connections { target: kbd; function onToolChanged() { p.st = kbd.toolState() } }
    readonly property bool can: !!p.st.ok && !!p.st.rateOk
    Two { visible: !p.st.ok || !!p.st.rateOk
        a: Group { title: "Reports per second"; note: "Only on the USB cable. A new value counts after you plug the cable in again."
            Tabs { objectName: "rate"; label: "Reports per second"; enabled: p.can; opacity: enabled ? 1 : 0.42; model: kbd.usbRates.map(String); gap: 26; px: Ui.head; current: kbd.usbRates.indexOf(p.st.rate); onPicked: (i) => kbd.toolEdit("rate", kbd.usbRates[i]) } }
        b: Group { title: "Debounce"; note: "Ignores the short flutter of a switch's contact."
            Tabs { objectName: "debounce"; label: "Debounce"; enabled: p.can; opacity: enabled ? 1 : 0.42; model: kbd.debounceModes; gap: 26; current: kbd.debounceModes.indexOf(p.st.mode); onPicked: (i) => kbd.toolEdit("mode", kbd.debounceModes[i]) }
            Note { topPadding: 10; bottomPadding: 10; text: ({None: "Nothing is filtered: fastest, but a worn switch types double.", Eager: "The press goes out at once, then the key is ignored for the time below.", Deferred: "The key has to be still for the time below first."})[p.st.mode] || " " }
            Line { text: "Time"; Num { label: "Time"; enabled: p.can; from: 0; to: 255; unit: "ms"; value: p.st.ms || 0; onEdited: (v) => kbd.toolEdit("ms", v) } } } }
}
