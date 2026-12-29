// (25-dic, estilo «Isla») LISTO: los videos, dentro de la pieza; se pulsan y se abren. Debajo, abrir la carpeta y volver. (y si algo falló, por qué)
// (25-dic, la persona: «agrega más motion graphics») EL FINAL, en un gesto: sobre el video grande un aro se cierra y se traza la palomita; de detrás de él se
// abren los demás como un abanico de cartas y cada uno cae en su sitio pasando unos planos suyos; la palomita se vuelve el ▶. Si algo falló, el hilo del
// avance se corta y en el hueco sale el dibujo; al cancelar, el hilo se recoge en su círculo. Todo, una vez y se queda quieto (`gesto`, de 0 a 1).
// De uno a nueve videos: el primero en grande; hasta cinco, los demás a su lado; con más, los de pie arriba y los acostados en una fila debajo.
// Lo de fuera de la pieza (los botones y el aviso) cuelga de la ventana (`parent: f.i`): Isla.qml recorta todo lo que se sale de lo negro.
import QtQuick

IslaPagina {
    id: f
    readonly property var t: i ? i.t : null
    readonly property real k: i ? i.k : 1
    readonly property string fin: t ? t.final : ""
    readonly property bool mal: fin === "error" || fin === "aviso" && videos.length === 0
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
    readonly property int salieron: { var l = t ? t.versiones || [] : [], n = 0, j; for (j = 0; j < l.length; j++) if (l[j].estado !== "error") n++; return n }      // (a la vista, hasta nueve)
    function _suyas(da, e) {             // mientras se leen los del archivo, unas cuantas de sus tomas (sin la intro)
        var l = (da.fotos || {})[e] || [], r = [], j; for (j = 1; j <= 5; j++) { var u = l[Math.floor(j * l.length / 6)]; if (u) r.push(String(u)) } return r }
    // ---- cómo se reparten: [x, y, ancho, alto, radio] de cada uno, en el orden de `videos`
    readonly property var plano: {
        var x = 0, h = 376, g = 16, L = [], v = videos, j = 0, w, hor = [], ver = [], fila, q, a, W
        if (!v.length) return { w: 668, h: h, L: [[0, 0, 668, h, 68]] }      // (salió bien, pero sin tarjetas que casen: la foto del evento y su palomita)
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
    readonly property var pieza: mal ? [420, 248, 760, 348, 92] : [800 - (plano.w * enc + 60) / 2, Math.min(420 - altoP / 2, 664 - altoP), plano.w * enc + 60, altoP, 96]
    readonly property var grande: !mal ? sitio(0) : [800, 420, 0, 0, 0]
    function sitio(n) { var q = plano.L[n] || [0, 0, 10, 10, 5]; return [pieza[0] + 30 + q[0] * enc, pieza[1] + 30 + q[1] * enc, q[2] * enc, q[3] * enc, q[4] * enc] }

    // ---- los cuadros de cada uno pasan de uno en uno (nunca todos a la vez) y, vistos dos veces, se quedan quietos: no toda la noche
    property int vuelta: 0
    readonly property int vueltas: Math.max(8, videos.length * 10)
    // (al abrirse el abanico, deprisa: cada carta pasa dos planos suyos; luego, con calma)
    Timer { interval: f.vuelta < 2 * f.videos.length ? Math.max(130, 900 / Math.max(1, f.videos.length)) : Math.max(700, 2600 / Math.max(1, f.videos.length)); running: f.activa && !f.mal && !!f.i && f.i.vivo && f.gesto > 0.42 && f.vuelta < f.vueltas; repeat: true; onTriggered: f.vuelta++ }
    onActivaChanged: { vuelta = 0; if (activa) empieza() }
    function cuadro(n) { var v = videos[n], m = videos.length; if (!v) { var fe = t ? t.fotos || [] : []; return !m && n === 0 && fe.length ? String(fe[2 % fe.length]) : "" } if (v.cuadros.length) return String(v.cuadros[(Math.floor((vuelta + m - 1 - n) / m) + n) % v.cuadros.length]); var fo = t ? t.fotos || [] : []; return fo.length ? String(fo[(n * 5 + 2) % fo.length]) : "" }
    readonly property string principal: cuadro(0)
    // terminó sin que nadie lo viera: al volver a la ventana, otra vez (Trabajo.qml, repetirN)
    readonly property int repite: t && t.repetirN ? t.repetirN : 0
    onRepiteChanged: if (activa && repite > 0 && i && !i.quieto_) { vuelta = 0; otra.restart(); empieza() }
    NumberAnimation { id: otra; target: f; property: "entra"; from: 0; to: 1; duration: 1500 }
    // ---- el gesto: 0-1 en 3,2 s
    property real gesto: 1
    function empieza() { mueve.stop(); if (!i || i.quieto_) { gesto = 1; return } gesto = 0; mueve.start() }
    NumberAnimation { id: mueve; target: f; property: "gesto"; from: 0; to: 1; duration: 3200; paused: running && !!f.i && !f.i.vivo }
    function tr(a, b) { var x = (gesto * 3200 - a) / (b - a); return x < 0 ? 0 : x > 1 ? 1 : x }
    function sale(a, b) { var x = 1 - tr(a, b); return 1 - x * x * x * x }
    function suave(a, b) { var x = tr(a, b); return x < 0.5 ? 4 * x * x * x : 1 - Math.pow(2 - 2 * x, 3) / 2 }

    function _abre(n) { var v = videos[n]; if (!v || !t) return; if (v.armado) i.pide("editar", 0); else t.abrirVideo(v.etq) }
    // el video grande otra vez, encima del suyo (es la foto de Isla.qml): los demás salen de detrás
    IslaFoto { readonly property var s: f.sitio(0); visible: !f.mal && f.videos.length > 1 && f.gesto < 1 && f.tr(820, 830) > 0; z: 5; x: i.ex(s[0]); y: i.ey(s[1]); width: s[2] * k; height: s[3] * k; radio: s[4] * k; lado: 1100; pie: 1; viva: false; fuente: f.principal }
    Repeater {
        model: f.mal ? 0 : f.videos.length
        Item {
            id: v; required property int index
            readonly property var s: f.sitio(index)
            readonly property var s0: f.sitio(0)
            readonly property var d: f.videos[index] || ({ corto: "", armado: false })
            readonly property bool echada: s[2] > s[3] && s[3] < 200      // chica y acostada: el ▶ va abajo a la derecha, y el nombre se lee
            // de detrás del grande a su sitio, en arco y girando lo que gira una carta
            readonly property real g: index ? f.sale(860 + 105 * (index - 1), 1740 + 105 * (index - 1)) : 1
            readonly property real dice: index ? f.tr(1500 + 105 * index, 1800 + 105 * index) : f.tr(1500, 1800)
            readonly property real cx: i._mix(s0[0] + s0[2] * 0.62, s[0] + s[2] / 2, g)
            readonly property real cy: i._mix(s0[1] + s0[3] * 0.56, s[1] + s[3] / 2, g) - 46 * Math.sin(Math.PI * g)
            width: s[2] * k; height: s[3] * k; x: i.ex(cx) - width / 2; y: i.ey(cy) - height / 2; z: index ? (g < 0.55 ? 4 - index * 0.1 : 6 - index * 0.1) : 6; rotation: index ? (1 - g) * (15 + 5 * index) : 0; visible: !index || g > 0
            IslaFoto { anchors.fill: parent; visible: v.index > 0; fuente: v.index > 0 ? f.cuadro(v.index) : ""; radio: v.s[4] * k; lado: 760; pie: 1; funde: f.vuelta <= 2 * f.videos.length ? 160 : 420; viva: !!f.i && f.i.vivo }
            Text { x: (v.echada ? 20 : 26) * k; y: parent.height - height - (v.echada ? 16 : 18) * k; width: parent.width - x - (v.echada ? 72 : 26) * k; elide: Text.ElideRight; fontSizeMode: Text.HorizontalFit; minimumPixelSize: Math.max(1, 15 * k); text: v.d.corto; color: "white"; font { family: i.familia; pixelSize: Math.max(1, (v.index ? 22 : 32) * k); weight: Font.DemiBold; letterSpacing: -0.4 * k } opacity: v.dice }
            IslaRedondo { k: f.k; lado: v.index ? (v.echada ? 44 : 58) : 80; x: v.echada ? parent.width - width - 13 * k : (parent.width - width) / 2; y: v.echada ? parent.height - height - 13 * k : (parent.height - height) / 2; blanco: true; icono: v.d.armado ? "corte" : "play"; nombre: (v.d.armado ? qsTr("Editar") : qsTr("Ver")) + " " + v.d.corto; opacity: v.index ? v.dice : f.tr(1620, 1800); visible: opacity > 0.01; onClic: f._abre(v.index) }
            MouseArea { anchors.fill: parent; z: -1; cursorShape: Qt.PointingHandCursor; onClicked: f._abre(v.index) }
        }
    }
    // ---- listo: el aro se cierra, la palomita se traza, el círculo se llena y se vuelve el ▶
    Item {
        id: ya
        readonly property real cx: i ? i._mix(i._fde[0] + i._fde[2] / 2, i._fa[0] + i._fa[2] / 2, i.p) : 800
        readonly property real cy: i ? i._mix(i._fde[1] + i._fde[3] / 2, i._fa[1] + i._fa[3] / 2, i.p) : 420
        readonly property bool solo: f.videos.length === 0                                       // (sin tarjetas: la palomita se queda)
        readonly property real lado: i ? i._mix(132, 80, f.suave(1240, 1660)) * k : 0
        visible: !f.mal && f.activa && (solo || f.gesto * 3200 < 1810); z: 9; width: lado; height: lado; x: i ? i.ex(cx) - lado / 2 : 0; y: i ? i.ey(cy) - lado / 2 : 0; opacity: solo ? 1 : 1 - f.tr(1660, 1800)
        // (29-dic, 3260) al llenarse el círculo, estalla
        readonly property bool puso: f.activa && !f.mal && f.suave(900, 1240) >= 0.5
        onPusoChanged: if (puso) chispaF.da()
        Estallido { id: chispaF; anchors.centerIn: parent; width: 660 * k; height: width; uno: "white"; dos: "#C9C9D0"; n: 26; dura: 1100; vivo: !!f.i && f.i.vivo }
        Rectangle { anchors.fill: parent; radius: width / 2; antialiasing: true; color: "#8C101012"; opacity: f.tr(120, 360) }
        Rectangle { readonly property real q: f.suave(900, 1240); anchors { fill: parent; margins: parent.width / 2 * (1 - q) } visible: q > 0; radius: width / 2; antialiasing: true; color: "white" }
        IslaArco { anchors.fill: parent; grosor: Math.max(1.6, 5 * k); riel: "transparent"; f: ya.f1; opacity: 1 - f.tr(1000, 1240) }
        readonly property real f1: f.suave(160, 860)
        IslaIcono { anchors.centerIn: parent; nombre: "ok"; tam: parent.width * 0.5; grosor: 2; dibuja: f.suave(620, 1080); visible: dibuja > 0.002; color: f.tr(960, 1140) > 0.5 ? "black" : "white" }
    }
    Row {
        id: botones
        parent: f.i ? f.i : f
        enabled: f.activa && !f.mal; visible: opacity > 0.01; opacity: f.mal || !f.activa ? 0 : f.g(5); spacing: 12 * k
        x: ((parent ? parent.width : 0) - width) / 2; y: i ? i.ey(f.pieza[1] + f.pieza[3] + 30) : 0
        IslaBoton { k: f.k; familia: i.familia; texto: qsTr("Abrir carpeta") + (f.salieron > f.videos.length && f.videos.length ? "  +" + (f.salieron - f.videos.length) : ""); icono: "carpeta"; oscuro: "#FFFFFF"; gris: "#2A2A2E"; tam: 26; height: 66 * k; onClic: if (f.t) f.t.abrirCarpeta() }
        // (armado sin DaVinci: a su DaVinci gratis o a su Premiere, listo para editar)
        Repeater { model: f.t && f.t.editarEn ? f.t.editarEn : []
            IslaBoton { required property var modelData; k: f.k; familia: i.familia; texto: modelData[1]; icono: "corte"; oscuro: "#FFFFFF"; gris: "#2A2A2E"; tam: 26; height: 66 * k; onClic: f.t.editarClic(modelData[0]) } }
        IslaBoton { k: f.k; familia: i.familia; texto: qsTr("Volver al inicio"); oscuro: "#FFFFFF"; gris: "#2A2A2E"; tam: 26; height: 66 * k; onClic: if (f.t) f.t.volverClic() }
    }
    Text {
        parent: f.i ? f.i : f
        readonly property bool hay: f.activa && !f.mal && f.fin === "aviso" && !!f.t && f.t.finalTexto !== ""
        visible: opacity > 0.01; opacity: hay ? f.g(4) : 0; x: ((parent ? parent.width : 0) - width) / 2; y: i ? i.ey(f.pieza[1]) - height - 24 * k : 0
        width: 1000 * k; horizontalAlignment: Text.AlignHCenter; wrapMode: Text.WordWrap; maximumLineCount: 2; elide: Text.ElideRight
        text: f.t ? qsTr(f.t.finalTexto) : ""; color: "#3A3A3F"; font { family: i ? i.familia : "Segoe UI"; pixelSize: Math.max(1, 32 * k); weight: Font.DemiBold; letterSpacing: -0.4 * k }
    }
    // ---- si algo falló, el hilo se corta y en el hueco sale el aviso; si se canceló (que no es un fallo), el hilo se recoge en su círculo
    Item {
        visible: f.mal; anchors.fill: parent
        Item {
            id: corta
            readonly property real q: f.suave(260, 900)
            readonly property real nace: f.sale(0, 420)
            readonly property real aro: f.suave(640, 1300)
            readonly property real largo: f.cancelado ? i._mix(250, 0, q) : 210
            x: i ? i.ex(800) : 0; y: i ? i.ey(321) : 0
            Repeater { model: 2
                Rectangle { required property int index; readonly property real hueco: f.cancelado ? 0 : i._mix(0, 62, corta.q); height: Math.max(2, 5 * k); radius: height / 2; antialiasing: true; color: f.cancelado || index === 0 ? "white" : "#4A4A50"; visible: width > 0.5; width: corta.largo * corta.nace * k; x: index ? hueco * k : -hueco * k - width
                    y: -height / 2 + (f.cancelado ? 0 : (index ? 1 : -1) * 3 * Math.sin(Math.PI * f.tr(900, 1250)) * k) } }
            IslaEscenaIcono { id: av; visible: !f.cancelado; nombre: "aviso"; tam: 74 * k; grosor: 1.5; x: -width / 2; y: -height / 2; opacity: f.tr(560, 760) }
            Connections { target: f; function onGestoChanged() { if (f.gesto === 0 && f.mal && !f.cancelado) av.haz(620) } }
            Item { visible: f.cancelado; opacity: f.tr(620, 760)
                IslaArco { width: 74 * k; height: width; x: -width / 2; y: x; grosor: Math.max(1.6, 5 * k); riel: "transparent"; f: corta.aro }
                Rectangle { readonly property real g: f.sale(1000, 1500); width: 25 * k * g; height: width; radius: 6 * k * g; x: -width / 2; y: x; antialiasing: true; color: "white" } }
        }
        Text { x: i.ex(470); y: i.ey(374); width: 660 * k; height: 98 * k; horizontalAlignment: Text.AlignHCenter; verticalAlignment: Text.AlignVCenter; wrapMode: Text.WordWrap; elide: Text.ElideRight; fontSizeMode: Text.Fit; minimumPixelSize: 11; text: f.t ? qsTr(f.t.finalTexto || "Algo falló") : ""; color: "white"; font { family: i.familia; pixelSize: Math.max(1, 32 * k); weight: Font.Medium } opacity: f.g(3) }
        Row { anchors.horizontalCenter: parent.horizontalCenter; y: i.ey(494); spacing: 12 * k; opacity: f.g(5)
            IslaBoton { k: f.k; familia: i.familia; texto: qsTr("Volver al inicio"); encendido: true; tam: 26; onClic: if (f.t) f.t.volverClic() }
            IslaBoton { visible: !f.cancelado; k: f.k; familia: i.familia; texto: qsTr("Ver el registro"); tam: 26; onClic: i.pide("registro", 0) } }
    }
}
