// (22-dic, mejora 2627) EL FINAL: el estreno. El video terminado crece hasta llenar la escena y pasan sus cuadros (sacados del
// archivo YA hecho, con su intro y sus títulos) al golpe de su propia canción; después se acomoda junto a los demás con su
// nombre, su duración, su peso, su volumen y su nota, y debajo lo que costó. La fiesta dura unos segundos y todo queda quieto.
// De `datosArmado`: final {x, cuadros, dur, mb, golpe, vertical}, master, pruebas, totales, fotos.
import QtQuick
import QtQuick.Effects

Item {
    id: fi
    property var pagina: null
    property bool toca: false
    opacity: toca && ocupa ? 1 : 0
    visible: opacity > 0.01
    Behavior on opacity { enabled: !!fi.pagina && fi.pagina.vivo; NumberAnimation { duration: 380; easing.type: Easing.InOutQuad } }
    readonly property bool vivo: !!pagina && pagina.vivo && toca
    readonly property string letra: pagina ? pagina.familia : "Segoe UI"
    readonly property var datos: pagina && pagina.datosArmado ? pagina.datosArmado : ({})
    readonly property color oro: "#E2B04F"
    readonly property color blanco: "#F4F5F5"
    readonly property color gris: "#A4AEB2"
    readonly property color claro: "#C9D2D5"

    readonly property var todos: datos.final ? datos.final : []
    // el principal primero (el de más plano: horizontal antes que vertical); seis como mucho a la vista
    // (el orden de JavaScript aquí no respeta los empates —VISTO: salía de principal la Horizontal 2 y no el de 30 min—: se filtra)
    readonly property var videos: m29 ? todos.filter(function (v) { return !v.vertical }).concat(todos.filter(function (v) { return !!v.vertical })).slice(0, 11)
                                      : todos.slice().sort(function (a, b) { return (a.vertical ? 1 : 0) - (b.vertical ? 1 : 0) }).slice(0, 6)
    // (23-dic, mejora 2829; VISTO en la boda 62: salieron siete videos y el final enseñaba seis, chiquitos) con cuatro o más, el
    // principal en grande y todos los demás a su lado, que salen de él; y mientras se estrena, el nombre del evento encima
    readonly property bool m29: !!datos.con && datos.con.m2829 === true
    readonly property int nH: { var n = 0; for (var i = 1; i < videos.length; i++) if (!videos[i].vertical) n++; return n }
    readonly property int nV: Math.max(0, videos.length - 1 - nH)
    readonly property bool mural: m29 && videos.length > 3 && !videos[0].vertical && nH <= 6 && nV <= 6
    readonly property real anH: 600                 // el principal: 600 x 338; a su lado quedan 526
    readonly property real anL: 1150 - anH - 24
    readonly property int filasH: Math.ceil(nH / 2)
    readonly property real altoVv: !nV ? 0 : Math.min(nH ? 200 : 338, (anL - 12 * (nV - 1)) / nV / 0.5625)
    readonly property real altoHh: !nH ? 0 : Math.min(nH === 1 ? 170 : 142, (394 - (nV ? altoVv + 30 : 0)) / filasH - 30)
    // {x, y, w, h} de cada uno en el mural
    function lugar(i) {
        if (i === 0) return ({ "x": 0, "y": 96, "w": anH, "h": anH * 0.5625 })
        if (i <= nH) {
            var k = i - 1, f = Math.floor(k / 2), w = altoHh * 1.7778, e = Math.min(2, nH - 2 * f)
            return ({ "x": anH + 24 + (anL - w * e - 12 * (e - 1)) / 2 + (k % 2) * (w + 12), "y": 96 + f * (altoHh + 30), "w": w, "h": altoHh })
        }
        var j = i - 1 - nH, wv = altoVv * 0.5625
        return ({ "x": anH + 24 + (anL - wv * nV - 12 * (nV - 1)) / 2 + j * (wv + 12), "y": 96 + filasH * (altoHh + 30), "w": wv, "h": altoVv })
    }
    readonly property bool ocupa: videos.length > 0 && cuadrosDe(videos[0]).length > 0
    readonly property bool ocupado: false
    property string luz: ""
    property real abre: 0                    // 1 = el principal llena la escena · 0 = cada uno en su sitio
    property real nace: 1
    property real cuenta: 1                  // el título, los datos y los números
    property bool corre: false               // pasan los cuadros
    property real papel: 1                   // la fiesta (0 -> 1)

    function mix(a, b, f) { return a + (b - a) * f }
    function seg(v, a, b) { return Math.max(0, Math.min(1, (v - a) / (b - a))) }
    function oc(v) { return 1 - Math.pow(1 - v, 3) }
    function mmss(s) { s = Math.max(0, Math.round(s)); return Math.floor(s / 60) + ":" + ("0" + s % 60).slice(-2) }
    function dec(v) { return Number(v).toFixed(1).replace(".0", "").replace(".", ",").replace("-", "−") }
    function base(f) { return String(f).replace(/\.\w{3,4}$/, "") }
    function razon(v) { return v.ancho && v.alto ? v.ancho / v.alto : v.vertical ? 0.5625 : 1.7778 }
    // sus cuadros; si todavía no se leyeron del archivo, los de sus tomas
    function cuadrosDe(v) {
        if (v.cuadros && v.cuadros.length) return v.cuadros
        var fs = ((datos.fotos || {})[v.e] || []).filter(function (u) { return u }), out = []
        for (var i = 0; i < 9 && fs.length; i++) { var u = fs[Math.floor((i + 0.5) * fs.length / 9)]; if (out.indexOf(u) < 0) out.push(u) }
        return out
    }
    function datosDe(v, angosto) {
        var t = [], ms = datos.master || [], p = (datos.pruebas || {})[base(v.f)] || {}
        if (v.dur) t.push(mmss(v.dur))
        if (v.mb) t.push(v.mb >= 1000 ? (v.mb / 1024).toFixed(1).replace(".", ",") + " GB" : v.mb + " MB")
        for (var i = 0; i < ms.length; i++) if (ms[i].f === v.f) { t.push(dec(ms[i].ahora) + " LUFS"); break }
        if (p.nota) t.push("calidad " + p.nota)
        return angosto && t.length > 2 ? t.slice(0, 2).join("  ·  ") + "\n" + t.slice(2).join("  ·  ") : t.join("  ·  ")
    }
    // el alto de todos (iguales) para que quepan en una fila; con más de cuatro, en dos
    readonly property int filas: videos.length > 4 ? 2 : 1
    readonly property int porFila: Math.ceil(videos.length / filas)
    readonly property real altoV: {
        var m = 0
        for (var r = 0; r < filas; r++) {
            var s = 0, n = 0
            for (var i = r * porFila; i < Math.min(videos.length, (r + 1) * porFila); i++) { s += razon(videos[i]); n++ }
            m = Math.max(m, s > 0 ? s / (1150 - 24 * (n - 1)) : 0)
        }
        return Math.min(filas === 2 ? 142 : 356, m > 0 ? 1 / m : 356)
    }
    function sitio(i) {
        var r = Math.floor(i / porFila), a = r * porFila, b = Math.min(videos.length, a + porFila), w = 0, x = 0
        for (var k = a; k < b; k++) { if (k < i) x += razon(videos[k]) * altoV + 24; w += razon(videos[k]) * altoV + (k > a ? 24 : 0) }
        return Qt.point((1150 - w) / 2 + x, 96 + r * (altoV + 62) + (filas === 1 ? Math.max(0, (356 - altoV) * 0.42) : 0))
    }

    // (23-dic) antes del estreno, los cuadros que la IA miró del día llegan de todas partes y forman entre todos la primera imagen
    // de su video (datos_analisis._retrato, Mosaico.qml). Con pocos cuadros o un video de pie, el estreno de siempre
    readonly property var delDia: pagina && pagina.datosAnalisis ? pagina.datosAnalisis : null
    readonly property bool conDia: delDia !== null && !!delDia.mural && !!delDia.retrato && videos.length > 0 && !videos[0].vertical && !(pagina && pagina.liviano)
    property var viaje: null
    property real junta: 0                   // cuánto se parecen ya a la imagen
    property real seVan: 1                   // y cómo se apagan debajo del video
    SequentialAnimation {
        id: forma
        PauseAnimation { duration: 620 }
        ScriptAction { script: fi.viaje = fi.delDia ? fi.delDia.retrato : null }
        PauseAnimation { duration: 1250 }
        NumberAnimation { target: fi; property: "junta"; from: 0; to: 1; duration: 1450; easing.type: Easing.InOutQuad }
        PauseAnimation { duration: 180 }
        ScriptAction { script: { fi.corre = true; fiesta.restart() } }
        ParallelAnimation {
            NumberAnimation { target: fi; property: "nace"; from: 0; to: 1; duration: 520; easing.type: Easing.InOutQuad }
            SequentialAnimation { PauseAnimation { duration: 420 } NumberAnimation { target: fi; property: "seVan"; from: 0; to: 1; duration: 420 } }
        }
        ScriptAction { script: { fi.viaje = null; estreno.restart() } }
    }
    readonly property bool lista: toca && ocupa
    onListaChanged: if (lista) _estrena(); else { forma.stop(); viaje = null; estreno.stop(); fiesta.stop(); corre = false }
    Connections { target: fi.pagina; ignoreUnknownSignals: true; function onRepetirFinal() { if (fi.lista) fi._estrena() } }
    function _estrena() {
        var c = cuadrosDe(videos[0])
        luz = c[0] || ""
        estreno.stop(); fiesta.stop(); forma.stop(); viaje = null
        if (!pagina || !pagina.vivo || !c.length) { abre = 0; nace = 1; cuenta = 1; papel = 1; corre = false; return }      // («vivo» aún no se entera)
        abre = 1; nace = 0; cuenta = 0; papel = 0; junta = 0; seVan = 0
        if (conDia) { corre = false; forma.restart() } else { corre = true; nace = 0; estreno.restart(); fiesta.restart() }
    }
    SequentialAnimation {
        id: estreno
        PauseAnimation { duration: fi.nace === 1 ? 0 : 900 }          // el «Listo» en grande se va mientras el video crece
        NumberAnimation { target: fi; property: "nace"; to: 1; duration: fi.nace === 1 ? 1 : 620; easing.type: Easing.OutBack; easing.overshoot: 0.9 }
        PauseAnimation { duration: 4300 }
        ParallelAnimation {
            NumberAnimation { target: fi; property: "abre"; from: 1; to: 0; duration: 900; easing.type: Easing.InOutCubic }
            SequentialAnimation { PauseAnimation { duration: 480 } NumberAnimation { target: fi; property: "cuenta"; from: 0; to: 1; duration: 1300 } }
        }
        PauseAnimation { duration: 15000 }
        ScriptAction { script: fi.corre = false }
    }
    SequentialAnimation { id: fiesta; PauseAnimation { duration: 1150 }
        NumberAnimation { target: fi; property: "papel"; from: 0; to: 1; duration: 3400 } }

    component Dato: Text { color: fi.gris; font.family: fi.letra; font.pixelSize: 16 }

    // ================================================================ EL TÍTULO
    // el nombre del evento en letra de invitación: ya viene dibujado (datos_armado._hace_rotulo)
    readonly property var rotulo: datos.rotulo && datos.rotulo.u ? datos.rotulo : null
    Item {
        width: 1150; height: 80; y: 6 + 18 * (1 - fi.oc(fi.seg(fi.cuenta, 0.05, 0.6))); opacity: fi.seg(fi.cuenta, 0.05, 0.5)
        readonly property real todo: (fi.rotulo ? nombreF.width + 28 : 0) + listosF.implicitWidth
        Image { id: nombreF; visible: fi.rotulo !== null; x: (parent.width - parent.todo) / 2; asynchronous: true; mipmap: true
            source: fi.rotulo ? fi.rotulo.u : ""; width: fi.rotulo ? Math.min(fi.rotulo.w, 1110 - listosF.implicitWidth) : 0; height: fi.rotulo ? fi.rotulo.h * width / fi.rotulo.w : 0
            y: listosF.y + listosF.baselineOffset - (fi.rotulo ? fi.rotulo.b * width / fi.rotulo.w : 0) }
        Text { id: listosF; x: (parent.width - parent.todo) / 2 + (fi.rotulo ? nombreF.width + 28 : 0); y: 16; color: fi.blanco
            font.family: fi.letra; font.pixelSize: 40; font.weight: Font.Bold; font.letterSpacing: -0.5
            text: fi.todos.length === 1 ? "Tu video está listo" : "Tus " + fi.todos.length + " videos están listos" }
    }
    // ================================================================ EL DÍA SE VUELVE VIDEO
    Mosaico {
        width: 1150; height: 640; z: 1.5; visible: fi.conDia && fi.lista && opacity > 0.005; opacity: 1 - fi.seVan
        hojas: fi.conDia && fi.lista ? fi.delDia.mural : null; viaje: fi.viaje; vivo: fi.vivo      // (las hojas, desde que entra: suben mientras pasa el «Listo»)
        foto: fi.videos.length ? fi.cuadrosDe(fi.videos[0])[0] || "" : ""; retrato: fi.junta; donde: Qt.rect(80.8, 4, 988.4, 556)      // (_Obra.RETRATO)
    }

    // ================================================================ LOS VIDEOS
    Repeater {
        model: fi.videos.length
        Item {
            id: vid
            required property int index
            readonly property var v: fi.videos[index] || ({})
            readonly property var cs: fi.cuadrosDe(v)
            readonly property bool uno: index === 0
            readonly property var lg: fi.mural ? fi.lugar(index) : null
            readonly property point s: lg ? Qt.point(lg.x, lg.y) : fi.sitio(index)
            readonly property real w0: lg ? lg.w : fi.razon(v) * fi.altoV
            readonly property real h0: lg ? lg.h : fi.altoV
            // en el mural, cada uno sale del principal y vuela a su sitio
            readonly property real sale: lg && !uno ? fi.oc(fi.seg(fi.cuenta, 0.05 * index, 0.05 * index + 0.42)) : 1
            // en grande: hasta donde quepa
            readonly property real h1: Math.min(556, 1150 / fi.razon(v))
            readonly property real w1: h1 * fi.razon(v)
            readonly property real k: uno ? fi.abre : 0
            x: sale < 1 ? fi.mix(fi.anH / 2 - w0 / 2, s.x, sale) : fi.mix(s.x, (1150 - w1) / 2, k); y: sale < 1 ? fi.mix(265 - h0 / 2, s.y, sale) : fi.mix(s.y, 4, k)
            width: fi.mix(w0, w1, k); height: fi.mix(h0, h1, k)
            rotation: sale < 1 ? (index % 2 ? -9 : 9) * (1 - sale) : 0
            z: uno ? 2 : 1
            opacity: uno ? Math.min(1, fi.nace * 1.4) : fi.oc(fi.seg(fi.cuenta, 0.08 * index, 0.08 * index + 0.4))
            scale: uno ? (fi.conDia ? 1 : 0.80 + 0.20 * fi.nace) : 0.90 + 0.10 * fi.oc(fi.seg(fi.cuenta, 0.08 * index, 0.08 * index + 0.4))
            visible: opacity > 0.01
            property int paso: 0
            // cada cuántos golpes de su canción cambia: lo más cerca de un segundo
            readonly property int cada: { var g = (v.golpe || 0.5) * 1000; return Math.round(g * Math.max(1, Math.round((uno ? 900 : 1300) / g))) }
            Timer { interval: vid.cada; repeat: true; running: fi.corre && fi.vivo && vid.cs.length > 1; onTriggered: vid.paso++ }
            RectangularShadow { anchors.fill: parent; radius: 18; blur: 60; spread: 3; color: fi.oro; opacity: vid.uno ? 0.10 + 0.34 * fi.k0 : 0.08; visible: cuadroV.hay }
            ArmadoCuadro {
                id: cuadroV
                visible: hay                     // (sin ninguna imagen suya, solo su nombre y sus datos)
                anchors.fill: parent; radio: 16; vivo: fi.vivo && fi.corre; funde: 110; acerca: vid.cada + 260; cuanto: 1.05
                url: vid.cs.length ? vid.cs[vid.paso % vid.cs.length] : ""
                borde: 1.5 + 1.5 * vid.k; colorBorde: Qt.rgba(fi.mix(0.95, 0.886, vid.k), fi.mix(0.96, 0.69, vid.k), fi.mix(0.96, 0.31, vid.k), fi.mix(0.26, 0.9, vid.k))
            }
            // el estreno: el evento, sobre su propio video
            Item {
                visible: fi.m29 && vid.uno && opacity > 0.01; anchors.fill: parent; clip: true
                opacity: fi.oc(fi.seg(fi.nace, 0.55, 1)) * fi.seg(vid.k, 0.55, 1)
                Rectangle { anchors.bottom: parent.bottom; anchors.bottomMargin: 2; x: 2; width: parent.width - 4; height: Math.min(190, parent.height * 0.42); radius: 15
                    gradient: Gradient { GradientStop { position: 0; color: "#00040A0C" } GradientStop { position: 1; color: "#D9040A0C" } } }
                Text { x: 36; width: parent.width - 72; y: parent.height - 104; elide: Text.ElideRight; color: fi.blanco; font.family: fi.letra; font.weight: Font.Bold
                    font.pixelSize: vid.v.vertical ? 30 : 50; font.letterSpacing: 5 - 4 * fi.nace; text: fi.pagina ? String(fi.pagina.evento || "") : "" }
                Dato { x: 38; width: parent.width - 76; y: parent.height - 42; elide: Text.ElideRight; font.pixelSize: 20; font.weight: Font.DemiBold; color: fi.oro
                    text: (vid.v.x || "") + (vid.v.dur ? "  ·  " + fi.mmss(vid.v.dur) : "") }
            }
            Column {                                 // en el mural: su nombre y lo que dura; el principal, todo
                visible: vid.lg !== null
                y: vid.height + (vid.uno ? 12 : 5); width: vid.uno ? vid.width : vid.width + 10; x: vid.uno ? 0 : -5
                opacity: fi.seg(fi.cuenta, 0.35 + 0.05 * vid.index, 0.7 + 0.05 * vid.index) * (1 - vid.k)
                Text { width: parent.width; horizontalAlignment: Text.AlignHCenter; elide: Text.ElideRight; color: fi.blanco; font.family: fi.letra
                    font.pixelSize: vid.uno ? 24 : 14; font.weight: Font.DemiBold
                    text: vid.uno ? vid.v.x || "" : (vid.v.x || "") + (vid.v.dur && vid.width > 130 ? "  ·  " + fi.mmss(vid.v.dur) : "") }
                Dato { visible: vid.uno; width: parent.width; horizontalAlignment: Text.AlignHCenter; elide: Text.ElideRight; text: fi.datosDe(vid.v, false); font.pixelSize: 16; color: fi.claro }
            }
            Column {
                visible: vid.lg === null
                y: vid.height + 10; width: Math.max(vid.width, 210); x: (vid.width - width) / 2
                opacity: fi.seg(fi.cuenta, 0.25 + 0.08 * vid.index, 0.6 + 0.08 * vid.index) * (1 - vid.k)
                Text { width: parent.width; horizontalAlignment: Text.AlignHCenter; elide: Text.ElideRight; text: vid.v.x || ""; color: fi.blanco
                    font.family: fi.letra; font.pixelSize: fi.filas === 2 ? 17 : 21; font.weight: Font.DemiBold }
                Dato { width: parent.width; horizontalAlignment: Text.AlignHCenter; elide: Text.ElideRight; text: fi.datosDe(vid.v, vid.w0 < 300); font.pixelSize: 15; color: fi.claro; lineHeight: 1.1 }
            }
        }
    }
    readonly property real k0: abre

    // ================================================================ LO QUE COSTÓ
    Row {
        id: costo
        anchors.horizontalCenter: parent.horizontalCenter; y: fi.mural ? 506 : 512
        visible: fi.mural || fi.filas === 1 && fi.altoV <= 356
        opacity: fi.seg(fi.cuenta, 0.5, 0.9)
        readonly property var t: fi.datos.totales || ({})
        Repeater {
            model: [{ "n": costo.t.juzgados || 0, "t": "cuadros miró el juez", "u": "cuadro miró el juez" },
                    { "n": costo.t.cambiados || 0, "t": "tomas cambió por otras mejores", "u": "toma cambió por otra mejor" },
                    { "n": costo.t.escuchados || 0, "t": "videos escuchó", "u": "video escuchó" },
                    { "n": costo.t.planos || 0, "t": "planos puso DaVinci", "u": "plano puso DaVinci" }].filter(function (d) { return d.n > 0 })
            Row {
                required property int index
                required property var modelData
                spacing: 9; rightPadding: 34
                Text { text: String(Math.round(modelData.n * fi.oc(fi.seg(fi.cuenta, 0.5, 1)))).replace(/\B(?=(\d{3})+$)/g, "."); color: fi.oro; font.family: fi.letra; font.pixelSize: 28; font.weight: Font.Bold; font.features: ({ "tnum": 1 }) }
                Dato { y: 13; text: modelData.n === 1 ? modelData.u : modelData.t; color: fi.claro }
            }
        }
    }

    // ================================================================ LA FIESTA
    Item {
        anchors.fill: parent; z: 3
        visible: fi.papel > 0 && fi.papel < 1
        Repeater {
            model: fi.vivo ? 54 : 0
            Rectangle {
                required property int index
                readonly property real a: Math.sin(index * 12.9898) * 43758.5453
                readonly property real r1: a - Math.floor(a)
                readonly property real b: Math.sin(index * 78.233) * 24634.6345
                readonly property real r2: b - Math.floor(b)
                readonly property real t: fi.seg(fi.papel, 0.10 * r1, 0.72 + 0.28 * r2)
                readonly property real va: -Math.PI * (0.10 + 0.80 * r1)              // hacia dónde salta y con qué fuerza
                readonly property real vf: 420 + 640 * r2
                x: 575 + Math.cos(va) * vf * 1.25 * t * (1.5 - 0.5 * t); y: 300 + Math.sin(va) * vf * 1.15 * t + 860 * t * t
                width: 6 + 6 * r2; height: 10 + 8 * r1; radius: 2; rotation: 360 * (r2 - 0.5) + 900 * (r1 - 0.5) * t
                color: index % 3 === 0 ? fi.blanco : index % 3 === 1 ? fi.oro : "#F3D58C"
                opacity: t <= 0 || t >= 1 ? 0 : Math.min(1, t * 14) * (1 - fi.seg(t, 0.62, 0.96))
            }
        }
    }
}
