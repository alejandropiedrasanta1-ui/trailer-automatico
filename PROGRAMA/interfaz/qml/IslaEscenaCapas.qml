// (25-dic, estilo «Isla») LAS CAPAS DEL VIDEO: sobre la canción se apilan las tomas, los sonidos y las transiciones, cada cosa en su segundo de verdad; al
// final la aguja lo recorre entero. (datosArmado.lineas[actual]: clips, onda.n, encima.sfx/voces/trans; de uno largo, un trozo cada vez)
import QtQuick

IslaEscena {
    id: c
    property var l: null                         // (la de cuando llegó: los datos cambian a cada rato y rehacían todas sus piezas)
    property int vez: 0
    readonly property real dura: 9000
    property real t: 0
    property real aguja: 0
    readonly property real largo: l ? Math.max(1, l.dur) : 60
    readonly property real tramo: Math.min(largo, 75)
    readonly property real a0: { var n = Math.max(1, Math.floor(largo / tramo)); return tramo >= largo ? 0 : (vez * 3 % n) * tramo }
    readonly property var clips: ((l && l.clips) || []).filter(function (q) { return q.b > c.a0 && q.a < c.a0 + c.tramo }).slice(0, 44)
    readonly property var en: l && l.encima ? l.encima : ({})
    readonly property var suenan: (en.sfx || []).concat((en.voces || []).map(function (q) { return { a: q.a, b: q.b, v: true } })).filter(function (q) { return q.b > c.a0 && q.a < c.a0 + c.tramo }).slice(0, 26)
    readonly property var pasos: (en.trans || []).filter(function (q) { return q[0] >= c.a0 && q[0] <= c.a0 + c.tramo }).slice(0, 14)
    readonly property var onda: { var v = l && l.onda && l.onda.n ? l.onda.n : [], r = [], j, q, a, b, x; if (!v.length) return r
        for (j = 0; j < 62; j++) { a = Math.floor((a0 + tramo * j / 62) / largo * v.length); b = Math.max(a + 1, Math.floor((a0 + tramo * (j + 1) / 62) / largo * v.length)); x = 0; for (q = a; q < b && q < v.length; q++) x = Math.max(x, v[q]); r.push(x) } return r }
    function px(s) { return 34 + 736 * (s - a0) / tramo }
    Component.onCompleted: { if (p) { vez = p.vuelta; l = p.lineaDato } if (quieta) { t = 1; aguja = 0.5 } else arma.start() }
    SequentialAnimation { id: arma; paused: running && !c.vivo; NumberAnimation { target: c; property: "t"; from: 0; to: 1; duration: 4300 } PauseAnimation { duration: 250 } NumberAnimation { target: c; property: "aguja"; from: 0; to: 1; duration: 4200; easing.type: Easing.InOutSine } }
    component Capa: Item { property real de: 0; readonly property real f: c.sale(c.t, de, de + 0.26); width: c.width; opacity: Math.min(1, f * 1.6); visible: f > 0 }
    // la canción
    Capa { de: 0; y: 384 * c.k
        Repeater { model: c.onda
            Rectangle { required property real modelData; required property int index; width: Math.max(1.6, 5 * c.k); radius: width / 2; antialiasing: true; color: "white"; opacity: index / 61 <= c.aguja && c.aguja > 0 ? 1 : 0.42; height: Math.max(width, 142 * modelData * c.k * c.sale(c.t, 0.004 * index, 0.004 * index + 0.2)); x: (34 + index * 11.98) * c.k; y: -height / 2 } } }
    // las tomas
    Capa { de: 0.22; y: (184 + 34 * (1 - f)) * c.k
        Repeater { model: c.clips
            Rectangle { required property var modelData; readonly property real x1: Math.max(34, c.px(modelData.a)); readonly property real x2: Math.min(770, c.px(modelData.b)); readonly property bool ahora: c.aguja > 0 && c.aguja * 736 + 34 >= x1 && c.aguja * 736 + 34 < x2
                x: (x1 + 1.5) * c.k; width: Math.max(2, (x2 - x1 - 3) * c.k); height: 104 * c.k; radius: Math.min(width / 2, 12 * c.k); antialiasing: true; color: ahora ? "white" : modelData.f ? "#3A3A3F" : "transparent"; border { width: Math.max(1.2, 2 * c.k); color: "white" } } } }
    // los sonidos y lo que se dice
    Capa { de: 0.46; y: (112 + 30 * (1 - f)) * c.k
        Repeater { model: c.suenan
            Rectangle { required property var modelData; readonly property real x1: Math.max(34, c.px(modelData.a)); readonly property real x2: Math.min(770, c.px(modelData.b)); readonly property bool ahora: c.aguja > 0 && c.aguja * 736 + 34 >= x1 && c.aguja * 736 + 34 < x2 + 6
                x: x1 * c.k; y: (modelData.v ? 26 : 0) * c.k; width: Math.max(17 * c.k, (x2 - x1) * c.k); height: 17 * c.k; radius: height / 2; antialiasing: true; color: "white"; opacity: ahora ? 1 : 0.5 } } }
    // las transiciones
    Capa { de: 0.68; y: (62 + 26 * (1 - f)) * c.k
        Repeater { model: c.pasos
            Item { required property var modelData; x: c.px(modelData[0]) * c.k; readonly property bool ya: c.aguja > 0 && c.aguja * 736 + 34 >= c.px(modelData[0])
                Rectangle { width: 17 * c.k; height: width; rotation: 45; x: -width / 2; y: x; antialiasing: true; radius: 3 * c.k; color: ya ? "white" : "transparent"; border { width: Math.max(1.2, 2 * c.k); color: "white" } }
                Rectangle { width: Math.max(1, 1.4 * c.k); height: 104 * c.k; x: -width / 2; y: 16 * c.k; color: "white"; opacity: 0.25 } } } }
    // la aguja
    Rectangle { visible: c.aguja > 0; x: (34 + 736 * c.aguja) * c.k - width / 2; y: 36 * c.k; width: Math.max(2, 3.4 * c.k); height: 424 * c.k; radius: width / 2; antialiasing: true; color: "white"; opacity: Math.min(1, c.aguja * 16) }
}
