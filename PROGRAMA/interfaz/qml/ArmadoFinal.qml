// (22-dic, mejora 2627) EL FINAL: el estreno. El video terminado crece hasta llenar la escena y pasan sus cuadros (sacados del archivo YA
// hecho, con su intro y sus títulos) al golpe de su propia canción. (24-dic, la persona: «menos texto es mejor, en vez de texto motion
// graphics») Ni títulos ni cifras: un destello corto, el nombre del evento en su letra de invitación sobre tu video, en grande, y detrás de
// él se abren en abanico los demás que salieron. Cómo se llama y cuánto dura cada uno lo dicen las tarjetas de la derecha.
// De `datosArmado`: final {cuadros, limpio, golpe, vertical, ancho, alto}, rotulo, fotos, lineas.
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
    readonly property var datos: pagina && pagina.datosArmado ? pagina.datosArmado : ({})
    readonly property color oro: "#E2B04F"
    readonly property color blanco: "#F4F5F5"

    readonly property var todos: datos.final ? datos.final : []
    // el principal primero (horizontal antes que vertical); siete como mucho a la vista (con la mejora 2829 apagada, solo él)
    // (el orden de JavaScript aquí no respeta los empates —VISTO: salía de principal la Horizontal 2 y no el de 30 min—: se filtra)
    readonly property var videos: todos.filter(function (v) { return !v.vertical }).concat(todos.filter(function (v) { return !!v.vertical })).slice(0, datos.con && datos.con.m2829 === false ? 1 : 7)
    readonly property bool pie: videos.length > 0 && razon(videos[0]) < 1
    readonly property bool ocupa: videos.length > 0 && cuadrosDe(videos[0]).length > 0
    readonly property bool ocupado: false
    property string luz: ""
    property real abre: 0                    // 1 = el principal llena la escena · 0 = en su sitio, con los demás detrás
    property real nace: 1
    property real sale: 1                    // los demás se abren
    property bool unidas: false               // (25-dic) sus tomas se juntan en él (Trabajo._junta)
    property bool corre: false               // pasan los cuadros
    property real brilla: 1                  // el destello (0 -> 1)

    function mix(a, b, f) { return a + (b - a) * f }
    function seg(v, a, b) { return Math.max(0, Math.min(1, (v - a) / (b - a))) }
    function oc(v) { return 1 - Math.pow(1 - v, 3) }
    function razon(v) { return v.ancho && v.alto ? v.ancho / v.alto : v.vertical ? 0.5625 : 1.7778 }
    // sus cuadros; si todavía no se leyeron del archivo, los de sus tomas (la intro no: ya trae su título), desde la que mejor abre
    function cuadrosDe(v) {
        if (v.cuadros && v.cuadros.length) return v.cuadros
        var fs = (datos.fotos || {})[v.e] || [], ts = tomasDe(v), out = [], i, k, de = -1
        if (!ts.length) return fs.filter(function (u) { return u }).slice(0, 1)
        for (i = 0; i < 9; i++) {
            k = ts[Math.floor((i + 0.5) * ts.length / 9)]
            if (out.indexOf(fs[k]) >= 0) continue
            out.push(fs[k])
            if (de < 0 && /\bbes(o|an|a|ando)\b|\bvals\b|primer baile|\bvotos?\b|\banillos?\b/i.test(_dice(v, k))) de = out.length - 1
        }
        return de > 0 ? out.slice(de).concat(out.slice(0, de)) : out
    }
    function tomasDe(v) {
        var fs = (datos.fotos || {})[v.e] || [], L = (datos.lineas || {})[v.e], c = L ? L.clips : [], ts = []
        for (var i = 0; i < fs.length; i++) if (fs[i] && !(c[i] && c[i].i)) ts.push(i)
        return ts
    }
    // de qué es esa toma: su capítulo y lo que dice su nombre
    function _dice(v, i) {
        var L = (datos.lineas || {})[v.e], c = L ? L.clips[i] : null, p = L && L.caps ? L.caps : []
        for (var k = 0; c && k < p.length; k++) if (p[k].k === c.c) return p[k].t + " " + c.n
        return c ? String(c.n) : ""
    }
    // (24-dic; VISTO en unos XV: «Mis XV» encima del «Mis XV años» que ya traía la intro) el nombre del evento solo va sobre una foto sin letras
    function sinLetras(v) { return v.cuadros && v.cuadros.length ? v.limpio === true : tomasDe(v).length > 0 }
    // el lugar de cada uno detrás del principal: uno a cada lado, y los que siguen asoman más arriba y más abajo
    function lugar(i) {
        var k = Math.floor((i - 1) / 2), izq = i % 2 === 1, v = videos[i], h = razon(v) < 1 ? 286 : 212, w = h * razon(v), g = 7 + 2 * k, r = g * Math.PI / 180
        var medio = (w * Math.cos(r) + h * Math.sin(r)) / 2 + 10, cx = pie ? Math.max(medio, 300 - 12 * k) : medio      // (girado, cabe entero)
        return ({ "x": (izq ? cx : 1150 - cx) - w / 2, "y": 282 + (k === 0 ? (videos.length > 3 ? 74 : 0) : k === 1 ? -110 : 0) - h / 2, "w": w, "h": h, "g": izq ? -g : g })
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
        ScriptAction { script: { fi.corre = true; destello.restart() } }
        ParallelAnimation {
            NumberAnimation { target: fi; property: "nace"; from: 0; to: 1; duration: 520; easing.type: Easing.InOutQuad }
            SequentialAnimation { PauseAnimation { duration: 420 } NumberAnimation { target: fi; property: "seVan"; from: 0; to: 1; duration: 420 } }
        }
        ScriptAction { script: { fi.viaje = null; estreno.restart() } }
    }
    readonly property bool lista: toca && ocupa
    onListaChanged: if (lista) _estrena(); else { arranca.stop(); forma.stop(); viaje = null; estreno.stop(); destello.stop(); corre = false }
    Connections { target: fi.pagina; ignoreUnknownSignals: true; function onRepetirFinal() { if (fi.lista) fi._estrena() } }
    function _estrena() {
        var c = cuadrosDe(videos[0])
        luz = c[0] || ""
        estreno.stop(); destello.stop(); forma.stop(); viaje = null
        if (!pagina || !pagina.vivo || !c.length) { abre = 0; nace = 1; sale = 1; brilla = 1; corre = false; return }      // («vivo» aún no se entera)
        unidas = !conDia && !!pagina.juntaria && pagina.juntaria()
        abre = 1; nace = 0; sale = 0; brilla = 1; junta = 0; seVan = 0; corre = false
        arranca.van = 0; arranca.restart()
    }
    // empieza cuando su primer cuadro ya se puede ver (cuatro segundos como mucho): si no, se estrenaba un hueco
    Timer { id: arranca; interval: 30; repeat: true; triggeredOnStart: true; property int van: 0
        onTriggered: if (++van > 130 || primera.status !== Image.Loading) { stop(); if (fi.conDia) forma.restart(); else { fi.corre = true; estreno.restart(); espera.restart() } } }
    // …y ya viene de camino: sus primeros cuadros y el de cada uno de los demás se leen mientras se masteriza
    Image { id: primera; visible: false; asynchronous: true; mipmap: true; source: fi.videos.length ? fi.cuadrosDe(fi.videos[0])[0] || "" : "" }
    Repeater { model: fi.videos.length ? fi.videos.length + 1 : 0
        Image { required property int index; visible: false; asynchronous: true; mipmap: true; source: index < 2 ? fi.cuadrosDe(fi.videos[0])[index + 1] || "" : fi.cuadrosDe(fi.videos[index - 1])[0] || "" } }
    Timer { id: espera; interval: fi.unidas ? fi.pagina.juntaMs + 280 : 1180; onTriggered: if (fi.lista) destello.restart() }
    SequentialAnimation {
        id: estreno
        PauseAnimation { duration: fi.nace === 1 ? 0 : fi.unidas ? fi.pagina.juntaMs : 900 }          // (25-dic) sus tomas se juntan (Trabajo._junta) y de ahí crece
        NumberAnimation { target: fi; property: "nace"; to: 1; duration: fi.nace === 1 ? 1 : 620; easing.type: Easing.OutBack; easing.overshoot: 0.9 }
        PauseAnimation { duration: fi.videos.length > 1 ? 3400 : 8000 }
        ParallelAnimation {
            NumberAnimation { target: fi; property: "abre"; from: 1; to: fi.videos.length > 1 ? 0 : 0.55; duration: 900; easing.type: Easing.InOutCubic }
            SequentialAnimation { PauseAnimation { duration: 340 } NumberAnimation { target: fi; property: "sale"; from: 0; to: 1; duration: 1100 } }
        }
        PauseAnimation { duration: 15000 }
        ScriptAction { script: fi.corre = false }
    }
    // el destello: una luz en el cuadro, un aro que se abre y unas chispas. Menos de un segundo
    NumberAnimation { id: destello; target: fi; property: "brilla"; from: 0; to: 1; duration: 950; onStarted: fiestaF.da() }
    Estallido { id: fiestaF; z: 0.6; x: 575 - width / 2; y: 284 - height / 2; width: 1500; height: width; n: 56; dura: 1500; vivo: fi.vivo; arriba: 284; abajo: 366; lados: 575 }      // (29-dic, 3260) detrás del video, por toda la página

    // ================================================================ EL DÍA SE VUELVE VIDEO
    Mosaico {
        width: 1150; height: 640; z: 1.5; visible: fi.conDia && fi.lista && opacity > 0.005; opacity: 1 - fi.seVan
        hojas: fi.conDia && fi.lista ? fi.delDia.mural : null; viaje: fi.viaje; vivo: fi.vivo      // (las hojas, desde que entra: suben mientras pasa el «Listo»)
        foto: fi.videos.length ? fi.cuadrosDe(fi.videos[0])[0] || "" : ""; retrato: fi.junta; donde: Qt.rect(80.8, 4, 988.4, 556)      // (_Obra.RETRATO)
    }

    // ================================================================ LOS VIDEOS
    readonly property real ra: videos.length ? razon(videos[0]) : 1.7778
    readonly property real h1: Math.min(556, 1150 / ra)        // el principal, en grande: hasta donde quepa
    readonly property real h0: Math.min(videos.length > 1 ? 440 : 500, 1000 / ra)      // …y en su sitio
    Repeater {
        model: fi.videos.length
        Item {
            id: vid
            required property int index
            readonly property var v: fi.videos[index] || ({})
            readonly property var cs: fi.cuadrosDe(v)
            readonly property bool uno: index === 0
            readonly property bool limpia: uno && fi.sinLetras(v)
            readonly property var lg: uno ? null : fi.lugar(index)
            // cada uno sale de detrás del principal y se abre a su lado, con un rebote corto
            readonly property real b: { var q = fi.seg(fi.sale, 0.07 * (index - 1), 0.07 * (index - 1) + 0.55); return uno ? 1 : q >= 1 ? 1 : 1 + 2.2 * Math.pow(q - 1, 3) + 1.2 * Math.pow(q - 1, 2) }
            width: uno ? fi.mix(fi.h0, fi.h1, fi.abre) * fi.ra : lg.w; height: uno ? fi.mix(fi.h0, fi.h1, fi.abre) : lg.h
            x: uno ? 575 - width / 2 : fi.mix(575 - width / 2, lg.x, b); y: uno ? fi.mix(62, 4, fi.abre) : fi.mix(284 - height / 2, lg.y, b)
            rotation: uno ? 0 : lg.g * b; z: uno ? 2 : 1 - 0.1 * index
            opacity: uno ? Math.min(1, fi.nace * (fi.unidas ? 4 : 1.4)) : fi.seg(fi.sale, 0.02, 0.12)
            scale: uno && !fi.conDia ? fi.mix(fi.unidas ? 0.26 : 0.80, 1, fi.nace) : 1
            visible: opacity > 0.01
            property int paso: 0
            // cada cuántos golpes de su canción cambia: lo más cerca de un segundo
            readonly property int cada: { var g = (v.golpe || 0.5) * 1000; return Math.round(g * Math.max(1, Math.round((uno ? 900 : 1300) / g))) }
            Timer { interval: vid.cada; repeat: true; running: fi.corre && fi.vivo && vid.cs.length > 1; onTriggered: vid.paso++ }
            RectangularShadow { anchors.fill: parent; radius: 18; blur: vid.uno ? 60 : 34; spread: vid.uno ? 3 : 1; color: vid.uno ? fi.oro : "#000000"; opacity: vid.uno ? 0.16 + 0.26 * fi.abre + 0.4 * (1 - fi.oc(fi.brilla)) : 0.6; visible: cuadroV.hay }
            ArmadoCuadro {
                id: cuadroV
                visible: hay
                anchors.fill: parent; radio: 18; vivo: fi.vivo && fi.corre; funde: 110; acerca: vid.cada + 260; cuanto: 1.05
                url: vid.cs.length ? vid.cs[vid.paso % vid.cs.length] : ""; luz: vid.uno ? 1 : 0.82
                borde: vid.uno ? 2.5 : 1.5; colorBorde: vid.uno ? "#E6E2B04F" : "#73FFFFFF"
            }
            // el estreno: el nombre del evento, sobre su propio video, en letra de invitación (ya viene dibujado: datos_armado._hace_rotulo)
            Item {
                visible: vid.uno && fi.rotulo !== null && vid.limpia && cuadroV.hay && opacity > 0.01; anchors.fill: parent
                opacity: fi.oc(fi.seg(fi.nace, 0.55, 1))
                Rectangle { anchors.bottom: parent.bottom; anchors.bottomMargin: 2; x: 2; width: parent.width - 4; height: Math.min(210, parent.height * 0.44); radius: 17
                    gradient: Gradient { GradientStop { position: 0; color: "#00040A0C" } GradientStop { position: 1; color: "#D9040A0C" } } }
                Image {
                    asynchronous: true; mipmap: true; source: fi.rotulo ? fi.rotulo.u : ""
                    readonly property real ke: fi.rotulo ? Math.min((parent.width - 60) / fi.rotulo.w, (fi.pie ? 1.1 : 1.9) * (0.8 + 0.2 * fi.abre)) : 1
                    width: fi.rotulo ? fi.rotulo.w * ke : 0; height: fi.rotulo ? fi.rotulo.h * ke : 0
                    x: (parent.width - width) / 2; y: parent.height - height - 22 + 20 * (1 - fi.oc(fi.seg(fi.nace, 0.5, 1)))
                }
            }
            // el destello
            Rectangle { visible: vid.uno && fi.brilla < 1; anchors.fill: parent; radius: 18; color: "#FFFFFF"; opacity: 0.85 * Math.pow(1 - fi.seg(fi.brilla, 0, 0.5), 2) * fi.seg(fi.brilla, 0, 0.04) }
        }
    }
    readonly property var rotulo: datos.rotulo && datos.rotulo.u ? datos.rotulo : null
    Item {
        anchors.fill: parent; z: 3; visible: fi.brilla > 0 && fi.brilla < 1
        Rectangle {
            readonly property real q: fi.oc(fi.brilla)
            x: 575 - width / 2; y: 282 - height / 2; width: fi.h1 * fi.ra + 190 * q; height: fi.h1 + 190 * q; radius: 18 + 60 * q; color: "transparent"; border.width: 3 - 2 * q; border.color: fi.oro; opacity: 0.9 * (1 - q)
        }
        Repeater {
            model: fi.vivo ? 26 : 0
            Rectangle {
                required property int index
                readonly property real a: Math.sin(index * 12.9898) * 43758.5453
                readonly property real r1: a - Math.floor(a)
                readonly property real b_: Math.sin(index * 78.233) * 24634.6345
                readonly property real r2: b_ - Math.floor(b_)
                readonly property real q: fi.oc(fi.seg(fi.brilla, 0.03 * r2, 0.7 + 0.3 * r1))
                readonly property real ang: 2 * Math.PI * (index + r1) / 26
                x: 575 + Math.cos(ang) * (fi.h1 * fi.ra / 2 - 20 + (90 + 190 * r2) * q) - width / 2; y: 282 + Math.sin(ang) * (fi.h1 / 2 - 14 + (60 + 120 * r2) * q) + 60 * q * q - height / 2
                width: 4 + 6 * r2; height: width; radius: width / 2; color: index % 3 ? fi.oro : fi.blanco; opacity: q <= 0 || q >= 1 ? 0 : 1 - q * q
            }
        }
    }
}
