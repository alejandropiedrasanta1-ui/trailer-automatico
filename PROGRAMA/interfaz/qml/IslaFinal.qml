// (25-dic, estilo «Isla») LISTO: los videos, dentro de la pieza; se pulsan y se abren. Debajo, abrir la carpeta y volver. (y si algo falló, por qué)
// De uno a nueve videos: el primero en grande; hasta cinco, los demás a su lado; con más, los de pie arriba y los acostados en una fila debajo.
// Lo de fuera de la pieza (los botones y el aviso) cuelga de la ventana (`parent: f.i`): Isla.qml recorta todo lo que se sale de lo negro.
import QtQuick

IslaPagina {
    id: f
    readonly property var t: i ? i.t : null
    readonly property real k: i ? i.k : 1
    readonly property string fin: t ? t.final : ""
    readonly property bool mal: fin === "error" || fin !== "" && videos.length === 0
    readonly property bool cancelado: mal && /^Cancel/i.test(t ? t.finalTexto : "")
    // ---- cada video terminado: su nombre corto, si va de pie, sus cuadros y, si solo quedó armado en DaVinci, que no hay archivo que abrir
    readonly property var videos: {
        var r = [], vs = t ? t.versiones || [] : [], da = t && t.datosArmado ? t.datosArmado : ({}), fs = da.final || [], de = {}, j
        for (j = 0; j < fs.length; j++) de[fs[j].e] = fs[j]
        for (j = 0; j < vs.length; j++) { var x = de[vs[j].etq] || {}; if (vs[j].estado === "error") continue
            r.push({ etq: vs[j].etq, corto: vs[j].corto || vs[j].etq, vertical: x.vertical !== undefined ? !!x.vertical : /vertical/i.test(vs[j].etq), dron: /dron/i.test(vs[j].etq),
                     cuadros: x.cuadros && x.cuadros.length ? x.cuadros : _suyas(da, vs[j].etq), armado: vs[j].ruta === false && /DaVinci/.test(vs[j].texto || "") }) }
        r.forEach(function (v, n) { var m = /(\d+)\s*min/.exec(v.corto); v.va = (v.dron ? 2000 : v.vertical ? 4000 : 1000) - (m ? Number(m[1]) : 0) + n * 0.01 }); r.sort(function (a, b) { return a.va - b.va }); return r.slice(0, 9)
    }
    function _suyas(da, e) {             // mientras se leen los del archivo, unas cuantas de sus tomas (sin la intro)
        var l = (da.fotos || {})[e] || [], r = [], j; for (j = 1; j <= 5; j++) { var u = l[Math.floor(j * l.length / 6)]; if (u) r.push(String(u)) } return r }
    // ---- cómo se reparten: [x, y, ancho, alto, radio] de cada uno, en el orden de `videos`
    readonly property var plano: {
        var x = 0, h = 376, g = 16, L = [], v = videos, j = 0, w, hor = [], ver = [], fila, q, a, W
        if (!v.length) return { w: 668, h: h, L: [] }
        for (j = 0; j < v.length; j++) (v[j].vertical ? ver : hor).push(j)
        if (!hor.length && v.length <= 4) return { w: v.length * 286 - g, h: 480, L: v.map(function (q, n) { return [n * 286, 0, 270, 480, 66] }) }
        if (hor.length < 2 || v.length <= 5) {           // en una fila, los acostados de dos en dos
            w = v[0].vertical ? 212 : 668; L.push([0, 0, w, h, v[0].vertical ? 56 : 68]); x = w
            for (j = 1; j < v.length; j++) { if (v[j].vertical) { L.push([x + g, 0, 212, h, 56]); x += g + 212 } else { a = j + 1 < v.length && !v[j + 1].vertical; L.push([x + g, 0, 300, a ? 180 : h, 48]); if (a) { L.push([x + g, 196, 300, 180, 48]); j++ } x += g + 300 } }
            return { w: x, h: h, L: L }
        }
        h = 340; L[hor[0]] = [0, 0, 604, h, 64]; x = 604; q = hor.slice(1)                    // con más: arriba, el grande y los de pie; debajo, los demás
        while (q.length > 2 && x + ver.length * 207 < 900) { L[q.shift()] = [x + g, 0, 288, 162, 44]; L[q.shift()] = [x + g, 178, 288, 162, 44]; x += g + 288 }
        ver.forEach(function (n) { L[n] = [x + g, 0, 191, h, 52]; x += g + 191 })
        W = x; if (q.length) { w = (W - g * (q.length - 1)) / q.length; fila = Math.max(118, Math.min(196, w * 9 / 16)); q.forEach(function (n, m) { L[n] = [m * (w + g), h + g, w, fila, 44] }); h += g + fila }
        return { w: W, h: h, L: L }
    }
    readonly property real enc: Math.min(1, 1400 / plano.w, 520 / plano.h)        // muchos videos: todo un poco más chico
    readonly property real altoP: plano.h * enc + 60
    readonly property var pieza: mal ? [420, 250, 760, 344, 92] : [800 - (plano.w * enc + 60) / 2, Math.min(420 - altoP / 2, 664 - altoP), plano.w * enc + 60, altoP, 96]
    readonly property var grande: plano.L.length && !mal ? sitio(0) : [800, 420, 0, 0, 0]
    function sitio(n) { var q = plano.L[n] || [0, 0, 10, 10, 5]; return [pieza[0] + 30 + q[0] * enc, pieza[1] + 30 + q[1] * enc, q[2] * enc, q[3] * enc, q[4] * enc] }

    // ---- los cuadros de cada uno pasan de uno en uno (nunca todos a la vez) y, vistos dos veces, se quedan quietos: no toda la noche
    property int vuelta: 0
    readonly property int vueltas: Math.max(8, videos.length * 10)
    Timer { interval: Math.max(700, 2600 / Math.max(1, f.videos.length)); running: f.activa && !f.mal && !!f.i && f.i.vivo && f.vuelta < f.vueltas; repeat: true; onTriggered: f.vuelta++ }
    onActivaChanged: if (activa) vuelta = 0
    function cuadro(n) { var v = videos[n], m = videos.length; if (!v) return ""; if (v.cuadros.length) return String(v.cuadros[(Math.floor((vuelta + m - 1 - n) / m) + n) % v.cuadros.length]); var fo = t ? t.fotos || [] : []; return fo.length ? String(fo[(n * 5 + 2) % fo.length]) : "" }
    readonly property string principal: cuadro(0)
    // terminó sin que nadie lo viera: al volver a la ventana, otra vez (Trabajo.qml, repetirN)
    readonly property int repite: t && t.repetirN ? t.repetirN : 0
    onRepiteChanged: if (activa && repite > 0 && i && !i.quieto_) { vuelta = 0; otra.restart() }
    NumberAnimation { id: otra; target: f; property: "entra"; from: 0; to: 1; duration: 1500 }

    function _abre(n) { var v = videos[n]; if (!v || !t) return; if (v.armado) i.pide("editar", 0); else t.abrirVideo(v.etq) }
    Repeater {
        model: f.mal ? 0 : f.videos.length
        Item {
            id: v; required property int index
            readonly property var s: f.sitio(index)
            readonly property var d: f.videos[index] || ({ corto: "", armado: false })
            readonly property bool chico: s[3] < 150
            readonly property real g: f.g(index)
            x: i.ex(s[0]); y: i.ey(s[1]); width: s[2] * k; height: s[3] * k; opacity: index ? g : 1; scale: index ? 0.86 + 0.14 * g : 1
            IslaFoto { anchors.fill: parent; visible: v.index > 0; fuente: v.index > 0 ? f.cuadro(v.index) : ""; radio: v.s[4] * k; lado: 760; pie: 1; viva: !!f.i && f.i.vivo }
            Text { x: (v.chico ? 20 : 26) * k; y: parent.height - height - (v.chico ? 12 : 18) * k; width: parent.width - 2 * x; elide: Text.ElideRight; fontSizeMode: Text.HorizontalFit; minimumPixelSize: Math.max(1, 15 * k); text: v.d.corto; color: "white"; font { family: i.familia; pixelSize: Math.max(1, (v.index ? 23 : 28) * k); weight: Font.DemiBold } opacity: v.g }
            IslaRedondo { anchors { centerIn: parent; verticalCenterOffset: v.chico ? -12 * k : 0 } k: f.k; lado: v.index ? (v.chico ? 46 : 58) : 80; blanco: true; icono: v.d.armado ? "corte" : "play"; opacity: v.g; onClic: f._abre(v.index) }
            MouseArea { anchors.fill: parent; z: -1; cursorShape: Qt.PointingHandCursor; onClicked: f._abre(v.index) }
        }
    }
    Row {
        id: botones
        parent: f.i ? f.i : f
        enabled: f.activa && !f.mal; visible: opacity > 0.01; opacity: f.mal || !f.activa ? 0 : f.g(5); spacing: 12 * k
        x: ((parent ? parent.width : 0) - width) / 2; y: i ? i.ey(f.pieza[1] + f.pieza[3] + 30) : 0
        IslaBoton { k: f.k; familia: i.familia; texto: qsTr("Abrir carpeta"); icono: "carpeta"; oscuro: "#FFFFFF"; gris: "#2A2A2E"; tam: 25; height: 66 * k; onClic: if (f.t) f.t.abrirCarpeta() }
        IslaBoton { k: f.k; familia: i.familia; texto: qsTr("Volver al inicio"); oscuro: "#FFFFFF"; gris: "#2A2A2E"; tam: 25; height: 66 * k; onClic: if (f.t) f.t.volverClic() }
    }
    Text {
        parent: f.i ? f.i : f
        readonly property bool hay: f.activa && !f.mal && f.fin === "aviso" && !!f.t && f.t.finalTexto !== ""
        visible: opacity > 0.01; opacity: hay ? f.g(4) : 0; x: ((parent ? parent.width : 0) - width) / 2; y: i ? i.ey(f.pieza[1]) - height - 24 * k : 0
        width: 1000 * k; horizontalAlignment: Text.AlignHCenter; wrapMode: Text.WordWrap; maximumLineCount: 2; elide: Text.ElideRight
        text: f.t ? f.t.finalTexto : ""; color: "#3A3A3F"; font { family: i ? i.familia : "Segoe UI"; pixelSize: Math.max(1, 29 * k); weight: Font.DemiBold; letterSpacing: -0.4 * k }
    }
    // ---- si algo falló (o se canceló, que no es un fallo: sin el triángulo)
    Item {
        visible: f.mal; anchors.fill: parent
        IslaIcono { x: i.ex(800) - width / 2; y: i.ey(296); nombre: f.cancelado ? "parado" : "aviso"; tam: 74 * k; grosor: 1.4; dibuja: f.g(1) }
        Text { x: i.ex(470); y: i.ey(384); width: 660 * k; height: 96 * k; horizontalAlignment: Text.AlignHCenter; verticalAlignment: Text.AlignVCenter; wrapMode: Text.WordWrap; elide: Text.ElideRight; fontSizeMode: Text.Fit; minimumPixelSize: 11; text: f.t ? f.t.finalTexto || qsTr("Algo falló") : ""; color: "white"; font { family: i.familia; pixelSize: Math.max(1, 30 * k); weight: Font.Medium } opacity: f.g(2) }
        Row { anchors.horizontalCenter: parent.horizontalCenter; y: i.ey(502); spacing: 12 * k; opacity: f.g(3)
            IslaBoton { k: f.k; familia: i.familia; texto: qsTr("Volver al inicio"); encendido: true; tam: 26; onClic: if (f.t) f.t.volverClic() }
            IslaBoton { visible: !f.cancelado; k: f.k; familia: i.familia; texto: qsTr("Ver el registro"); tam: 26; onClic: i.pide("registro", 0) } }
    }
}
