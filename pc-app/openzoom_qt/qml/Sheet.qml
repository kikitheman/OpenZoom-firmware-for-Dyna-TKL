import QtQuick

// Glass: a see-through sheet with a bright edge; the light falls on it from above.
Rectangle {
    id: s
    property Item around: null             // lies behind this item and a little past it
    visible: Theme.glass
    x: around ? around.x - 16 : 0; y: around ? around.y - 8 : 0; width: around ? around.width + 32 : 0; height: around ? around.height + 16 : 0
    radius: Theme.rCard
    color: Theme.card
    border.width: 1
    border.color: Theme.edge
    Rectangle { x: s.radius; width: parent.width - 2 * s.radius; height: 1
        gradient: Gradient { orientation: Gradient.Horizontal
            GradientStop { position: 0; color: Theme.a(Theme.shine, 0) }
            GradientStop { position: 0.3; color: Theme.shine }
            GradientStop { position: 1; color: Theme.a(Theme.shine, 0) } } }
}
