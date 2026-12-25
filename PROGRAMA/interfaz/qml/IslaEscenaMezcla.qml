// (25-dic, estilo «Isla») LA MEZCLA: arriba, las voces en su segundo; abajo, la canción. Donde alguien habla, la canción baja y le hace sitio. La aguja lo
// recorre. (datosArmado.lineas[actual]: onda.n de la canción, encima.voces y .sfx; de uno largo, un trozo cada vez)
import QtQuick

IslaEscena {
    id: e
    property var l: null                         // (la de cuando llegó)
    property int vez: 0
    readonly property real dura: 8800
    readonly property int n: 62
    property real va: 0
    readonly property real largo: l ? Math.max(1, l.dur) : 60
    readonly property real tramo: Math.min(largo, 75)
    readonly property real a0: { var q = Math.max(1, Math.floor(largo / tramo)); return tramo >= largo ? 0 : (vez * 3 % q) * tramo }
    // cada barra: [la canción, ¿habla alguien?, ¿suena algo?]
    readonly property var barras: { var v = l && l.onda && l.onda.n ? l.onda.n : [], en = l && l.encima ? l.encima : ({}), vo = (en.voces || []).length ? en.voces : ((l && l.clips) || []).filter(function (z) { return !!z.v }), so = (en.sfx || []), r = [], j, q, a, b, x, s
        for (j = 0; j < n; j++) { s = a0 + tramo * (j + 0.5) / n; a = Math.floor((a0 + tramo * j / n) / largo * v.length); b = Math.max(a + 1, Math.floor((a0 + tramo * (j + 1) / n) / largo * v.length)); x = v.length ? 0 : 0.5 + 0.2 * Math.sin(j * 1.7)
            for (q = a; q < b && q < v.length; q++) x = Math.max(x, v[q]); r.push([x, vo.some(function (z) { return s >= z.a - 0.6 && s <= z.b + 0.6 }), so.some(function (z) { return s >= z.a - 0.6 && s <= z.b + 0.6 })]) } return r }
    Component.onCompleted: { if (p) { vez = p.vuelta; l = p.lineaDato } if (quieta) va = 1 }
    NumberAnimation on va { running: e.vivo && !e.quieta; from: 0; to: 1; duration: 8000; easing.type: Easing.InOutSine }
    readonly property int hasta: Math.floor(va * (n + 0.99))
    Repeater {
        model: e.n
        Item {
            id: b
            required property int index
            readonly property var q: e.barras[index] || [0, false, false]
            readonly property bool ya: index < e.hasta
            x: (34 + index * 11.98) * e.k
            Rectangle { width: Math.max(1.6, 5.4 * e.k); radius: width / 2; antialiasing: true; color: "white"; opacity: b.ya ? 1 : 0.4; y: 330 * e.k - height / 2
                height: Math.max(width, 170 * b.q[0] * (b.ya && b.q[1] ? 0.3 : 1) * e.k); Behavior on height { enabled: !e.quieta; NumberAnimation { duration: 420; easing.type: Easing.OutCubic } } Behavior on opacity { NumberAnimation { duration: 240 } } }
            Rectangle { visible: b.q[1] || b.q[2]; width: Math.max(1.6, 5.4 * e.k); radius: width / 2; antialiasing: true; color: "white"; opacity: b.ya ? 1 : 0.4; y: 128 * e.k - height / 2
                height: Math.max(width, (b.ya ? (b.q[1] ? 60 + 66 * Math.abs(Math.sin(b.index * 1.9 + 0.6)) : 34 + 24 * Math.abs(Math.sin(b.index * 2.3))) : 0) * e.k); Behavior on height { enabled: !e.quieta; NumberAnimation { duration: 340; easing.type: Easing.OutCubic } } Behavior on opacity { NumberAnimation { duration: 240 } } }
        }
    }
    Rectangle { x: 34 * e.k; y: 128 * e.k - height / 2; width: 736 * e.k; height: Math.max(1, 1.4 * e.k); color: "#3A3A3F"; z: -1 }
    Rectangle { x: (34 + 736 * e.va) * e.k - width / 2; y: 40 * e.k; width: Math.max(2, 3.4 * e.k); height: 404 * e.k; radius: width / 2; antialiasing: true; color: "white"; opacity: Math.min(1, e.va * 16) * (1 - e.tr(e.va, 0.985, 1)) }
}
