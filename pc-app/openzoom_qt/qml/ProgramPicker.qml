import QtQuick

// Add a program by its file name, or take the one that is in front three seconds from now.
Row {
    id: r
    property string placeholder: "program file, e.g. code.exe"
    property bool waiting: false
    signal add(string exe)
    spacing: 8
    function go() { if (f.text.trim() !== "") { r.add(f.text); f.text = "" } }
    Connections { target: services; function onDetectedChanged(exe) { if (r.waiting) { r.waiting = false; if (exe) f.text = exe } } }
    Field { id: f; objectName: "exe"; width: 210; placeholder: r.placeholder; onAccepted: r.go() }
    MorphButton { text: "Add"; onClicked: r.go() }
    MorphButton { text: r.waiting ? "Go to the program..." : "Detect"; visible: backend.isWindows; onClicked: { r.waiting = true; services.detectProgram() } }
}
