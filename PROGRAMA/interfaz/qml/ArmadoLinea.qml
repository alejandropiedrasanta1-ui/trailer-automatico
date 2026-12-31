// (22-dic, mejora 2623) LA LÍNEA: el video armándose en DaVinci sobre la onda de SU canción. Cada toma cae en su sitio, con su duración y
// su imagen, nunca más rápido de lo que DaVinci va poniendo (`puestos`). Cuando está entera se aleja, y mientras DaVinci pone la intro, los
// sonidos y los títulos, el video PASA a su velocidad real en la pantalla. En las plantillas el plan se sabe minuto y medio antes de que
// DaVinci lo ponga: ese rato se ve el PLAN (sus tomas, tenues).
// (24-dic, la persona: «menos texto es mejor, en vez de texto motion graphics») La pantalla, el doble de grande y con el capítulo en una o
// dos palabras; a la derecha tres cuentas (tomas, cortes al ritmo, en cámara lenta); a la izquierda la canción, una nota que late a SU compás,
// y debajo lo que DaVinci va poniendo encima, cada cosa con su dibujo (la que está poniendo ahora, dando vueltas). El corte que cae en un
// golpe de la canción baja su rayo de oro hasta la onda. (Las Pistas son para el lector de pantalla: nada sale al pasar el ratón.)
// Todo de `datosArmado` (datos_armado.py): lineas[actual], fotos[actual], puestos, hechos, haciendo.
// Fluidez: la cámara mueve UN solo item; las tomas (64 como mucho, las que se ven) solo cambian de ancho al acercarse.
import QtQuick

