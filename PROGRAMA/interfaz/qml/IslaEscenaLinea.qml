// (25-dic, estilo «Isla») SE ARMA LA LÍNEA: doce tomas del video esperan en un mosaico y, a cada golpe de su canción, una salta a su sitio en la línea, a su
// medida. Puestas, la aguja las recorre y arriba se ve la que toca. Nunca van más que las que DaVinci lleva puestas. Cada vez, las doce siguientes.
// (datosArmado: fotos[actual], lineas[actual].clips y .bpm, puestos)
import QtQuick

IslaEscena {
    id: e
    readonly property var l: p ? p.lineaFotos : []
    readonly property var clips: p ? p.lineaClips : []
    readonly property int van: p ? p.lineaVan : 0
    readonly property real dura: 1500 + m * golpe + 5600
    readonly property int n: 12
    property int desde: 0                        // la primera de estas doce
    readonly property int m: Math.min(n, Math.max(0, l.length - desde))
    readonly property int golpe: { var b = p ? p.lineaBpm : 0; if (!(b > 20)) return 520; b = 60000 / b; while (b < 420) b *= 2; while (b > 760) b /= 2; return Math.round(b) }
    property int puestas: 0
    property real aguja: 0
    readonly property bool pasa: puestas >= m && m > 0
    readonly property var orden: [5, 2, 8, 0, 10, 7, 3, 9, 4, 1, 11, 6]       // su sitio en el mosaico
    Component.onCompleted: { var t = p ? p.vuelta : 0, k = Math.max(1, Math.ceil(l.length / n)), q = pone() ? Math.floor(Math.max(0, van - 1) / n) : t % k; desde = Math.max(0, Math.min(Math.max(0, l.length - n), q * n)); llega.start(); if (quieta) { puestas = m; aguja = 0.4 } }
    function pone() { return van > 0 && van < l.length }                      // DaVinci las está poniendo ahora
    property real t: 0
    NumberAnimation { id: llega; target: e; property: "t"; from: e.quieta ? 1 : 0; to: 1; duration: 1100; paused: running && !e.vivo }
    Timer { interval: e.golpe; repeat: true; running: e.vivo && !e.quieta && e.t >= 1 && e.puestas < e.m; onTriggered: if (e.desde + e.puestas < e.van) e.puestas++ }
    onPasaChanged: if (pasa && !quieta) corre.start()
    // (31-dic, mejora 3308; VISTO: el mosaico quieto once segundos, mientras DaVinci no ponía ninguna) si le toca esperar, una luz lo cruza de esquina a esquina
    readonly property bool espera: vivo && !quieta && t >= 1 && puestas < m && desde + puestas >= van && (typeof pulido === "undefined" || pulido.m3308 !== false)
    property real aguarda: espera ? 1 : 0; Behavior on aguarda { NumberAnimation { duration: 500 } }
    property real ola: 0
    NumberAnimation on ola { running: e.espera; from: -1.5; to: 7; duration: 2400; loops: Animation.Infinite }
    SequentialAnimation { id: corre; paused: running && !e.vivo; PauseAnimation { duration: 700 } NumberAnimation { target: e; property: "aguja"; from: 0; to: 1; duration: 4600 } }
    // ---- los anchos en la línea, según lo que dura cada una
    readonly property var sitios: {
        var w = [], s = 0, j, c, r = [], x = 24, libre = 756 - 6 * (m - 1)
        for (j = 0; j < m; j++) { c = clips[desde + j]; w.push(c ? Math.max(1.0, Math.min(3.2, 0.7 + (c.b - c.a) * 0.5)) : 1.6); s += w[j] }
        for (j = 0; j < m; j++) { c = Math.min(150, libre * w[j] / s); r.push([x, c]); x += c + 6 }
        return r
    }
    readonly property int bajo: { var j, x = xa; for (j = m - 1; j > 0; j--) if (sitios[j] && x >= sitios[j][0] - 3) return j; return 0 }
    readonly property real xa: { var z = sitios[m - 1] || [24, 0]; return 24 + (z[0] + z[1] - 24) * aguja }
    // ---- la que toca, arriba
    IslaEscenaFoto { x: 176 * e.k; y: 34 * e.k; width: 452 * e.k; height: 292 * e.k; radio: 46 * e.k; fuente: e.pasa ? String(e.l[e.desde + e.bajo] || "") : ""; funde: 0; lado: 640; base: "black"; opacity: e.pasa && e.lista ? 1 : 0; visible: opacity > 0.01; Behavior on opacity { NumberAnimation { duration: 420 } } }
    readonly property bool lista: l.length > 0
    Repeater {
        model: e.m
        IslaEscenaMini {
            id: q
            required property int index
            readonly property bool va: index < e.puestas
            readonly property var s: e.sitios[index] || [0, 10]
            readonly property int o: e.orden[index]
            property real f: va ? 1 : 0; Behavior on f { enabled: !e.quieta; NumberAnimation { duration: 640; easing.type: Easing.InOutCubic } }
            readonly property real nace: e.sale(e.t, 0.045 * o, 0.045 * o + 0.5)
            readonly property bool es: e.pasa && e.aguja > 0 && index === e.bajo
            fuente: o < e.carga ? String(e.l[e.desde + index] || "") : ""; lado: 300; radio: e.mez(22, 13, f) * e.k; ve: e.desde + index < e.van || !e.pone() ? 1 : 0.16; filo: ve < 1 ? 0.4 * (1 - f) : 0; grosor: 2 * e.k
            width: e.mez(150, s[1], f) * e.k; height: e.mez(90, 66, f) * e.k; z: f > 0.001 && f < 0.999 ? 5 : 0
            x: e.mez(81 + (o % 4) * 164, s[0], f) * e.k; y: (e.mez(32 + Math.floor(o / 4) * 104 + 26 * (1 - nace), 386, f * f) - alza) * e.k; opacity: Math.min(1, nace * 1.4) * (1 - 0.5 * e.aguarda * (1 - toca))
            readonly property real toca: { var d = o % 4 + Math.floor(o / 4) - e.ola; return e.aguarda > 0 && !va ? Math.exp(-d * d * 0.8) : 0 }
            scale: 1 + 0.07 * toca * e.aguarda
            oscuro: e.pasa && e.aguja > 0 && !es ? 0.5 : 0; Behavior on oscuro { NumberAnimation { duration: 240 } }
            property real alza: es ? 10 : 0; Behavior on alza { NumberAnimation { duration: 240; easing.type: Easing.OutCubic } }
        }
    }
    Rectangle { x: 24 * e.k; y: 462 * e.k; width: 756 * e.k; height: Math.max(1.4, 2 * e.k); color: "#3A3A3F"; opacity: e.sale(e.t, 0.2, 0.8)
        Rectangle { height: parent.height; color: "white"; width: (e.pasa ? e.xa - 24 : 0) * e.k } }
    Rectangle { visible: e.pasa; x: e.xa * e.k - width / 2; y: 366 * e.k; width: Math.max(2, 3.4 * e.k); height: 104 * e.k; radius: width / 2; antialiasing: true; color: "white"; opacity: Math.min(1, e.aguja * 20) }
}
