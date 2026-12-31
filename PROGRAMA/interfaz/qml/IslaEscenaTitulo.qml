// (25-dic, estilo «Isla») LOS TÍTULOS: el nombre del evento se escribe letra a letra y un hilo lo subraya. (el nombre de verdad)
// (31-dic, mejora 3309) y, cada vez que vuelve, los textos que DaVinci ya puso en el video (IslaTrabajo.cartas), con la toma de ese segundo DENTRO de las
// letras; al final una luz las llena de blanco. Uno largo, en dos renglones. Sin toma, o con la mejora apagada, en blanco desde el principio.
import QtQuick

IslaEscena {
    id: e
    readonly property var cartas: p ? p.cartas || [] : []
    property var carta: null                     // {x: lo que dice, u: su toma}
    readonly property string nombre: carta ? carta.x : ""
    property int seguidas: 1                     // dos por vuelta, si hay dos sin ver
    readonly property real dura: 5200 * seguidas + 900
    property real t: 0
    readonly property bool lista: im.source == "" || im.status === Image.Ready || im.status === Image.Error
    Component.onCompleted: { seguidas = Math.max(1, Math.min(2, cartas.length - (p ? p.vaCarta : 0))); _pon(); if (quieta) t = 1; else _da() }
    onListaChanged: _da()
    onVivoChanged: if (vivo) _da(); else reloj.stop()
    property int hechas: 0
    // primero las que no se han visto; vistas todas, otra vez los textos (el nombre del evento, solo si no hay más)
    function _pon() {
        var c = cartas.length, j = 0
        if (!p || !c) { carta = { x: p ? p.evento : "", u: "" }; return }
        if (p.vaCarta < c) j = p.vaCarta++
        else if (c > 1) j = 1 + p.otraCarta++ % (c - 1)
        carta = cartas[j]
    }
    function _da() { if (vivo && !quieta && lista && !reloj.running && hechas < seguidas) reloj.restart() }
    NumberAnimation { id: reloj; target: e; property: "t"; from: 0; to: 1; duration: 5200
        onFinished: { e.hechas++; if (e.hechas < e.seguidas) { e.t = 0; e._pon(); Qt.callLater(e._da) } } }
    readonly property bool sigue: hechas + 1 < seguidas
    Image { id: im; visible: false; asynchronous: true; mipmap: true; sourceSize.width: 1100; source: e.carta ? e.carta.u : "" }
    FontMetrics { id: m; font { family: e.letra; pixelSize: Math.max(1, (im.source != "" ? 150 : 132) * e.k); weight: im.source != "" ? Font.Bold : Font.DemiBold; letterSpacing: -4 * e.k } }
    readonly property var filas: {
        var w = nombre.split(" "), k, mejor = 0, d, x = 1e9
        if (nombre.length < 15 || w.length < 2) return [nombre]
        for (k = 1; k < w.length; k++) { d = Math.abs(w.slice(0, k).join(" ").length - w.slice(k).join(" ").length); if (d < x) { x = d; mejor = k } }
        return [w.slice(0, mejor).join(" "), w.slice(mejor).join(" ")] }
    readonly property real alto: m.height * (filas.length > 1 ? 1.86 : 1)
    readonly property real ancho: { var a = 1, j; if (m.height > 0) for (j = 0; j < filas.length; j++) a = Math.max(a, m.advanceWidth(filas[j])); return a }      // (m.height: que se vuelva a medir cuando la letra cambia)
    readonly property real cabe: Math.min(1, 700 * k / Math.max(1, ancho))
    readonly property var letras: { var r = [], j, q, x; if (m.height > 0) for (q = 0; q < filas.length; q++) for (x = (ancho - m.advanceWidth(filas[q])) / 2, j = 0; j < filas[q].length; j++) r.push([filas[q][j], x + m.advanceWidth(filas[q].slice(0, j)), q * m.height * 0.86]); return r }
    Item {
        id: todo
        width: e.ancho; height: e.alto; anchors.centerIn: parent; scale: e.cabe * (1 + 0.03 * e.t)
        opacity: e.sigue ? 1 - e.suave(e.t, 0.92, 1) : 1
        Item {
            id: escrito
            width: parent.width; height: parent.height + 44 * e.k                 // (las letras que llegan de abajo)
            Repeater { model: e.letras
                Text { required property var modelData; required property int index; readonly property real f: e.sale(e.t, 0.04 + 0.30 * index / Math.max(1, e.letras.length), 0.20 + 0.30 * index / Math.max(1, e.letras.length))
                    text: modelData[0]; x: modelData[1]; y: modelData[2] + 40 * e.k * (1 - f); font: m.font; color: "white"; opacity: f; visible: f > 0 } }
        }
        ShaderEffectSource { id: tela; sourceItem: escrito; hideSource: im.status === Image.Ready; visible: false; live: true; smooth: true }
        ShaderEffect {
            visible: im.status === Image.Ready
            width: escrito.width; height: escrito.height; blending: true
            readonly property var a: im
            readonly property var b: tela
            readonly property real razonA: im.implicitWidth / Math.max(1, im.implicitHeight)
            readonly property real t: e.t
            readonly property real lleno: e.quieta ? 1 : 0
            readonly property real luz: 1.25 * e.suave(e.t, 0.60, 0.84)
            fragmentShader: "isla_letrero.frag.qsb"
        }
        Rectangle { height: Math.max(1.6, 4 * e.k / e.cabe); y: e.alto + 8 * e.k; width: parent.width * e.suave(e.t, 0.36, 0.72); x: (parent.width - width) / 2; radius: height / 2; antialiasing: true; color: "white"; opacity: 0.85 }
    }
}