Item {
    id: ln
    property var pagina: null
    property bool toca: false
    readonly property bool vivo: !!pagina && pagina.vivo && toca
    readonly property string letra: pagina ? pagina.familia : "Segoe UI"
    readonly property var datos: pagina && pagina.datosArmado ? pagina.datosArmado : ({})
    readonly property color oro: "#E2B04F"
    readonly property color blanco: "#F4F5F5"
    readonly property var tonos: ["E2B04F", "9FB7FF", "E58FB5", "8FD3B6", "C9B6F2", "F2A97E"]

    // (23-dic, mejora 2826) lo que DaVinci hace en ESTE momento con la línea, dicho por el armado al empezarlo
    readonly property string hace: datos.con && datos.con.m2826 === true && datos.haciendo && datos.haciendo.x ? String(datos.haciendo.x) : ""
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
    // (27-dic, mejora 3170) se le puede tapar un momento: ya está llena o, en una plantilla (el temblor se le quita antes de ponerla), ya enseñó su plan entero
    readonly property bool libre: ocupa && (puesta ? fase !== "llena" : conPlan && planF > 0.99)
    readonly property string luz: _luz
    property string _luz: ""
    property double _luzT: 0

    readonly property real an: 1150             // el ancho a la vista
    // los segundos que se ven mientras se llena: una docena de tomas (24-dic; VISTO en el de 30 min: con 14 s fijos cabía UNA toma)
    readonly property real ventana: Math.min(Math.max(6, dur), Math.max(14, Math.min(200, 12 * dur / Math.max(1, clips.length))))
    property int van: 0
    property int nGolpe: 0
    property int nLenta: 0
    property real t: 0
    property real cam: 0
    property real pps: 82                       // puntos por segundo
    property int ahoraC: -1                     // la toma de la pantalla
    property int capK: -1
    property real pulso: 0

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
        // (31-dic, VISTO) si le tocaba pasar mientras una escena la tapaba (ArmadoMomento), _pasa no hacía nada y al volver se quedaba quieta para siempre
        else if ((fase === "entera" || fase === "plan") && !descansa.running) { descansa.interval = 900; descansa.restart() }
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
            if (f && f !== fotos) {                    // llegaron imágenes
                fotos = f
                if (fase === "pasa" || van < 1) { if (ahoraC >= 0) mon.url = fotoDe(ahoraC) }
                else if (mon.url === "" || fase !== "llena") _monitor(Math.min(van, clips.length) - 1, false)
            }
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
        etq = e; van = 0; conPlan = false; planF = 0; _nada = 0; nGolpe = 0; nLenta = 0; t = 0; ahoraC = -1; capK = -1; fotos = f; capas = []; cayo_ = ({ "a": -1, "k": 0 })
        _enc = false
        l = L; fase = "llena"
        pps = an / ventana; cam = 0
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
            // (la pantalla, dos por segundo: que se alcancen a ver. A ocho por segundo era un parpadeo, y leerlas costaba más que la línea)
            if (van === 1 || van === clips.length || Date.now() - _monT > 460) { _monT = Date.now(); _monitor(van - 1, false) }
            var meta = Math.max(0, Math.min(Math.max(0, dur - an / pps), u.b - 0.74 * an / pps))
            if (Math.abs(meta - cam) > 0.02) {
                if (vivo) { camA.to = meta; camA.restart() } else cam = meta
            }
        }
        else if (van === 0 && !conPlan && ++_nada * paso.interval > 1500) _plan()       // se sabe el plan y DaVinci aún no lo pone
        if (puesta) { paso.stop(); _entera() }
    }
    property int _nada: 0
    property double _monT: 0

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
        _zoom(an / ventana, 0)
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
        if (j !== _kg) { _kg = j; if (j >= 0) { late.from = fuerte(g[j]) ? 1 : 0.6; late.restart() } }
        if (!zoomA.running) cam = Math.max(0, Math.min(Math.max(0, dur - an / pps), t - 0.36 * an / pps))
    }
    NumberAnimation { id: late; target: ln; property: "pulso"; from: 1; to: 0; duration: 420; easing.type: Easing.OutCubic }
    // el primer golpe de cada compás late más
    function fuerte(s) { var c = l && l.compases ? l.compases : []; for (var i = 0; i < c.length; i++) if (Math.abs(c[i] - s) < 0.06) return true; return c.length === 0 }
    // mientras no pasa, la canción late igual: a sus golpes por minuto
    Timer { interval: ln.l && ln.l.bpm ? Math.max(250, 60000 / ln.l.bpm) : 1000; repeat: true; running: ln.vivo && ln.fase !== "pasa" && !!ln.l && ln.l.bpm > 0; onTriggered: late.restart() }

    function _capitulo(c) {
        for (var i = 0; i < caps.length; i++) if (caps[i].k === c) { if (i !== capK) capK = i; return }
    }
    function _monitor(i, corte) {
        // si la suya aún no se ha sacado (las de un video largo tardan más en salir que en ponerse), la última de ese capítulo que sí
        if (fase !== "pasa") for (var k = i; k >= 0 && clips[k] && clips[k].c === clips[i].c; k--) if (fotoDe(k)) { i = k; break }
        _vuela(i, corte)
        ahoraC = i
        mon.cuadro.funde = corte ? (_funde(clips[i] ? clips[i].a : 0) ? 420 : 0) : 160
        mon.url = fotoDe(i)
        var d = Date.now()
        if (d - _luzT > 4200 && mon.url) { _luzT = d; _luz = mon.url }
    }
    // (29-dic, 3260) LA TOMA QUE SE VA BAJA A SU SITIO: de la pantalla a su lugar en la línea, y ahí estalla. Una cada segundo y medio como mucho
    property real vueloF: 1
    property string vueloU: ""
    property int vueloI: -1
    property double _vueloT: 0
    readonly property bool puedeVolar: posa.puede && !parado
    function _vuela(i, corte) {
        if (!corte || !puedeVolar || fase !== "pasa" || !mon.hay || mon.url === "" || ahoraC < 0 || ahoraC === i || pps < 12 || Date.now() - _vueloT < 1500) return
        _vueloT = Date.now(); vueloU = mon.url; vueloI = ahoraC; vuelaA.restart()
    }
    NumberAnimation { id: vuelaA; target: ln; property: "vueloF"; from: 0; to: 1; duration: 560; easing.type: Easing.InOutCubic; onFinished: posa.da() }
    readonly property var vueloC: vueloI >= 0 && vueloI < clips.length ? clips[vueloI] : null
    readonly property real vueloX: vueloC ? Math.max(0, Math.min(1130, (vueloC.a - cam) * pps)) : 0
    readonly property real vueloW: vueloC ? Math.max(20, Math.min(1150 - vueloX, (vueloC.b - vueloC.a) * pps - 2)) : 60
    // ¿ahí el video pasa fundiéndose? (las transiciones que puso DaVinci, cuando la línea ya está lista)
    function _funde(s) {
        var x = encima ? encima.trans : null
        if (x) for (var i = 0; i < x.length; i++) if (Math.abs(x[i][0] - s) < 0.3) return true
        return false
    }

    // ---- lo que se pone encima, cada cosa con su dibujo: se van apilando bajo la nota; un sonido cae además en su minuto
    property int _hechoId: 0
    property var capas: []                      // [{k: su dibujo, x: [lo que se puso], n: cuántas veces}]
    property var cayo_: ({ "a": -1, "k": 0 })
    property real cae_: 1
    NumberAnimation { id: caeS; target: ln; property: "cae_"; from: 0; to: 1; duration: 760; easing.type: Easing.InOutCubic }
    function dibujoDe(x, k) {
        x = String(x || "").toLowerCase()
        return k === "momento" || k === "sonido" || /sonido|whoosh/.test(x) ? "altavoz" : k === "intro" || /intro/.test(x) ? "foto" : /texto|título|nombre/.test(x) ? "texto"
             : /encuadr/.test(x) ? "encuadre" : /voces|voz|mezcla/.test(x) ? "microfono" : /pistas|capítulos$/.test(x) ? "capas" : /luces|luz|quemado/.test(x) ? "brillo" : /renderizar/.test(x) ? "claqueta" : ""
    }
    function _dice(h) {
        var k = dibujoDe(h.x, h.k), v = [], esta = false, x = h.k === "momento" ? "sonido para " + h.x : h.x
        if (k === "") return                    // (el fundido del final o el blanco y negro no tienen un dibujo que se entienda solo)
        for (var i = 0; i < capas.length; i++) { if (capas[i].k === k) { esta = true; v.push({ "k": k, "x": capas[i].x.concat([x]).slice(-6), "n": capas[i].n + 1 }) } else v.push(capas[i]) }
        if (!esta) v.push({ "k": k, "x": [x], "n": 1 })
        capas = v.slice(-5)
        if (h.a >= 0) { cayo_ = ({ "a": h.a, "k": cayo_.k + 1 }); if (vivo) caeS.restart(); else cae_ = 1 }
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

    // ================================================================ LA PANTALLA
    ArmadoVisor {
        id: mon
        readonly property var c: ln.clips[ln.ahoraC]
        vivo: ln.vivo; letra: ln.letra; parado: ln.parado; pulso: ln.fase === "pasa" ? ln.pulso : 0
        cuadro.acerca: ln.fase === "llena" ? 0 : 5200; cuadro.cuanto: 1.09
        antes: ln.parado ? ln.fotoDe(ln.vecina(ln.ahoraC, -1)) : ""; sigue: ln.parado && ln.fase !== "llena" ? ln.fotoDe(ln.vecina(ln.ahoraC, 1)) : ""
        titulo: c && c.i ? "" : ln.caps[ln.capK] ? String(ln.caps[ln.capK].t) : ""; tinte: ln.tonoCap(ln.capK)      // (la intro ya trae el suyo)
        insignia: ln.fase === "llena" || !c ? "" : c.v ? "microfono" : c.l ? "lenta" : ""; insigniaDice: c && c.v ? "Con su sonido en vivo" : "En cámara lenta"
    }

    ArmadoMini {                             // (mientras no vuela ya lleva la imagen de ahora: al salir no hay que cargar nada)
        id: vuelo
        readonly property real f: ln.vueloF
        z: 6; visible: f < 1 && ln.fase === "pasa"; opacity: f < 0.82 ? 1 : 1 - (f - 0.82) / 0.18
        url: !ln.puedeVolar ? "" : f < 1 ? ln.vueloU : mon.url; pide: 480; radio: 18 - 10 * f; borde: 2; colorBorde: "#E6FFF1CF"; entera: 0
        x: mon.x0 + (ln.vueloX - mon.x0) * f; width: mon.an + (ln.vueloW - mon.an) * f
        height: mon.alto + (70 - mon.alto) * f; y: mon.y + (496 - mon.y) * f - 46 * Math.sin(Math.PI * f)
    }
    Estallido { id: posa; z: 6; x: ln.vueloX + ln.vueloW / 2 - width / 2; y: 531 - height / 2; width: 260; height: width; n: 14; dura: 700; vivo: ln.vivo && !(ln.pagina && ln.pagina.liviano) }

    // ================================================================ LA CANCIÓN, y lo que va encima
    Item {
        id: nota
        x: 20; y: 26; width: 96; height: 96
        readonly property bool hay: !!ln.l && (ln.l.bpm > 0 || !!ln.l.cancion || !!ln.l.onda)
        visible: hay
        Rectangle { anchors.centerIn: parent; width: 84 + 44 * (1 - ln.pulso); height: width; radius: width / 2; color: "transparent"; border.width: 2; border.color: ln.oro; opacity: 0.7 * ln.pulso; visible: opacity > 0.01 }
        Rectangle { anchors.centerIn: parent; width: 84; height: 84; radius: 42; color: "#E60E1416"; border.width: 2.5; border.color: ln.oro; scale: 1 + 0.10 * ln.pulso
            Image { anchors.centerIn: parent; width: 42; height: 42; source: "image://icono/nota/E2B04F/42"; sourceSize: Qt.size(84, 84); smooth: true } }
        Pista { texto: !ln.l ? "" : (ln.l.cancion ? ln.l.cancion : "Su canción") + (ln.l.bpm ? " · " + ln.l.bpm + " golpes por minuto" : "") }
    }
    Repeater {
        model: ln.capas.length
        Rectangle {
            id: capa_
            required property int index
            readonly property var q: ln.capas[index] || ({ "k": "", "x": [], "n": 0 })
            x: 44; y: 146 + 58 * index; width: 48; height: 48; radius: 24; color: "#D90E1416"; border.width: 1.5; border.color: "#59FFFFFF"
            property real llega: 0
            Component.onCompleted: if (ln.vivo) llegaA.start(); else llega = 1
            NumberAnimation { id: llegaA; target: capa_; property: "llega"; from: 0; to: 1; duration: 420; easing.type: Easing.OutBack; easing.overshoot: 1.6 }
            readonly property int veces: q.n
            onVecesChanged: if (ln.vivo && llega >= 1) otraVez.restart()
            SequentialAnimation { id: otraVez
                NumberAnimation { target: capa_; property: "llega"; to: 1.18; duration: 110; easing.type: Easing.OutQuad }
                NumberAnimation { target: capa_; property: "llega"; to: 1; duration: 300; easing.type: Easing.OutBack } }
            scale: 0.4 + 0.6 * llega; opacity: Math.min(1, llega * 1.6)
            Image { anchors.centerIn: parent; width: 24; height: 24; source: capa_.q.k ? "image://icono/" + capa_.q.k + "/F4F5F5/24" : ""; sourceSize: Qt.size(48, 48); smooth: true }
            Pista { texto: { var s = capa_.q.x.join(" · "); return s.charAt(0).toUpperCase() + s.slice(1) } }
        }
    }
    // lo que está poniendo en este momento: su dibujo, dando vueltas
    Aro {
        id: poniendo
        property string que: ""
        x: 44; y: 146 + 58 * Math.min(5, ln.capas.length); width: 48; height: 48; grosor: 3.5; estado: "va"; f: -1; vivo: ln.vivo && opacity > 0.01
        Connections { target: ln; function onHaceChanged() { if (ln.hace !== "") poniendo.que = ln.hace } }
        Component.onCompleted: que = ln.hace
        icono: ln.dibujoDe(que, "") || "engrane"; opacity: ln.hace !== "" ? 1 : 0; visible: opacity > 0.01
        Behavior on opacity { enabled: ln.vivo; NumberAnimation { duration: 260 } }
        Behavior on y { enabled: ln.vivo; NumberAnimation { duration: 320; easing.type: Easing.OutCubic } }
        Pista { texto: poniendo.que }
    }

    // ================================================================ LAS TRES CUENTAS
    Column {
        x: 1018; y: 237 - height / 2; spacing: 34
        Dato { icono: "pelicula"; tam: 46; valor: ln.fase === "llena" ? Math.min(ln.van, ln.nTomas) : ln.nTomas; letra: ln.letra; vivo: ln.vivo && ln.fase !== "llena"
            pista: ln.conPlan && !ln.puesta ? "tomas elegidas" : ln.fase === "llena" ? "tomas puestas, de " + ln.nTomas : "tomas en su sitio" }
        // (la cuenta del armado: de una canción larga aquí solo llegan sus primeros golpes, y con ellos salían 7 de 104)
        Dato { icono: "corte"; tam: 46; valor: ln.fase === "llena" ? ln.nGolpe : ln.l ? ln.l.alGolpe : 0; letra: ln.letra; vivo: ln.vivo && ln.fase !== "llena"; pista: "cortes al ritmo de la canción"
            visible: !!ln.l && ln.l.alGolpe > 0 && (ln.fase !== "llena" || ln.l.alGolpe === ln.l.marcas) }
        Dato { icono: "lenta"; tam: 46; valor: ln.nLenta; letra: ln.letra; vivo: ln.vivo && ln.fase !== "llena"; pista: "en cámara lenta"; visible: ln.nLenta > 0 }
    }

    // ================================================================ LAS PISTAS
    Item {
        id: pistas
        y: 488; width: 1150; height: 148; clip: true
        Item {
            id: rollo
            x: -ln.cam * ln.pps; width: ln.dur * ln.pps; height: parent.height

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
                    readonly property bool ahora: i === ln.ahoraC && ln.fase === "pasa"
                    readonly property real plana: ln.conPlan && !!c && !puesta ? ln.oc(ln.seg(ln.planF, 0.6 * i / Math.max(1, ln.clips.length), 0.6 * i / Math.max(1, ln.clips.length) + 0.4)) : 0
                    x: c ? c.a * ln.pps : 0; y: 4 + (arriba ? 0 : 4) - (ln.conPlan ? (puesta ? 0 : 16 * (1 - plana)) : 54 * (1 - cae))
                    width: c ? Math.max(1.5, (c.b - c.a) * ln.pps - (ln.pps > 12 ? 2 : 0.6)) : 0; height: arriba ? 58 : 70
                    z: ahora ? 3 : arriba ? 2 : 1
                    visible: cae > 0.01 || plana > 0.01; opacity: puesta ? (ln.conPlan ? 0.5 + 0.5 * cae : Math.min(1, cae * 1.5)) : 0.5 * plana
                    scale: ln.conPlan && puesta ? 1 + 0.14 * (1 - cae) : 1
                    ArmadoMini {
                        anchors.fill: parent; radio: Math.min(8, parent.width / 2.2)
                        fondo: Qt.tint("#12181A", "#47" + ln.tonoCap(cl.c ? cl.c.c : 0))      // (mientras llega su imagen, el color de su capítulo: era un hueco negro)
                        url: cl.pide ? ln.fotos[cl.i] || (ln.pagina ? ln.pagina.fotoDe(cl.c.n) : "") : ""
                        borde: cl.ahora ? 2.5 : 1; colorBorde: cl.ahora ? "#FFFFFFFF" : "#26FFFFFF"
                        luz: ln.fase === "pasa" && !cl.ahora ? 0.6 : 0.96
                    }
                    Rectangle { x: 3; y: parent.height - 6; width: Math.max(0, parent.width - 6); height: 3; radius: 1.5; color: "#" + ln.tonoCap(cl.c ? cl.c.c : 0) }
                    // el corte que cae en el golpe de la canción: su rayo baja hasta la onda y brilla al caer
                    Item {
                        visible: !!cl.c && !!cl.c.g && cl.cae > 0.5 || !!cl.c && !!cl.c.g && cl.plana > 0.5
                        x: -1; y: cl.arriba ? 66 : 62
                        Rectangle { x: -1; width: 2; height: 78; color: ln.oro; opacity: ln.pps > 12 ? 0.32 + 0.68 * (1 - ln.seg(cl.cae, 0.5, 1)) * (cl.puesta ? 1 : 0) : 0 }
                        Rectangle { x: -4.5; y: 9; width: 9; height: 9; rotation: 45; radius: 2; color: ln.oro; scale: ln.pps > 12 ? 1 + 1.3 * (cl.puesta ? 1 - cl.cae : 0) : 0.62 }
                    }
                }
            }

            // ---- la canción
            Item {
                id: cancion
                y: 84; width: parent.width; height: 56
                readonly property var o: ln.l && ln.l.onda ? ln.l.onda : null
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
                        model: cancion.cerca.length
                        Image { required property int index; readonly property var q: cancion.cerca[index] || ({ "a": 0, "b": 0 }); visible: cancion.deCerca; asynchronous: true; mipmap: true; source: q[on.cual] || ""
                            x: q.a * ln.pps; width: (q.b - q.a) * ln.pps; height: on.height }
                    }
                }
                Onda { opacity: lista ? 0.5 : 0; Behavior on opacity { enabled: ln.vivo; NumberAnimation { duration: 500 } } }
                Item {
                    height: parent.height; clip: true
                    width: Math.max(0, Math.min(parent.width, (ln.fase === "pasa" ? ln.t : ln.van > 0 && ln.clips[ln.van - 1] ? ln.clips[ln.van - 1].b : 0) * ln.pps))
                    Behavior on width { enabled: ln.vivo && ln.fase === "llena"; NumberAnimation { duration: 300; easing.type: Easing.OutCubic } }
                    Onda { cual: "oro" }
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
                    x: s ? s.a * ln.pps : 0; y: 142 + 6 * (1 - f); height: 6; radius: 3; opacity: f * 0.95
                    width: s ? Math.max(4, (Math.min(ln.dur, s.b) - s.a) * ln.pps - 2) : 0
                    color: !s || s.k === "golpe" ? "#F4F5F5" : s.k === "whoosh" || s.k === "riser" ? "#9FB7FF" : s.k === "ambiente" ? "#5B676C" : "#E58FB5"
                }
            }
            Repeater {
                model: 20
                Rectangle { required property int index; readonly property var s: ln.encima && index < ln.encima.voces.length ? ln.encima.voces[index] : null
                    visible: !!s; x: s ? s.a * ln.pps : 0; y: 142; height: 6; radius: 3; width: s ? Math.max(4, (s.b - s.a) * ln.pps - 2) : 0; color: ln.oro }
            }
        }
        // por dónde va
        Rectangle {
            visible: ln.fase === "pasa"
            x: (ln.t - ln.cam) * ln.pps - 1; y: 4; width: 2; height: 142; color: "#FFFFFF"
            Rectangle { x: -5; y: -4; width: 12; height: 12; radius: 6; color: ln.oro; scale: 1 + 0.7 * ln.pulso }
        }
    }

    // ================================================================ TODO EL VIDEO, por capítulos (solo sus colores: el de ahora, encendido)
    Item {
        y: 642; width: 1150; height: 8
        Repeater {
            model: Math.max(16, ln.caps.length)
            Rectangle {
                required property int index
                readonly property var q: index < ln.caps.length ? ln.caps[index] : ({ "a": 0, "b": 0, "k": 0, "t": "" })
                visible: index < ln.caps.length
                readonly property bool es: index === ln.capK
                readonly property bool lleno: ln.fase !== "llena" || (ln.van > 0 && !!ln.clips[ln.van - 1] && ln.clips[ln.van - 1].b > q.a + 0.05)
                x: q.a / ln.dur * 1150; width: Math.max(3, (q.b - q.a) / ln.dur * 1150 - 3); height: es ? 8 : 5; y: (8 - height) / 2; radius: height / 2
                color: "#" + ln.tonoCap(q.k); opacity: lleno ? (es ? 1 : 0.42) : 0.14
                Behavior on opacity { enabled: ln.vivo; NumberAnimation { duration: 300 } }
                Behavior on height { enabled: ln.vivo; NumberAnimation { duration: 260; easing.type: Easing.OutCubic } }

            }
        }
        Rectangle { visible: ln.fase === "pasa"; x: ln.t / ln.dur * 1150 - 6; y: -2; width: 12; height: 12; radius: 6; color: "#FFFFFF" }
    }
    // el sonido de un momento (los votos, el beso…): sale de su dibujo y cae en su minuto
    Rectangle {
        readonly property real e: ln.cae_
        visible: ln.cayo_.a >= 0 && e < 1
        x: 68 + (ln.cayo_.a / ln.dur * 1150 - 68) * e - width / 2; y: 170 + (646 - 170) * e * e - width / 2; width: 34 - 20 * e; height: width; radius: width / 2; color: ln.oro; opacity: 1 - ln.seg(e, 0.9, 1)
    }
}
