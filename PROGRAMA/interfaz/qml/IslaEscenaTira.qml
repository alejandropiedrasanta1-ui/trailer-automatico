// (25-dic, estilo «Isla») LA PELÍCULA: las tomas de la línea, en orden y a su medida. La que se está poniendo baja de la foto a su sitio; las que
// faltan esperan apagadas; ya puestas todas, la que se ve se levanta un poco. Doce a la vista: la tira corre sola con la que toca.
import QtQuick

Item {
    id: r
    property real k: 1
    property var l: []                   // la imagen de cada toma
    property var clips: []               // {a, b}: cuánto dura
    property int van: 0                  // cuántas puestas
    property int ve: -1                  // la que se ve arriba (-1: ninguna)
    property bool quieta: false
    readonly property int n: 12
    width: 756 * k; height: 62 * k
    readonly property int cerca: ve >= 0 ? ve : van
    // de cuánto en cuánto corre: por grupos de cuatro, para que no se mueva con cada una
    readonly property int desde: Math.max(0, Math.min(Math.max(0, l.length - n), Math.floor((cerca - 4) / 4) * 4))
    // (los anchos, según lo que dura cada toma, y siempre de lado a lado)
    readonly property var anchos: {
        var w = [], s = 0, j, c, m = Math.min(n, l.length - desde), libre = 756 - 5 * (m - 1)
        for (j = 0; j < m; j++) { c = clips[desde + j]; w.push(c ? Math.max(1.1, Math.min(3.4, 0.7 + (c.b - c.a) * 0.55)) : 1.6); s += w[j] }
        for (j = 0; j < m; j++) w[j] = Math.min(132, libre * w[j] / s)
        return w
    }
    function _x(j) { var x = 0, q; for (q = 0; q < j; q++) x += (anchos[q] || 0) + 5; return x }
    Repeater {
        model: r.n
        IslaFoto {
            required property int index
            readonly property int j: r.desde + index
            readonly property bool puesta: j < r.van
            property real baja: puesta || r.quieta ? 1 : 0
            Behavior on baja { enabled: !r.quieta; NumberAnimation { duration: 460; easing.type: Easing.OutCubic } }
            visible: index < r.anchos.length; x: r._x(index) * r.k; width: (r.anchos[index] || 0) * r.k; height: r.height
            y: (puesta ? -30 * (1 - baja) : 0) * r.k - (j === r.ve ? 9 * r.k : 0)
            Behavior on y { enabled: !r.quieta && puesta && baja >= 1; NumberAnimation { duration: 260; easing.type: Easing.OutCubic } }
            radio: 12 * r.k; lado: 220; viva: false; funde: 0; fuente: visible && r.l[j] ? String(r.l[j]) : ""
            oscuro: !puesta ? 0.66 : r.ve < 0 || j === r.ve ? 0 : 0.34
            Behavior on oscuro { enabled: !r.quieta; NumberAnimation { duration: 260 } }
        }
    }
}