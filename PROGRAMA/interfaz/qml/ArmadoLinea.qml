// (22-dic, mejora 2623) LA LÍNEA: el video armándose en DaVinci sobre la onda de SU canción. Cada toma cae en su sitio, con
// su duración y su imagen (la de donde empieza), nunca más rápido de lo que DaVinci va poniendo (`puestos`); el corte
// que cae en un golpe de la canción lleva su marca de oro. Cuando está entera se aleja, y mientras DaVinci pone la intro,
// los sonidos y los títulos, el video PASA a su velocidad real: el monitor cambia de toma cuando cambia el video. En las
// plantillas el plan se sabe minuto y medio antes de que DaVinci lo ponga: ese rato se ve el PLAN (sus tomas, tenues).
// Todo de `datosArmado` (datos_armado.py): lineas[actual], fotos[actual], puestos, hechos.
// Fluidez: la cámara mueve UN solo item; las tomas (64 como mucho, las que se ven) solo cambian de ancho al acercarse.
import QtQuick
import QtQuick.Effects

Item {
    id: ln
    property var pagina: null
    property bool toca: false
    readonly property bool vivo: !!pagina && pagina.vivo && toca
    readonly property string letra: pagina ? pagina.familia : "Segoe UI"
    readonly property var datos: pagina && pagina.datosArmado ? pagina.datosArmado : ({})
    readonly property color oro: "#E2B04F"
    readonly property color blanco: "#F4F5F5"
    readonly property color gris: "#A4AEB2"
    readonly property var tonos: ["#E2B04F", "#9FB7FF", "#E58FB5", "#8FD3B6", "#C9B6F2", "#F2A97E"]

    // (23-dic, mejora 2826) lo que DaVinci hace en ESTE momento con la línea, dicho por el armado al empezarlo
    readonly property var hace: datos.con && datos.con.m2826 === true && datos.haciendo && datos.haciendo.x ? datos.haciendo : null
    property int lleva: 0
    property double _hd: 0                     // cuándo empezó: con la ventana minimizada también cuenta
    onHaceChanged: { lleva = hace ? hace.s || 0 : 0; _hd = Date.now() - 1000 * lleva; reloj.restart() }
    Timer { id: reloj; interval: 1000; repeat: true; running: ln.vivo && ln.hace !== null; onTriggered: ln.lleva = Math.max(ln.lleva, Math.round((Date.now() - ln._hd) / 1000)) }
    readonly property string sigue: datos.planea ? String(datos.planea).replace(/^(\d)/, "del de $1").replace(/^Dron$/, "del de dron").replace(/^(?!del )/, "de ") : ""
    property string etq: ""
    property var l: null                        // la línea
    property var fotos: []
    readonly property var clips: l ? l.clips : []
    readonly property var caps: l && l.caps ? l.caps : []
    readonly property var vista: l && l.vista ? l.vista : []
    readonly property var encima: l && l.encima ? l.encima : null
    property real encT: 0                       // ms desde que se sabe qué lleva encima: cada sonido entra 40 ms después del de antes
    property bool _enc: false
    onEncimaChanged: { var si = encima !== null; if (si && !_enc) { if (vivo) encA.restart(); else { encA.stop(); encT = 9999 } } _enc = si }
    NumberAnimation { id: encA; target: ln; property: "encT"; from: 0; to: 2760; duration: 2760 }
    readonly property real dur: l ? Math.max(1, l.dur) : 60
    readonly property bool parado: !!l && !!l.vertical
    property int puestos: 0
    property string fase: ""                    // "" · llena · plan · entera · pasa
    property bool conPlan: false                // el plan ya se enseñó: las tomas que faltan se ven tenues
    property real planF: 0
    readonly property bool puesta: van >= clips.length && clips.length > 0
    readonly property int nTomas: l && l.tomas ? l.tomas : clips.length
    readonly property bool ocupa: l !== null && clips.length > 0
    readonly property bool ocupado: fase === "llena" && van < clips.length
    readonly property string luz: _luz
    property string _luz: ""
    property double _luzT: 0

    readonly property real an: 1150             // el ancho a la vista
    property int van: 0
    property int nGolpe: 0
    property int nLenta: 0
    property real t: 0
    property real cam: 0
    property real pps: 82                       // puntos por segundo
    property int ahoraC: -1                     // la toma del monitor
    property int capK: -1
    property real capA: 0                       // dónde está escrito el capítulo de ahora: los de al lado no lo pisan
    property real capAn: 0
    property real pulso: 0

    function mmss(s) { s = Math.max(0, Math.floor(s)); return Math.floor(s / 60) + ":" + ("0" + s % 60).slice(-2) }
    function seg(v, a, b) { return Math.max(0, Math.min(1, (v - a) / (b - a))) }
    function oc(v) { return 1 - Math.pow(1 - v, 3) }
    // el plano que se ve antes (-1) o después (1) de ese: por la vista, no por su lugar en la lista
    function vecina(i, d) {
        if (i < 0) return -1
        for (var k = 0; k < vista.length; k++) if (vista[k][2] === i) return vista[k + d] ? vista[k + d][2] : -1
        return i + d
    }
    function tonoCap(k) { return tonos[((k % tonos.length) + tonos.length) % tonos.length] }
    function fotoDe(i) { return i >= 0 && i < clips.length ? (fotos[i] || (pagina ? pagina.fotoDe(clips[i].n) : "")) : "" }

    // ---------------------------------------------------------------- lo que llega
    onDatosChanged: _mira()
    onTocaChanged: if (toca) Qt.callLater(_vuelve); else paso.stop()          // («vivo» se entera después que «toca»)
    function _vuelve() {
        if (!toca) return
        if (fase === "llena") paso.restart()
        else if (puestos > 0 && !puesta) _yaPone()
    }
    function _mira() {
        var e = datos.actual || "", L = e && datos.lineas ? datos.lineas[e] : null
        if (!L) { if (!datos.lineas && l) { _para(); l = null; etq = ""; fase = ""; fotos = [] } return }
        var f = datos.fotos ? datos.fotos[e] : null
        if (e !== etq || !l) _empieza(e, L, f || [])
        else {
            if (L !== l) {                             // la misma línea con más: su onda, o ya lista con todo encima
                var toda = puesta
                l = L
                if (toda) { van = L.clips.length; _kv = -1; if (fase === "entera") ahoraC = -1 }
                _reparte(true)
            }
            if (f && f !== fotos) { fotos = f; if (ahoraC >= 0) mon.url = fotoDe(ahoraC) }
        }
        puestos = datos.puestos || 0
        if (puestos > 0 && !puesta && (fase === "plan" || fase === "pasa") && toca) _yaPone()
        if (fase === "llena" && toca && !paso.running) paso.restart()
        var h = datos.hechos || []
        for (var i = 0; i < h.length; i++) if (h[i].id > _hechoId) { _hechoId = h[i].id; _dice(h[i]) }
    }
    function _para() { paso.stop(); tA.stop(); zoomA.stop(); camA.stop(); descansa.stop(); planA.stop() }
    function _empieza(e, L, f) {
        _para()
        etq = e; van = 0; conPlan = false; planF = 0; _nada = 0; nGolpe = 0; nLenta = 0; t = 0; ahoraC = -1; capK = -1; fotos = f; hechosV = [null, null, null, null]; hechoN = 0
        pps = an / Math.min(14, Math.max(6, L.dur)); cam = 0
        _enc = false
        l = L; fase = "llena"
        _reparte(true)
        if (toca) paso.restart()
    }

    // ---------------------------------------------------------------- 1. se llena, al paso de DaVinci
    Timer { id: paso; repeat: true; interval: Math.max(34, Math.min(ln.dur > 100 ? 170 : 140, 7600 / Math.max(1, ln.clips.length))); onTriggered: ln._pon() }
    function _pon() {
        var tope = Math.min(puestos, clips.length), cuantos = Math.max(1, Math.ceil(clips.length * paso.interval / 9000))
        if (van < tope) {
            var hasta = Math.min(tope, van + cuantos)
            for (var i = van; i < hasta; i++) { nGolpe += clips[i].g ? 1 : 0; nLenta += clips[i].l ? 1 : 0 }
            van = hasta
            var u = clips[van - 1]
            _capitulo(u.c)
            if (van === 1 || van % 3 === 0 || van === clips.length || clips[van - 1].b - clips[van - 1].a > 3) _monitor(van - 1, false)
            var meta = Math.max(0, Math.min(Math.max(0, dur - an / pps), u.b - 0.74 * an / pps))
            if (Math.abs(meta - cam) > 0.02) {
                if (vivo) { camA.to = meta; camA.restart() } else cam = meta
            }
        }
        else if (van === 0 && !conPlan && ++_nada * paso.interval > 1500) _plan()       // se sabe el plan y DaVinci aún no lo pone
        if (puesta) { paso.stop(); _entera() }
    }
    property int _nada: 0

    // ---- el plan, antes de que DaVinci lo ponga: entero, tenue, y pasa como va a quedar
    function _plan() {
        paso.stop()
        conPlan = true
        fase = "plan"
        nGolpe = 0; nLenta = 0
        for (var i = 0; i < clips.length; i++) { nGolpe += clips[i].g ? 1 : 0; nLenta += clips[i].l ? 1 : 0 }
        capK = 0
        _monitor(0, false)
        if (vivo) { planF = 0; planA.restart() } else planF = 1
        _zoom(an / Math.min(dur, 200), 0)
        descansa.interval = 3600; descansa.restart()
    }
    NumberAnimation { id: planA; target: ln; property: "planF"; from: 0; to: 1; duration: 1500 }
    function _yaPone() {
        _para()
        planF = 1; van = 0; nGolpe = 0; nLenta = 0
        fase = "llena"
        _zoom(an / Math.min(14, Math.max(6, dur)), 0)
        paso.restart()
    }
    NumberAnimation { id: camA; target: ln; property: "cam"; duration: 420; easing.type: Easing.OutCubic }
    onCamChanged: if (clips.length > 64) _reparte(false)

    // ---------------------------------------------------------------- 2. entera
    function _entera() {
        fase = "entera"
        _zoom(an / Math.min(dur, 200), 0)
        descansa.interval = 3400; descansa.restart()
    }
    Timer { id: descansa; onTriggered: if (ln.fase === "entera" || ln.fase === "plan") ln._pasa(); else if (ln.fase === "pasa") { if (ln.puesta) ln._entera(); else ln._plan() } }
    function _zoom(p, c) {
        camA.stop(); zoomA.stop()
        if (vivo) { zP.to = p; zC.to = c; zoomA.restart() } else { pps = p; cam = c }
    }
    ParallelAnimation {
        id: zoomA
        NumberAnimation { id: zP; target: ln; property: "pps"; duration: 1000; easing.type: Easing.InOutCubic }
        NumberAnimation { id: zC; target: ln; property: "cam"; duration: 1000; easing.type: Easing.InOutCubic }
        onStopped: if (ln.clips.length > 64) ln._reparte(false)
    }

    // ---------------------------------------------------------------- 3. pasa, a su velocidad
    property int _kv: -1
    property int _kg: -1
    function _pasa() {
        if (!vivo || vista.length < 2) return                 // con menos movimiento, se queda entera
        fase = "pasa"
        _kv = -1; _kg = -1; t = 0
        _zoom(an / Math.min(20, dur), 0)
        tA.from = 0; tA.to = dur; tA.duration = dur * 1000; tA.restart()
    }
    NumberAnimation { id: tA; target: ln; property: "t"; paused: running && !ln.vivo; onFinished: if (ln.fase === "pasa") descansa.restart() }
    onTChanged: {
        if (fase !== "pasa") return
        var v = vista, k = _kv
        while (k + 1 < v.length && v[k + 1][0] <= t) k++
        if (k !== _kv) { _kv = k; if (k >= 0) { _capitulo(clips[v[k][2]] ? clips[v[k][2]].c : -1); _monitor(v[k][2], true) } }
        var g = l.golpes || [], j = _kg
        while (j + 1 < g.length && g[j + 1] <= t) j++
        if (j !== _kg) { _kg = j; if (j >= 0) late.restart() }
        if (!zoomA.running) cam = Math.max(0, Math.min(Math.max(0, dur - an / pps), t - 0.36 * an / pps))
    }
    NumberAnimation { id: late; target: ln; property: "pulso"; from: 1; to: 0; duration: 420; easing.type: Easing.OutCubic }

    function _capitulo(c) {
        for (var i = 0; i < caps.length; i++) if (caps[i].k === c) { if (i !== capK) capK = i; return }
    }
    function _monitor(i, corte) {
        ahoraC = i
        mon.funde = corte ? (_funde(clips[i] ? clips[i].a : 0) ? 420 : 0) : 160
        mon.url = fotoDe(i)
        var d = Date.now()
        if (d - _luzT > 4200 && mon.url) { _luzT = d; _luz = mon.url }
    }
    // ¿ahí el video pasa fundiéndose? (las transiciones que puso DaVinci, cuando la línea ya está lista)
    function _funde(s) {
        var x = encima ? encima.trans : null
        if (x) for (var i = 0; i < x.length; i++) if (Math.abs(x[i][0] - s) < 0.3) return true
        return false
    }

    // ---- lo que se pone encima, con su nombre
    property int _hechoId: 0
    property var hechosV: [null, null, null, null]
    property int hechoN: 0
    property real hechoF: 1
    NumberAnimation { id: hechoA; target: ln; property: "hechoF"; from: 0; to: 1; duration: 420; easing.type: Easing.OutCubic }
    function _dice(h) {
        var v = hechosV.slice(); v[hechoN % 4] = h; hechosV = v; hechoN++
        if (vivo) hechoA.restart(); else hechoF = 1
    }

    // ---- las tomas a la vista (64 sitios): con más, cada sitio se queda con la suya mientras se vea
    property var sitios: []
    function _reparte(todo) {
        var n = clips.length, i, k
        if (n <= 64) { if (todo) { var s = []; for (i = 0; i < n; i++) s.push(i); sitios = s } return }
        var a = cam - 1, b = cam + an / pps + 1, van0 = {}, s2 = todo ? [] : sitios.slice(), libres = [], cambio = todo
        while (s2.length < 64) s2.push(-1)
        for (k = 0; k < 64; k++) {
            i = s2[k]
            if (i >= 0 && i < n && clips[i].b > a && clips[i].a < b) van0[i] = true; else { if (i !== -1) cambio = true; s2[k] = -1; libres.push(k) }
        }
        for (i = 0; i < n && libres.length; i++)
            if (!van0[i] && clips[i].b > a && clips[i].a < b) { s2[libres.shift()] = i; cambio = true }
        if (cambio) sitios = s2
    }

    component Dato: Text { color: ln.gris; font.family: ln.letra; font.pixelSize: 15 }

    // ================================================================ EL MONITOR
    Item {
        id: monitor
        x: ln.parado ? 184 : 0; y: 14; width: ln.parado ? 184 : 576; height: ln.parado ? 327 : 324
        // sin el cuadro de esa toma (su archivo ya no está), a los 0,6 s se retira: ni un hueco negro ni la toma de antes
        property bool falta: false
        opacity: falta ? 0 : 1
        Behavior on opacity { enabled: ln.vivo; NumberAnimation { duration: 240 } }
        Timer { interval: 600; running: ln.toca && mon.url === ""; onTriggered: monitor.falta = true }
        Connections { target: mon; function onUrlChanged() { if (mon.url !== "") monitor.falta = false } }
        RectangularShadow {
            anchors.fill: parent; radius: 18; blur: 46; spread: 2; color: ln.oro
            opacity: 0.10 + 0.34 * ln.pulso; visible: ln.fase === "pasa"
        }
        ArmadoCuadro {
            id: mon
            anchors.fill: parent; radio: 16; entera: ln.parado ? 0 : 1
            vivo: ln.vivo; funde: 160; acerca: ln.fase === "llena" ? 0 : 5200; cuanto: 1.09
            borde: 1.5 + ln.pulso; colorBorde: Qt.rgba(0.95 - 0.06 * ln.pulso, 0.96 - 0.27 * ln.pulso, 0.96 - 0.65 * ln.pulso, 0.22 + 0.6 * ln.pulso)
        }
        // el segundo del video
        Rectangle {
            x: 12; y: parent.height - 42; height: 30; radius: 9; color: "#B3080B0C"
            visible: ln.fase === "pasa" || ln.ahoraC >= 0         // (23-dic; VISTO con menos movimiento: «0:00» en el cuadro del final)
            width: horaM.implicitWidth + 22
            Text { id: horaM; anchors.centerIn: parent; color: ln.blanco; font.family: ln.letra; font.pixelSize: 16; font.weight: Font.DemiBold; font.features: ({ "tnum": 1 })
                text: ln.fase === "pasa" ? ln.mmss(ln.t) : ln.ahoraC >= 0 && ln.clips[ln.ahoraC] ? ln.mmss(ln.clips[ln.ahoraC].a) : "0:00" }
        }
        Rectangle {
            readonly property var c: ln.clips[ln.ahoraC]
            readonly property string que: !c ? "" : c.v ? "en vivo" : c.l ? "cámara lenta" : ""
            x: ln.parado ? 12 : parent.width - width - 12; y: parent.height - (ln.parado ? 78 : 42)      // (de pie no caben los dos en un renglón)
            height: 30; radius: 9; color: "#B3080B0C"; visible: que !== "" && ln.fase !== "llena"
            width: queM.implicitWidth + 22
            Text { id: queM; anchors.centerIn: parent; text: parent.que; color: ln.oro; font.family: ln.letra; font.pixelSize: 15; font.weight: Font.DemiBold }
        }
    }
    // el vertical, con la toma de antes y la que sigue a los lados
    Repeater {
        model: ln.parado ? 2 : 0
        ArmadoCuadro {
            required property int index
            readonly property int cual: ln.vecina(ln.ahoraC, index ? 1 : -1)
            x: index ? 384 : 18; y: 44; width: 150; height: 267; radio: 13; vivo: ln.vivo; funde: 200; luz: 0.38
            url: ln.fase === "llena" && index ? "" : ln.fotos.length ? ln.fotoDe(cual) : ""
            opacity: hay && (cual >= 0 && cual < ln.clips.length) ? 1 : 0
            Behavior on opacity { enabled: ln.vivo; NumberAnimation { duration: 200 } }
        }
    }

    // ================================================================ QUÉ ES
    Item {
        x: 612; y: 14; width: 538; height: 330
        Dato { y: -4; text: ln.l ? String(ln.l.nombre) : ""; color: ln.blanco; font.pixelSize: 18; font.weight: Font.DemiBold; width: ln.hace || ln.sigue !== "" ? 150 : 330; elide: Text.ElideRight }
        Dato { x: 538 - width; y: -2; color: ln.hace ? ln.oro : "#C9D2D5"; width: Math.min(implicitWidth, ln.hace || ln.sigue !== "" ? 376 : 538); elide: Text.ElideRight
            text: ln.hace ? ln.hace.x + (ln.lleva >= 5 ? "  ·  " + ln.mmss(ln.lleva) : "") : ln.fase === "llena" ? "DaVinci pone cada toma" : ln.conPlan && !ln.puesta ? "el plan: así va a quedar"
                : ln.encima !== null ? (ln.sigue !== "" ? "así quedó  ·  ahora elige las tomas " + ln.sigue : "así quedó") : "así va quedando" }
        // el capítulo: el de antes sube y se apaga, el nuevo entra
        Item {
            id: titulo
            y: 22; width: 538; height: 62; clip: true
            readonly property string cual: ln.caps[ln.capK] ? String(ln.caps[ln.capK].t) : ""
            property string viejo: ""
            property string nuevo: ""
            property real f: 1
            onCualChanged: { if (cual === nuevo) return; viejo = nuevo; nuevo = cual; if (ln.vivo && viejo !== "") { tituloA.restart() } else f = 1 }
            NumberAnimation { id: tituloA; target: titulo; property: "f"; from: 0; to: 1; duration: 420; easing.type: Easing.OutCubic }
            Text { x: 18; y: -34 * titulo.f; opacity: 1 - titulo.f; visible: opacity > 0.01; text: titulo.viejo; width: 520; elide: Text.ElideRight
                color: ln.blanco; font.family: ln.letra; font.pixelSize: 46; font.weight: Font.Bold }
            Text { x: 18; y: 34 * (1 - titulo.f); opacity: titulo.f; text: titulo.nuevo; width: 520; elide: Text.ElideRight
                color: ln.blanco; font.family: ln.letra; font.pixelSize: 46; font.weight: Font.Bold }
            Rectangle { y: 10; width: 5; height: 44; radius: 2.5; color: ln.tonoCap(ln.capK)
                Behavior on color { enabled: ln.vivo; ColorAnimation { duration: 320 } } }
        }
        Dato {
            x: 18; y: 84; width: 520; height: 54; wrapMode: Text.WordWrap; maximumLineCount: 2; elide: Text.ElideRight; font.pixelSize: 18; color: "#C9D2D5"
            readonly property var c: ln.clips[ln.ahoraC]
            text: ln.fase !== "llena" && c && c.x ? c.x : ln.caps[ln.capK] ? ln.caps[ln.capK].x : ""
        }
        Row {
            id: tresN
            y: 146; spacing: 0
            readonly property var datosN: [{ "n": ln.fase === "llena" ? Math.min(ln.van, ln.nTomas) : ln.nTomas, "t": ln.fase === "llena" ? "de " + ln.nTomas + " tomas" : ln.conPlan && !ln.puesta ? "tomas elegidas" : "tomas en su sitio", "ve": true },
                // (la cuenta del armado: de una canción larga aquí solo llegan sus primeros golpes, y con ellos salían 7 de 104)
                { "n": ln.fase === "llena" ? ln.nGolpe : ln.l ? ln.l.alGolpe : 0, "t": ln.l && ln.l.alGolpe === 1 ? "corte al ritmo" : "cortes al ritmo",
                  "ve": !!ln.l && ln.l.alGolpe > 0 && (ln.fase !== "llena" || ln.l.alGolpe === ln.l.marcas) },
                { "n": ln.nLenta, "t": "en cámara lenta", "ve": ln.nLenta > 0 }]
            Repeater {
                model: 3                      // (la cuenta, no la lista: con cada toma se rehacían los tres)
                Item {
                    required property int index
                    readonly property var modelData: tresN.datosN[index]
                    width: 180; height: 84; visible: modelData.ve
                    Text { text: modelData.n; color: index === 1 ? ln.oro : ln.blanco; font.family: ln.letra; font.pixelSize: 50; font.weight: Font.Bold; font.features: ({ "tnum": 1 }) }
                    Dato { x: 2; y: 60; text: modelData.t }
                }
            }
        }
        Dato {
            x: 2; y: 246; width: 536; elide: Text.ElideRight; color: ln.blanco; font.pixelSize: 16; font.weight: Font.DemiBold; visible: text !== ""
            text: !ln.l ? "" : (ln.l.cancion ? ln.l.cancion : "") + (ln.l.bpm ? (ln.l.cancion ? "  ·  " : "") + ln.l.bpm + " golpes por minuto" : "")
        }
        Item {
            x: 2; y: 276; width: 536; height: 58; clip: true
            Repeater {
                model: 4
                Item {
                    required property int index
                    readonly property int edad: ((ln.hechoN - 1 - index) % 4 + 4) % 4
                    readonly property var h: ln.hechosV[index]
                    y: 28 * edad - 28 * (1 - ln.hechoF); width: 536; height: 28; visible: !!h && edad < 3
                    opacity: edad === 0 ? ln.hechoF : edad === 1 ? 1 - 0.45 * ln.hechoF : 0.55 * (1 - ln.hechoF)
                    Rectangle { y: 7; width: 9; height: 9; radius: 4.5; color: ln.oro }
                    Dato { x: 20; width: 510; elide: Text.ElideRight; font.pixelSize: 16; color: ln.blanco
                        text: !parent.h ? "" : (parent.h.k === "momento" ? "Sonido para " : "") + parent.h.x + (parent.h.a > 0 ? "  ·  " + ln.mmss(parent.h.a) : "") }
                }
            }
        }
    }

    // ================================================================ LAS PISTAS
    Item {
        id: pistas
        y: 364; width: 1150; height: 206; clip: true
        Item {
            id: rollo
            x: -ln.cam * ln.pps; width: ln.dur * ln.pps; height: parent.height

            // la regla: una marca cada 2, 5, 10, 30 o 60 s, según lo cerca que esté
            readonly property real cada: ln.pps > 60 ? 2 : ln.pps > 26 ? 5 : ln.pps > 11 ? 10 : ln.pps > 5 ? 30 : 60
            readonly property int base: Math.floor(ln.cam / cada)
            readonly property int ult: Math.floor((ln.cam + ln.an / ln.pps) / cada)
            Repeater {
                model: 26
                Item {
                    required property int index
                    readonly property int n: rollo.base + ((index - rollo.base) % 26 + 26) % 26
                    readonly property real s: n * rollo.cada
                    x: s * ln.pps; visible: s < ln.dur - 0.2 * rollo.cada
                    Rectangle { y: 3; width: 1; height: 12; color: "#40FFFFFF" }
                    // (23-dic: el primero y el último, enteros o nada: salía «:00» y «0:2» en las orillas)
                    Text { x: 5; y: -1; text: ln.mmss(parent.s); color: "#8C979B"; font.family: ln.letra; font.pixelSize: 12; font.features: ({ "tnum": 1 })
                        visible: (parent.n !== rollo.base || (ln.cam - parent.s) * ln.pps < 5) && (parent.n !== rollo.ult || (ln.cam - parent.s) * ln.pps + ln.an > 5 + width) }
                }
            }

            // ---- las tomas (22-dic, MEDIDO: los 64 sitios, las marcas y los sonidos se crean con la escena, antes de que le toque;
            // al llegar cada línea costaban 20 ms de golpe)
            Repeater {
                model: 64
                Item {
                    id: cl
                    required property int index
                    readonly property int i: index < ln.sitios.length ? ln.sitios[index] : -1
                    readonly property var c: i >= 0 && i < ln.clips.length ? ln.clips[i] : null
                    readonly property bool puesta: !!c && i < ln.van
                    // su imagen se pide poco antes de que caiga (o de que asome en el plan): las 40 a la vez eran un cuadro de 30 ms
                    readonly property bool pide: !!c && (ln.fase === "llena" && !ln.conPlan ? i < ln.van + 6 : ln.fase !== "plan" || i < 6 + 1.8 * ln.planF * ln.clips.length)
                    property real cae: 0
                    property int _de: -1
                    onPuestaChanged: _ver()
                    onIChanged: _ver()
                    Component.onCompleted: _ver()
                    function _ver() {
                        if (!puesta) { caeA.stop(); cae = 0; return }
                        if (cae >= 1 && _de === i) return
                        _de = i
                        if (ln.vivo && ln.fase === "llena") { cae = 0; caeA.restart() } else { caeA.stop(); cae = 1 }
                    }
                    NumberAnimation { id: caeA; target: cl; property: "cae"; from: 0; to: 1; duration: 380; easing.type: Easing.OutCubic }
                    readonly property bool arriba: !!c && c.p > 1
                    readonly property real plana: ln.conPlan && !!c && !puesta ? ln.oc(ln.seg(ln.planF, 0.6 * i / Math.max(1, ln.clips.length), 0.6 * i / Math.max(1, ln.clips.length) + 0.4)) : 0
                    x: c ? c.a * ln.pps : 0; y: 24 + (arriba ? 0 : 8) - (ln.conPlan ? (puesta ? 0 : 16 * (1 - plana)) : 54 * (1 - cae))
                    width: c ? Math.max(1.5, (c.b - c.a) * ln.pps - (ln.pps > 12 ? 2 : 0.6)) : 0; height: arriba ? 60 : 74
                    z: arriba ? 2 : 1
                    visible: cae > 0.01 || plana > 0.01; opacity: puesta ? (ln.conPlan ? 0.5 + 0.5 * cae : Math.min(1, cae * 1.5)) : 0.5 * plana
                    scale: ln.conPlan && puesta ? 1 + 0.14 * (1 - cae) : 1
                    ArmadoMini {
                        anchors.fill: parent; radio: Math.min(7, parent.width / 2.2)
                        url: cl.pide ? ln.fotos[cl.i] || (ln.pagina ? ln.pagina.fotoDe(cl.c.n) : "") : ""
                        borde: cl.i === ln.ahoraC && ln.fase === "pasa" ? 2.5 : 1
                        colorBorde: cl.i === ln.ahoraC && ln.fase === "pasa" ? "#FFFFFFFF" : "#26FFFFFF"
                        luz: ln.fase === "pasa" && cl.i !== ln.ahoraC ? 0.62 : 0.96
                    }
                    Rectangle { x: 3; y: parent.height - 6; width: Math.max(0, parent.width - 6); height: 3; radius: 1.5; color: ln.tonoCap(cl.c ? cl.c.c : 0) }
                    // el corte que cae en el golpe de la canción
                    Rectangle { visible: !!cl.c && !!cl.c.g; x: -5; y: (cl.arriba ? 92 : 84) - 4 + 0; width: 9; height: 9; rotation: 45; radius: 2; color: ln.oro
                        scale: ln.pps > 12 ? 1 + 1.3 * (1 - cl.cae) : 0.62 }
                }
            }

            // ---- la canción
            Item {
                id: cancion
                y: 118; width: parent.width; height: 62
                readonly property var o: ln.l && ln.l.onda ? ln.l.onda : null
                readonly property var compases: ln.l && ln.l.compases ? ln.l.compases : []
                // de cerca, la onda de un video largo (un píxel por segundo) no se lee: sus primeros minutos tienen la suya
                readonly property var cerca: o && o.cerca ? o.cerca : []
                readonly property bool deCerca: cerca.length > 0 && ln.pps > 12 && ln.cam + ln.an / ln.pps <= cerca[cerca.length - 1].b
                component Onda: Item {
                    id: on
                    property string cual: "gris"
                    readonly property bool lista: toda.status === Image.Ready
                    width: cancion.width; height: cancion.height
                    Image { id: toda; anchors.fill: parent; visible: !cancion.deCerca; source: cancion.o ? cancion.o[on.cual] : ""; asynchronous: true; mipmap: true }
                    Repeater {
                        model: cancion.cerca
                        Image { required property var modelData; visible: cancion.deCerca; asynchronous: true; mipmap: true; source: modelData[on.cual]
                            x: modelData.a * ln.pps; width: (modelData.b - modelData.a) * ln.pps; height: on.height }
                    }
                }
                Onda { opacity: lista ? 0.5 : 0; Behavior on opacity { enabled: ln.vivo; NumberAnimation { duration: 500 } } }
                Item {
                    height: parent.height; clip: true
                    width: Math.max(0, Math.min(parent.width, (ln.fase === "pasa" ? ln.t : ln.van > 0 && ln.clips[ln.van - 1] ? ln.clips[ln.van - 1].b : 0) * ln.pps))
                    Behavior on width { enabled: ln.vivo && ln.fase === "llena"; NumberAnimation { duration: 300; easing.type: Easing.OutCubic } }
                    Onda { cual: "oro" }
                }
                // los compases
                Repeater {
                    model: 140
                    Rectangle { required property int index; readonly property bool hay: index < cancion.compases.length
                        x: hay ? cancion.compases[index] * ln.pps : 0; y: 0; width: 1; height: 62; color: "#26FFFFFF"; visible: hay && ln.pps > 3 }
                }
            }

            // ---- los sonidos y las voces que lleva encima (cuando la línea ya está lista)
            Repeater {
                model: 60
                Rectangle {
                    required property int index
                    readonly property var s: ln.encima && index < ln.encima.sfx.length ? ln.encima.sfx[index] : null
                    readonly property real f: s ? ln.oc(ln.seg(ln.encT, 40 * index, 40 * index + 360)) : 0
                    visible: f > 0.004
                    x: s ? s.a * ln.pps : 0; y: 188 + 14 * (1 - f); height: 10; radius: 5; opacity: f * 0.95
                    width: s ? Math.max(5, (Math.min(ln.dur, s.b) - s.a) * ln.pps - 2) : 0
                    color: !s || s.k === "golpe" ? "#F4F5F5" : s.k === "whoosh" || s.k === "riser" ? "#9FB7FF" : s.k === "ambiente" ? "#5B676C" : "#E58FB5"
                }
            }
            Repeater {
                model: 20
                Rectangle { required property int index; readonly property var s: ln.encima && index < ln.encima.voces.length ? ln.encima.voces[index] : null
                    visible: !!s; x: s ? s.a * ln.pps : 0; y: 188; height: 10; radius: 5; width: s ? Math.max(5, (s.b - s.a) * ln.pps - 2) : 0; color: ln.oro }
            }
        }
        // por dónde va
        Rectangle {
            visible: ln.fase === "pasa"
            x: (ln.t - ln.cam) * ln.pps - 1; y: 6; width: 2; height: 196; color: "#FFFFFF"
            Rectangle { x: -5; y: -4; width: 12; height: 12; radius: 6; color: ln.oro; scale: 1 + 0.7 * ln.pulso }
        }
    }

    // ================================================================ TODO EL VIDEO, por capítulos
    Item {
        y: 586; width: 1150; height: 40
        Repeater {
            model: Math.max(16, ln.caps.length)
            Item {
                required property int index
                readonly property var modelData: index < ln.caps.length ? ln.caps[index] : ({ "a": 0, "b": 0, "k": 0, "t": "" })
                visible: index < ln.caps.length
                x: modelData.a / ln.dur * 1150; width: Math.max(3, (modelData.b - modelData.a) / ln.dur * 1150 - 3); height: 40
                readonly property bool lleno: ln.fase !== "llena" || (ln.van > 0 && !!ln.clips[ln.van - 1] && ln.clips[ln.van - 1].b > modelData.a + 0.05)
                Rectangle { width: parent.width; height: 6; radius: 3; color: ln.tonoCap(modelData.k); opacity: parent.lleno ? (index === ln.capK ? 1 : 0.5) : 0.16
                    Behavior on opacity { enabled: ln.vivo; NumberAnimation { duration: 300 } } }
                Text {                           // (23-dic) entero o nada («El resu…», «Los prepa…»); el de ahora siempre, y tapa al que pise
                    id: capT
                    readonly property bool es: index === ln.capK
                    y: 12; text: modelData.t; x: es ? Math.max(-parent.x, Math.min(0, 1150 - parent.x - implicitWidth)) : 0
                    visible: es || (implicitWidth <= parent.width + 2 && !(parent.x < ln.capA + ln.capAn + 14 && parent.x + implicitWidth > ln.capA - 10))
                    color: es ? ln.blanco : "#8C979B"; font.family: ln.letra; font.pixelSize: 13; font.weight: es ? Font.DemiBold : Font.Normal
                    onEsChanged: _dice(); onImplicitWidthChanged: _dice(); Component.onCompleted: _dice()
                    function _dice() { if (es) { ln.capA = parent.x + x; ln.capAn = implicitWidth } }
                }
            }
        }
        Rectangle { visible: ln.fase === "pasa"; x: ln.t / ln.dur * 1150 - 6; y: -3; width: 12; height: 12; radius: 6; color: "#FFFFFF" }
    }
}
