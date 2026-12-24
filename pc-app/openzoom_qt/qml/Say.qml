import QtQuick

// A quiet explaining line, as wide as its parent.
Text { width: parent ? parent.width : 300; wrapMode: Text.WordWrap; color: Theme.dim; font.family: Theme.family; font.pixelSize: Theme.fs(13); lineHeight: 1.15 }
