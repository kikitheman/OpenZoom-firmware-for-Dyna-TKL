import QtQuick

// Add a program by its file name, or take the one that is in front three seconds from now.
Row {
    id: r
    property string hint: "program, e.g. code.exe"
    property bool waiting: false
    signal add(string exe)
    spacing: 8
    function go() { if (f.text.trim() !== "") { r.add(f.text); f.text = "" } }
    Connections { target: services; function onDetectedChanged(exe) { if (r.waiting) { r.waiting = false; if (exe) f.text = exe } } }
    Entry { id: f; objectName: "exe"; width: Math.max(120, r.width - ad.width - (dt.visible ? dt.width + 8 : 0) - 8); placeholderText: r.hint; onAccepted: r.go() }
    Btn { id: ad; objectName: "addExe"; text: "Add"; enabled: f.text.trim() !== ""; onClicked: r.go() }
    Btn { id: dt; objectName: "detect"; text: r.waiting ? "Click on it now" : "Detect"; busy: r.waiting; visible: backend.isWindows; onClicked: { r.waiting = true; services.detectProgram() }
        Tip { on: dt.hovered; text: "Then click on the program's window within three seconds" } }
}
