import QtQuick
import QtQuick.Dialogs

// Auto-correct: the switches in the keyboard, the lists and own words on this PC, and where it rests.
Pad {
    id: p
    property var ac: services.autocorrect
    property var st: ac.state()
    property string said: ""
    property bool good: true
    property string err: ""
    property string keepErr: ""
    Connections { target: p.ac; function onChanged() { p.st = p.ac.state() } function onSaid(text, good) { p.said = text; p.good = good } }
    Component.onCompleted: ac.prepare()
    onVisibleChanged: if (visible) ac.prepare()
    Timer { interval: 5000; running: p.visible && p.st.ok; repeat: true; onTriggered: p.ac.read() }
    FileDialog { id: listDlg; nameFilters: ["Typo lists and word lists (*.dat *.xml *.txt *.csv *.tsv *.dic)", "All files (*)"]; onAccepted: p.ac.addFile(selectedFile.toString()) }
    FileDialog { id: inDlg; nameFilters: ["Words (*.json *.txt *.csv *.tsv)", "All files (*)"]; onAccepted: p.ac.importWords(selectedFile.toString()) }
    FileDialog { id: outDlg; fileMode: FileDialog.SaveFile; defaultSuffix: "json"; nameFilters: ["OpenZoom words (*.json)"]; onAccepted: p.ac.exportWords(selectedFile.toString()) }

    Notice { visible: text !== ""; text: board.link !== "on" ? board.linkSays.text : p.st.note; icon_: board.link !== "on" ? "plug" : "warn"; c: board.link !== "on" ? Ui.ink : Ui.warn }
    Notice { visible: p.said !== ""; text: p.said; icon_: p.good ? "check" : "warn"; c: p.good ? Ui.ink : Ui.warn; Btn { kind: "text"; text: "Close"; onClicked: p.said = "" } }
    Notice { objectName: "acDiffers"; visible: p.st.loading !== "" || (p.st.ok && p.st.differs && !p.st.counting); c: Ui.ink; icon_: "warn"
        text: p.st.loading === "Sending" ? "Sending to the keyboard: " + Math.round(p.st.part * 100) + " %. It stores them only while nobody types." : p.st.loading !== "" ? "Downloading the list..." : p.st.cable ? "The keyboard does not have these words yet." : "The keyboard does not have these words yet. " + reach.why.autocorrect
        Btn { objectName: "acSend"; kind: "main"; text: "Send to the keyboard"; busy: p.st.loading === "Sending"; enabled: p.st.cable && p.st.loading === ""; onClicked: p.ac.send() } }

    Two { share: 0.5
        a: [Group { title: "Auto-correct"; note: "A typo is corrected when its word ends, by the keyboard itself, on every computer. It sees keys, not the screen: after a click with the mouse in the middle of a word it can be wrong."
                LineFlip { objectName: "acOn"; text: "Correct typos"; sub: "Also Fn+A. Backspace right after a correction takes it back."; enabled: p.st.ok; on: p.st.on; onToggled: (v) => p.ac.set("on", v) }
                Note { visible: p.st.on && p.st.entries === 0; bottomPadding: 8; text: "The keyboard has no words yet: add a list or an own word, then send." }
                LineFlip { objectName: "acEnter"; text: "On Enter too"; sub: "Off: a line is sent as you typed it. Enter cannot be taken back."; enabled: p.st.ok; on: p.st.enter; onToggled: (v) => p.ac.set("enter", v) }
                Line { text: "Keyboard layout of the PC"; sub: "The one chosen in Windows. The wrong one gives wrong letters."
                    Drop { objectName: "acLayout"; width: 210; label: "Layout"; model: p.st.layouts; current: p.st.layout; onPicked: (v) => p.ac.setLayout(v) } }
                Line { visible: p.st.ok; text: p.st.count + (p.st.count === 1 ? " typo corrected" : " typos corrected"); sub: "Only the number is kept, never the words"; Btn { text: "Start again"; enabled: p.st.count > 0; onClicked: p.ac.resetCount() } }
                Note { visible: p.st.rests !== ""; topPadding: 8; text: "Resting now: " + p.st.rests + "." } },
            Group { title: "Own words and shortcuts"; note: "These win over the lists. The right side can be a whole sentence: brb, be right back."
                Row { spacing: 8; width: parent.width
                    Entry { id: typo; objectName: "acTypo"; width: 120; placeholderText: "typed"; onAccepted: fix.forceActiveFocus() }
                    Ic { name: "right"; s: 14; c: Ui.dim; anchors.verticalCenter: parent.verticalCenter }
                    Entry { id: fix; objectName: "acFix"; width: parent.width - 120 - 14 - 24 - ao.width; placeholderText: "becomes"; onAccepted: ao.clicked() }
                    Btn { id: ao; objectName: "acAdd"; text: "Add"; enabled: typo.text.trim() !== "" && fix.text.trim() !== ""; onClicked: { p.err = p.ac.addOwn(typo.text, fix.text); if (p.err === "") { typo.text = ""; fix.text = ""; typo.forceActiveFocus() } } } }
                Notice { visible: p.err !== ""; c: Ui.bad; text: p.err }
                Item { width: 1; height: 8 }
                Repeater { model: p.st.own
                    Line { text: modelData.typo + "  \u2192  " + modelData.fix; sub: modelData.bad ? "Not used: " + modelData.bad : ""; Btn { kind: "text"; text: "Remove"; onClicked: p.ac.removeOwn(modelData.typo) } } }
                Row { spacing: 8; topPadding: 10; Btn { text: "Import..."; onClicked: inDlg.open() } Btn { text: "Export..."; enabled: p.st.own.length + p.st.keep.length > 0; onClicked: outDlg.open() } } },
            Group { title: "Words to leave alone"; note: "Never corrected, whatever the lists say."
                Row { spacing: 8; width: parent.width
                    Entry { id: kw; objectName: "acKeep"; width: parent.width - 8 - ak.width; placeholderText: "word"; onAccepted: ak.clicked() }
                    Btn { id: ak; objectName: "acKeepAdd"; text: "Add"; enabled: kw.text.trim() !== ""; onClicked: { p.keepErr = p.ac.addKeep(kw.text); if (p.keepErr === "") kw.text = "" } } }
                Notice { visible: p.keepErr !== ""; c: Ui.bad; text: p.keepErr }
                Flow { width: parent.width; spacing: 6; topPadding: 10; visible: p.st.keep.length > 0
                    Repeater { model: p.st.keep; Chip { text: modelData + "  \u00d7"; onClicked: p.ac.removeKeep(modelData) } } } }]
        b: [Group { title: "Word lists"; note: "Open lists of typos made by others; use one or more together. The app downloads a list from its makers when you add it."
                Line { rule: false; text: "Add a list"; Drop { objectName: "acSource"; width: 230; label: "Add a list"; enabled: p.st.loading === ""; model: p.st.sources; current: "Choose a language"; onPicked: (v) => p.ac.addSource(v) } }
                Line { text: "From a file"; sub: "LibreOffice acor_*.dat, codespell, or text with typo, tab, correction. A Hunspell .dic only protects real words."; Btn { objectName: "acFile"; text: "Open..."; onClicked: listDlg.open() } }
                Repeater { model: p.st.lists
                    LineFlip { text: modelData.name; sub: modelData.text + (modelData.from ? "\n" + modelData.from : ""); on: modelData.on; onToggled: (v) => p.ac.setList(modelData.id, v)
                        Btn { kind: "text"; text: "Remove"; onClicked: p.ac.removeList(modelData.id) } } }
                Note { visible: p.st.lists.length > 0; topPadding: 8; text: "When not all fit, words with many known misspellings, swapped letters and short words go first. That is a guess: nobody publishes how often a typo is made." } },
            Group { visible: p.st.canRest; title: "Where it rests"; note: "While this app runs and is connected. Game mode, steering and SOCD cleaning rest it in the keyboard itself."
                LineFlip { text: "In password fields"; sub: "The app asks Windows only whether it is one. Not every program answers, so do not rely on it."; on: p.st.passwords; onToggled: (v) => p.ac.setPasswords(v) }
                Line { text: "In these programs"; sub: p.st.programs.length ? "" : "None chosen" }
                Flow { width: parent.width; spacing: 6; bottomPadding: 10; visible: p.st.programs.length > 0
                    Repeater { model: p.st.programs; Chip { text: modelData + "  \u00d7"; onClicked: p.ac.removeProgram(modelData) } } }
                PickExe { width: parent.width; onAdd: (exe) => p.ac.addProgram(exe) } },
            Group { title: "In the keyboard"; note: p.st.ok ? p.st.entries + " entries. It never gives them back, and a factory reset erases your own words there. The words on this PC stay." : "Not connected."
                Hold { objectName: "acErase"; text: "Hold to erase the words in the keyboard"; enabled: p.st.ok && p.st.cable && p.st.entries > 0 && p.st.loading === ""; onConfirmed: p.ac.eraseKeyboard() } }] }
}
