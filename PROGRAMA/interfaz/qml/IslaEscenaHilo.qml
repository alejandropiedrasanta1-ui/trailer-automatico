// (25-dic, estilo «Isla») EL PLAN: ocho tomas del evento esperan apagadas y un hilo blanco las cose en orden, una tras otra; al pasar por cada una, se
// enciende. Es lo que hace el programa mientras piensa el video. Cada vez, con otras.
import QtQuick
import QtQuick.Shapes

IslaEscena {
    id: h
    readonly property var fotos: p ? (p.lineaFotos.length > 7 ? p.lineaFotos : p.delEvento) : []
    readonly property real dura: 9200
    readonly property int m: Math.min(8, fotos.length)
    readonly property int desde: p ? p.vuelta * 8 : 0
    property real va: 0                          // de 0 a m-1: por cuál va el hilo
    // [centro x, centro y, ancho, alto]
    readonly property var sitios: [[92, 128, 136, 92], [196, 330, 152, 208], [318, 132, 132, 176], [420, 356, 176, 116], [498, 176, 150, 100], [600, 346, 128, 172], [668, 128, 164, 112], [738, 300, 96, 128]]
    readonly property string camino: { var s = "", j, a, b, c, d; for (j = 0; j < m; j++) { a = sitios[j]; if (!j) { s = "M" + a[0] + " " + a[1]; continue } b = sitios[j - 1]; c = sitios[Math.max(0, j - 2)]; d = sitios[Math.min(m - 1, j + 1)]
            s += " C" + (b[0] + (a[0] - c[0]) / 6) + " " + (b[1] + (a[1] - c[1]) / 6) + " " + (a[0] - (d[0] - b[0]) / 6) + " " + (a[1] - (d[1] - b[1]) / 6) + " " + a[0] + " " + a[1] } return s }
    // cuánto mide el hilo hasta cada una (a trozos): para que llegue a cada toma cuando toca
    readonly property var largos: { var r = [0], j, q, a, b, c, d, x, y, u, X, Y, t = 0, B = function (p0, p1, p2, p3, z) { var w = 1 - z; return w * w * w * p0 + 3 * w * w * z * p1 + 3 * w * z * z * p2 + z * z * z * p3 }
        for (j = 1; j < m; j++) { a = sitios[j]; b = sitios[j - 1]; c = sitios[Math.max(0, j - 2)]; d = sitios[Math.min(m - 1, j + 1)]; x = b[0]; y = b[1]
            for (q = 1; q <= 16; q++) { u = q / 16; X = B(b[0], b[0] + (a[0] - c[0]) / 6, a[0] - (d[0] - b[0]) / 6, a[0], u); Y = B(b[1], b[1] + (a[1] - c[1]) / 6, a[1] - (d[1] - b[1]) / 6, a[1], u); t += Math.hypot(X - x, Y - y); x = X; y = Y } r.push(t) } return r }
    readonly property real llega: { var j = Math.min(m - 1, Math.floor(va)), a = largos[j] || 0, b = largos[Math.min(m - 1, j + 1)] || 0; return a + (b - a) * (va - j) }
    Component.onCompleted: if (quieta) va = m - 1
    SequentialAnimation { running: h.vivo && !h.quieta && h.m > 2; PauseAnimation { duration: 700 } NumberAnimation { target: h; property: "va"; from: 0; to: Math.max(1, h.m - 1); duration: 6400; easing.type: Easing.InOutSine } }
    Repeater {
        model: h.m
        IslaEscenaMini {
            required property int index
            readonly property var s: h.sitios[index]
            readonly property bool ya: h.va >= index - 0.06 && (index > 0 || h.va > 0)
            property real f: ya ? 1 : 0; Behavior on f { enabled: !h.quieta; NumberAnimation { duration: 520; easing.type: Easing.OutQuint } }
            property real nace: h.quieta ? 1 : 0; Component.onCompleted: nace = 1; Behavior on nace { NumberAnimation { duration: 700 + 90 * index; easing.type: Easing.OutQuint } }
            fuente: index < h.carga ? String(h.fotos[(h.desde + index) % h.fotos.length] || "") : ""; lado: 320; radio: 24 * h.k; oscuro: 0.74 * (1 - f); gris: 1 - f; filo: 0.9 * f; grosor: 2.4 * h.k
            width: s[2] * h.k; height: s[3] * h.k; x: s[0] * h.k - width / 2; y: s[1] * h.k - height / 2 + 22 * h.k * (1 - nace); opacity: nace; scale: 0.94 + 0.06 * f
        }
    }
    Shape {
        z: 5; width: 804; height: 484; scale: h.k; transformOrigin: Item.TopLeft; preferredRendererType: Shape.CurveRenderer; visible: h.va > 0
        ShapePath { strokeColor: "white"; strokeWidth: Math.max(2.4, 1.6 / h.k); fillColor: "transparent"; capStyle: ShapePath.RoundCap; joinStyle: ShapePath.RoundJoin; strokeStyle: ShapePath.DashLine
            dashPattern: [Math.max(0.01, h.llega / strokeWidth), 4000]
            PathSvg { path: h.camino } }
    }
    Repeater { model: h.m
        Rectangle { required property int index; readonly property bool ya: h.va >= index - 0.06 && (index > 0 || h.va > 0); z: 6; width: 15 * h.k; height: width; radius: width / 2; antialiasing: true; color: "white"; x: h.sitios[index][0] * h.k - width / 2; y: h.sitios[index][1] * h.k - height / 2; scale: ya ? 1 : 0; Behavior on scale { enabled: !h.quieta; NumberAnimation { duration: 420; easing.type: Easing.OutQuint } } } }
}
