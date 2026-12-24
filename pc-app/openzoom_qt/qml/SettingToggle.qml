import QtQuick

// A row with a switch.
SetRow {
    id: t
    property bool checked: false
    signal toggled(bool value)
    Toggle { checked: t.checked; label: t.text; onToggled: (v) => t.toggled(v) }
}
