import QtQuick

// The light of the keys for one opening of the case: a sheet of colour that is moved, never drawn anew. x0, y0: where the opening lies
// in the field, in key widths; ms: the clock of the board. The effects follow the keyboard's own sums (QMK, rgb_matrix_kb.inc);
// "Reactive" shows made-up key presses and the two audio effects a made-up beat (or the real sound while the app follows it): the page
// says so. Without that the drawing would be dark and tell nothing.
Item {
    id: q
    property real u: 50
    property real x0: 0
    property real y0: 0
    property real ms: 0
    property var light: ({})
    property bool still: false                  // nothing moves: then no effect may stand in its dark moment
    property var hits: []                       // reactive: [{led, at}], the last presses
    property real loud: 0                       // audio: 0..1
    readonly property var mine: { var all = board.lamps; return [7, 9, 11].indexOf(e) < 0 ? [] : all.filter(function (k) { return k.x >= x0 - 0.1 && k.y >= y0 - 0.1 && k.y < y0 + height / u - 0.1 && k.x < x0 + span }) }
    property real span: 20                      // how wide the opening is, in keys
    readonly property int e: light.effect || 0
    readonly property real fw: 18.25 * u
    readonly property real fh: 6.25 * u
    readonly property real s: (light.sat || 0) / 255
    readonly property real v: (light.val || 0) / 255
    readonly property real h: (light.hue || 0) / 256
    // the keyboard's clock for moving colours: 0..1 = once round the colour circle
    readonly property real t: (ms * (Math.floor((light.speed || 0) / 4) + 2) / 65536) % 1
    readonly property bool waves: e === 4 || e === 6
    clip: true
    function hues(from) { return Qt.hsva((((from) % 1) + 1) % 1, s, v, 1) }

    // one colour everywhere: solid, breathing, cycle all
    Rectangle { visible: q.e === 1 || q.e === 2 || q.e === 3 || q.e === 10 || (q.e === 12 && !q.light.picture); anchors.fill: parent
        color: q.e === 3 ? q.hues(q.t) : q.hues(q.h)
        opacity: q.e === 2 && !q.still ? Math.sin(q.t * Math.PI) : q.e === 10 ? q.loud : 1 }

    // colours that run from side to side: two times round, one round is 256 steps of 224 across the board
    component Run: Rectangle {
        property real turn: 0
        readonly property real round: q.fw * 256 / 224
        width: round * 3; height: q.fh
        gradient: Gradient { orientation: Gradient.Horizontal
            GradientStop { position: 0; color: q.hues(0) } GradientStop { position: 1 / 18; color: q.hues(1 / 6) } GradientStop { position: 2 / 18; color: q.hues(2 / 6) } GradientStop { position: 3 / 18; color: q.hues(3 / 6) } GradientStop { position: 4 / 18; color: q.hues(4 / 6) } GradientStop { position: 5 / 18; color: q.hues(5 / 6) }
            GradientStop { position: 6 / 18; color: q.hues(0) } GradientStop { position: 7 / 18; color: q.hues(1 / 6) } GradientStop { position: 8 / 18; color: q.hues(2 / 6) } GradientStop { position: 9 / 18; color: q.hues(3 / 6) } GradientStop { position: 10 / 18; color: q.hues(4 / 6) } GradientStop { position: 11 / 18; color: q.hues(5 / 6) }
            GradientStop { position: 12 / 18; color: q.hues(0) } GradientStop { position: 13 / 18; color: q.hues(1 / 6) } GradientStop { position: 14 / 18; color: q.hues(2 / 6) } GradientStop { position: 15 / 18; color: q.hues(3 / 6) } GradientStop { position: 16 / 18; color: q.hues(4 / 6) } GradientStop { position: 17 / 18; color: q.hues(5 / 6) }
            GradientStop { position: 1; color: q.hues(0) } } }
    Run { visible: q.e === 4; x: -q.x0 * q.u + (q.t - 1) * round; y: -q.y0 * q.u }
    // the arrow: the same, slanted up in the upper half and down in the lower one
    Repeater { model: q.e === 6 ? 2 : 0
        Item { id: half; readonly property real mid: q.fh / 2 - q.y0 * q.u; y: index ? Math.max(0, mid) : 0; width: q.width; height: index ? q.height - y : Math.max(0, Math.min(q.height, mid)); clip: true
            Run { id: arm; readonly property real slope: (32 / 224 * q.fw) / (q.fh / 2) * (index ? 1 : -1)
                y: half.mid - half.y - q.fh / 2; x: -q.x0 * q.u + ((q.t - q.h + 2) % 1 - 1) * round
                transform: Matrix4x4 { matrix: Qt.matrix4x4(1, -arm.slope, 0, arm.slope * q.fh / 2, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1) } } } }
    // up and down: 64 of the 256 steps are seen at a time
    Item { visible: q.e === 5; x: 0; y: -q.y0 * q.u + (q.t - 1) * q.fh * 4; width: q.width
        Rectangle { width: parent.width; height: q.fh * 8
            gradient: Gradient {
                GradientStop { position: 0; color: q.hues(0) } GradientStop { position: 1 / 12; color: q.hues(1 / 6) } GradientStop { position: 2 / 12; color: q.hues(2 / 6) } GradientStop { position: 3 / 12; color: q.hues(3 / 6) } GradientStop { position: 4 / 12; color: q.hues(4 / 6) } GradientStop { position: 5 / 12; color: q.hues(5 / 6) }
                GradientStop { position: 6 / 12; color: q.hues(0) } GradientStop { position: 7 / 12; color: q.hues(1 / 6) } GradientStop { position: 8 / 12; color: q.hues(2 / 6) } GradientStop { position: 9 / 12; color: q.hues(3 / 6) } GradientStop { position: 10 / 12; color: q.hues(4 / 6) } GradientStop { position: 11 / 12; color: q.hues(5 / 6) }
                GradientStop { position: 1; color: q.hues(0) } } } }
    // a colour of its own for every key, or the picture of the theme
    // (a moving theme: two pictures at a time, the next one fades in as on the keyboard, together always as strong as one)
    component Pic: Image { property int n: 0
        visible: opacity > 0; source: q.e === 8 || q.e === 12 ? q.light.picture || "" : ""; smooth: true; x: -q.x0 * q.u; width: q.fw; height: q.fh * pics.count; y: -q.y0 * q.u - n * q.fh }
    Item { id: pics; visible: q.e === 8 || q.e === 12; anchors.fill: parent
        readonly property int count: Math.max(1, Math.round(now.sourceSize.height / 25))
        readonly property real at: count > 1 && q.light.loop > 0 ? q.ms % q.light.loop / q.light.loop * count : 0
        readonly property real next: at - Math.floor(at)
        readonly property real all: q.v * q.opacity
        Pic { id: now; n: Math.floor(pics.at); opacity: q.v * (1 - pics.next) / Math.max(0.01, 1 - pics.all * pics.next) }
        Pic { n: (now.n + 1) % pics.count; opacity: q.v * pics.next } }
    // what is different for every key: one small picture, four points to a key, drawn large. So the light runs softly from key to key.
    function hash(a, b) { var h = (a * 73 + b * 151 + 0x3d) & 255; h ^= h >> 4; h = (h * 167 + 13) & 255; return h ^ (h >> 3) }
    function snow(k) { var c = k.lx >> 3, n = Math.floor(ms * ((light.speed || 0) + 32) / 1024) + c * 97, ph = n & 255
        if (hash(c, (n >> 8) & 255) >= 150) return 0
        var d = Math.abs(k.ly - ((ph * 80) >> 8)); return d < 8 ? (255 - ph) / 255 * (1 - d / 8) : 0 }
    function hit(k) { var best = 0; for (var i = 0; i < hits.length; i++) if (hits[i].led === k.led) best = Math.max(best, 1 - (ms - hits[i].at) * ((light.speed || 0) + 2) / 65280); return best }
    function bar(k) { return k.ly >= 80 || (80 - k.ly) * 3 < loud * (160 + (hash(k.lx >> 4, 5) & 0x5f)) ? 1 : 0 }
    Item { visible: q.mine.length > 0; x: -q.x0 * q.u; y: -q.y0 * q.u; width: 73; height: 25; transformOrigin: Item.TopLeft; scale: q.u / 4
        layer.enabled: true; layer.smooth: true; layer.textureSize: Qt.size(73, 25)
        Repeater { model: q.mine
            Rectangle { readonly property real on: q.e === 9 ? q.snow(modelData) : q.e === 7 ? q.hit(modelData) : q.bar(modelData)
                visible: on > 0; opacity: on; x: Math.round(modelData.x * 4); y: Math.round(modelData.y * 4); width: Math.round(modelData.w * 4); height: Math.round(modelData.h * 4)
                color: q.hues(q.e === 11 ? q.h + (modelData.lx >> 4) * 14 / 256 : q.h) } } }
}
