// (25-dic, estilo «Isla») TRABAJANDO: estirada y fina (el paso, el avance en barras y lo que falta) o abierta, con la toma que pasa ahora y UN gesto,
// el de ese paso: mide (barras de lo nítida que está), las caras que se juntan, el visor que mira, la onda que escucha, el sello del juez y de la
// revisión, la película que se llena, la imagen que se revela al renderizar y el volumen que se iguala. Cada uno, en su IslaEscena*.qml.
// Todo sale de la página de trabajo de siempre (i.t = Trabajo.qml): pasos, progreso, eta, eventos, datosAnalisis y datosArmado.
// Para verla con el evento de muestra: herramientas/ver_isla_trabajo.py.
import QtQuick
import "isla_iconos.js" as Trazos

IslaPagina {
    id: p
    readonly property var t: i ? i.t : null
    readonly property real k: i ? i.k : 1
    readonly property bool fino: !!i && i.modo === "fino"
    readonly property bool amplia: !!i && i.modo === "amplio"      // (ninguna de las dos: aún no trabaja; así, al empezar, no asoma nada de antes)
    readonly property bool quieta: !!i && i.quieto_
    readonly property bool vivo: activa && !!i && i.vivo            // (minimizada o con menos movimiento, nada corre)
    readonly property var paso: { var l = t ? t.pasos || [] : [], j; for (j = l.length - 1; j >= 0; j--) if (l[j].estado === "activo") return l[j]
        for (j = 0; j < l.length; j++) if (l[j].estado === "pendiente") return l[j]; return l.length ? l[l.length - 1] : null }
    readonly property string clave: paso ? paso.clave : ""
    readonly property bool cancela: !!t && t.final === "" && t.cancelarActivo === false && /…$/.test(t.cancelarTexto || "")
    readonly property string nombre: cancela ? qsTr("Cancelando…") : paso ? paso.nombre : ""
    readonly property var ev: t ? t.eventos || ({}) : ({})
    readonly property var da: t ? t.datosArmado || ({}) : ({})
    readonly property var an: t ? t.datosAnalisis || ({}) : ({})
    readonly property real avance: t ? Math.max(0, Math.min(1, t.progreso)) : 0
    // de «Listo a las <b>15:50</b> · <span>falta 1 h 47 min</span>» (trailer_xv._poner_eta) sale lo que falta; sin cuenta todavía, cuánto va
    readonly property string falta: {
        if (!t || cancela) return ""
        var e = String(t.eta || ""), m = /<span[^>]*>([^<]*)<\/span>/.exec(e), q
        if (m && (q = /(\d+)\s*h\s*(\d+)/.exec(m[1]))) return q[1] + " h " + q[2]
        if (m && (q = /(\d+)\s*min/.exec(m[1]))) return (/menos|less/i.test(m[1]) ? "< " : "") + q[1] + " min"
        if (/^Terminando/.test(e)) return "< 1 min"
        if (/tardando más/.test(e)) return qsTr("tarda más")
        return avance > 0.004 ? Math.round(100 * avance) + " %" : ""
    }

    // los dibujos que aquí se llaman de otra forma («» = no hay: esa insignia no sale)
    readonly property var otros: ({ pelicula: "corte", fiesta: "aplauso", aplausos: "aplauso", risas: "risa", campanas: "campana", llanto: "lagrima", voces: "microfono" })
    function dibujo(n) { n = otros[n] || n || ""; return Trazos.trazo(n) !== "" ? n : "" }

    // ---- qué gesto toca
    readonly property string escena: an.escena ? String(an.escena) : ""
    readonly property string fase: da.fase ? String(da.fase) : ""
    readonly property bool juez: fase === "juez" && (clave === "armar" || da.adelanto === true)
    readonly property bool escucha: !!da.oyendo && !!da.oyendo.u && !!da.prepara && (da.prepara.van || 0) < (da.prepara.oye || 0)      // DaVinci, antes de armar
    readonly property string que: {
        if (clave === "") return ""
        if (juez) return "sello"
        if (clave === "analizar" || clave === "ia") return escena === "caras" ? "caras" : escena === "oido" ? "oye" : escena === "voz" ? "voz" : escena === "moviola" || escena === "" && !ev.ia ? "mide" : "mira"
        if (clave === "armar") return fase !== "linea" && escucha ? "oye" : "tira"
        return clave === "revisar" ? "sello" : clave === "render" ? "revela" : "nivel"
    }
    onQueChanged: { sello = ""; _quita(); Qt.callLater(p._pasa) }

    // ---- la toma que se ve (Isla.qml la pone en la foto) y lo que se dibuja de ella: se miran juntas, a su paso, para que nunca sean de dos distintas
    property string toma: ""
    property int _n: 0
    property int _desde: 0               // cuántas vueltas lleva la misma
    property var onda: ({ cual: "", alto: [], malo: [], modo: "oye", suena: [] })
    property real cabeza: 0
    property string sello: ""
    property bool selloMal: false
    property int selloN: 0
    property string _de: ""              // lo último de lo que se dibujó algo
    property int _va: 0
    property int posada: -1              // en la película, la que se ve arriba
    property string frase: ""
    readonly property string fin: t ? t.final : ""
    onFinChanged: if (fin !== "") { _de = ""; posada = -1 } else { toma = ""; _quita() }        // otro evento: nada del de antes
    function _quita() { onda = { cual: "", alto: [], malo: [], modo: "oye", suena: [] }; mueve.stop(); cabeza = 0; frase = ""; _de = ""; _va = 0 }
    function _cerca(l, j) { for (var q = Math.min(l.length - 1, Math.max(0, j)); q >= 0; q--) if (l[q]) return String(l[q]); return "" }
    function _abre(s) {                  // «0-9A-Za-z» → de 0 a 1 (datos_analisis._empaca)
        var L = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz", r = [], j; s = String(s || ""); for (j = 0; j < s.length; j++) r.push(Math.max(0, L.indexOf(s[j])) / 61); return r }
    function _barras(v, abajo) {         // en 46, cada una con lo más alto de las suyas
        var r = [], j, q, a, b, m; if (!v || !v.length) return r
        for (j = 0; j < 46; j++) { a = Math.floor(j * v.length / 46); b = Math.max(a + 1, Math.floor((j + 1) * v.length / 46)); m = 0; for (q = a; q < b && q < v.length; q++) m = Math.max(m, v[q]); r.push(abajo + (1 - abajo) * Math.max(0, Math.min(1, m))) } return r }
    function _pon_onda(id, alto, malo, modo, suena, ms) { onda = { cual: String(id), alto: alto, malo: malo, modo: modo, suena: suena }; mueve.stop(); if (quieta) { cabeza = 1; return } cabeza = 0; mueve.duration = ms; mueve.start() }
    NumberAnimation { id: mueve; target: p; property: "cabeza"; from: 0; to: 1; running: false; paused: running && !p.vivo }
    function _marca(id, icono, mal) { if (_de === String(id)) return; _de = String(id); sello = icono; selloMal = mal; selloN++ }
    function _pasa() {
        if (!t || !activa) return
        var u = "", l, x, y, j, e, s, fs = da.fotos || {}
        _n++
        if (que === "mide") {            // la recién medida, con su medida; si esa ya se vio y va otra, la que mide ahora
            l = an.tomas || []; x = l.length ? l[l.length - 1] : null; y = ev.analiza ? t.fotoDe(ev.analiza.archivo) : ""; e = x ? t.fotoDe(String(x.pista || "").split(" · ")[0]) : ""
            if (x && e && (onda.cual !== "m" + x.id || _desde < 5 || !y)) {
                u = e
                if (onda.cual !== "m" + x.id) { l = _barras(_realza(_abre(x.nit), 0.3), 0.14); s = []; for (j = 0; j < 46; j++) s.push((x.malos || []).some(function (m) { return (j + 0.5) / 46 >= m[0] && (j + 0.5) / 46 <= m[1] })); _pon_onda("m" + x.id, l, s, "mide", [], 1900) }
            } else if (y) { u = y; if (y !== toma && onda.cual !== "") _quita() }
        } else if (que === "caras") u = ev.caras ? t.fotoDe(ev.caras.archivo) : ""
        else if (que === "oye") {
            x = clave === "armar" ? da.oyendo : an.oido
            if (x && x.id !== undefined) {
                if (onda.cual !== "o" + x.id) _pon_onda("o" + x.id, _barras(clave === "armar" ? x.onda : _abre(x.vol), 0.08), [], "oye", (x.de || []).filter(function (q) { return q[4] === 1 && p.dibujo(q[5]) !== "" }), clave === "armar" ? 5200 : 8200)
                u = x.u || ""; l = x.fotos || []; for (j = 0; j < l.length; j++) if (j === 0 || l[j][0] <= cabeza + 0.02) u = l[j][1]
            }
        } else if (que === "voz") {
            x = an.vozya; if (x) { u = an.vozg && an.vozg.id === x.id ? an.vozg.url : x.foto || ""; s = (x.pal || []).join(" "); frase = s === "" || x.pal.length > 11 ? "" : "«" + s.replace(/[.,;:]+$/, "") + "»" }
        } else if (que === "mira") {
            if (escena === "mira" && an.mira) {
                x = an.mira; if (_de !== "i" + x.id) { _de = "i" + x.id; _va = 0 }
                if (an.miraya && an.miraya.id === x.id) u = an.miraya.url || ""
                else { l = x.marcas || []; u = _va < l.length ? l[_va][2] : an.mirag && an.mirag.id === x.id ? an.mirag.url : x.mejor ? x.mejor[2] : ""; _va++ }
            } else if (escena === "mejor" && an.mejor && (an.mejor.f || []).length) u = an.mejor.f[Math.floor(_n / 2) % an.mejor.f.length].url
            else if (escena === "gusto" && an.gusto && an.gusto.a) u = an.gusto.a.foto || ""
            else if (escena.indexOf("mural") === 0 && an.lupa) u = an.lupa.url || ""
            if (!u && ev.ia) u = t.fotoDe(ev.ia.archivo)
        } else if (que === "sello" && juez) {
            l = da.cuadros || []; x = l.length ? l[l.length - 1] : null
            if (x && x.u) { u = String(x.u); s = !!x.v || x.n > 0 && x.n <= 4; _marca("j" + x.id, s ? "x" : "ok", s) }
        } else if (que === "sello") {    // la revisión: los cuadros que DaVinci enseñó de cada video, uno tras otro
            l = (da.revisar || {}).videos || []; x = l.filter(function (q) { return q.s === "mira" })[0] || l.filter(function (q) { return q.s === "bien" }).slice(-1)[0] || l[0]; e = x ? x.e : da.actual
            y = (da.vistos || {})[e] || {}; s = Object.keys(y).filter(function (q) { return y[q][1] }).sort(function (a, b) { return a - b })
            if (s.length) { j = s[_va % s.length]; _va++; u = String(y[j][1]); _marca("r" + e + j, y[j][0] ? "ok" : "x", !y[j][0]) }
            else { l = fs[e] || []; if (l.length) { u = _cerca(l, _va++ % l.length); if (x && x.s === "bien") _marca("r" + e, "ok", false) } }
        } else if (que === "tira") {
            l = tira.l; j = tira.van
            if (l.length) { if (fase === "linea" && j > 0 && j < l.length) posada = j - 1; else if (_desde >= 1 || posada < 0) posada = (posada + 1) % l.length; u = _cerca(l, posada) }
        } else if (que === "revela") { x = da.render || {}; l = fs[x.e] || fs[da.actual] || []; u = _cerca(l, Math.floor((x.p || 0) * l.length)) }
        else if (que === "nivel") {
            l = da.master || []; x = l.length ? l[l.length - 1] : null; y = fs[x && x.e ? x.e : da.actual] || []; if (y.length) u = _cerca(y, Math.floor(_n / 2) * 3 % y.length)
            if (x && (x.b || []).length && onda.cual !== "n" + x.id) { _pon_onda("n" + x.id, _nivel(x.a && x.a.length ? x.a : x.b, x), [], "nivel", [], 1300); iguala.a = _nivel(x.b, x); iguala.cual = "n" + x.id; iguala.restart() }
        }
        if (!u && (toma === "" || _desde >= 4) && (t.fotos || []).length) u = String(t.fotos[Math.floor(_n / 2) % t.fotos.length])      // sin nada nuevo, las del evento, despacio
        if (u && u !== toma) { toma = u; _desde = 0 } else _desde++
    }
    // de lo que se midió a alto de barra: entre lo más bajo y lo más alto (y nunca con menos campo que `campo`: una toma pareja se ve pareja)
    function _realza(l, campo) { if (!l.length) return l; var lo = Math.min.apply(null, l), hi = Math.max.apply(null, l), c = Math.max(campo, hi - lo); lo = (lo + hi - c) / 2; return l.map(function (v) { return Math.max(0, Math.min(1, (v - lo) / c)) }) }
    function _nivel(l, x) {              // LUFS por momento, los dos con la misma regla: se ve cuánto subió
        var u = (x.a || []).concat(x.b || []).map(Number).filter(function (v) { return v > -50 }), lo = Math.min.apply(null, u), hi = Math.max.apply(null, u), c = Math.max(14, hi - lo)
        return _barras(l.map(function (v) { return Math.max(0, Math.min(1, (Number(v) - hi + c) / c)) }), 0.08) }
    Timer { id: iguala; property var a: []; property string cual: ""; interval: 1000; onTriggered: if (p.onda.cual === cual) p.onda = { cual: cual, alto: a, malo: [], modo: "nivel", suena: [] } }
    Timer { interval: p.i && p.i.fluido && !p.quieta ? 1250 : 2500; running: p.activa && !!p.i && p.i.activa; repeat: true; triggeredOnStart: true; onTriggered: p._pasa() }

    // ---- al empezar y en cada cambio, mientras la pieza hace sitio: los pasos, en puntos (el que toca late)
    Row {
        id: puntos
        readonly property real x0: i ? i.ex(i._mix(i._fde[0] + i._fde[2], i._fa[0] + i._fa[2], i.p)) : 0
        readonly property real libre: i ? i.isla.x + i.isla.width - x0 : 0
        spacing: 18 * k; x: x0 + (libre - width) / 2; y: i ? i.isla.y + (i.isla.height - height) / 2 : 0
        opacity: p.fino && libre > 260 * k ? 1 - fi.opacity : 0; visible: opacity > 0.01
        Repeater { model: p.t ? (p.t.pasos || []).length : 0
            Rectangle { required property int index; readonly property string es: p.t && p.t.pasos[index] ? p.t.pasos[index].estado : ""; readonly property bool va: !!p.paso && !!p.t.pasos[index] && p.t.pasos[index].clave === p.clave
                width: 13 * k; height: width; radius: width / 2; antialiasing: true; color: va || es === "hecho" ? "white" : "#4A4A50"
                SequentialAnimation on opacity { running: va && puntos.visible && p.vivo; loops: Animation.Infinite; NumberAnimation { to: 0.35; duration: 520; easing.type: Easing.InOutSine } NumberAnimation { to: 1; duration: 520; easing.type: Easing.InOutSine } } } }
    }
    // ---- estirada
    Item {
        id: fi
        anchors.fill: parent; opacity: p.fino ? 1 : 0; visible: opacity > 0.004
        // (targetValue y no p.fino: al cambiar, la animación podía salir con la duración de antes y las dos se leían encimadas)
        Behavior on opacity { id: bf; SequentialAnimation { PauseAnimation { duration: bf.targetValue > 0.5 ? 540 : 0 } NumberAnimation { duration: bf.targetValue > 0.5 ? 240 : 100 } } }
        Text { x: i.ex(402); y: i.ey(450) - height / 2; width: 250 * k; height: 80 * k; verticalAlignment: Text.AlignVCenter; text: p.nombre; color: "white"; fontSizeMode: Text.HorizontalFit; minimumPixelSize: 12
            font { family: i.familia; pixelSize: Math.max(1, 42 * k); weight: Font.DemiBold; letterSpacing: -1.2 * k } }
        ShaderEffect {
            x: i.ex(672); y: i.ey(450) - height / 2; width: 430 * k; height: 74 * k
            readonly property real n: 38
            readonly property real grosor: Math.max(2, 5.6 * k)
            property real t: 0
            property real vida: p.vivo && p.fino ? 1 : 0
            Behavior on vida { NumberAnimation { duration: 500 } }
            property real avance: p.avance
            Behavior on avance { enabled: p.vivo && p.fino; NumberAnimation { duration: 700; easing.type: Easing.OutCubic } }
            readonly property color hecho: "white"
            readonly property color falta: "#3C3C41"
            fragmentShader: "isla_onda.frag.qsb"
            NumberAnimation on t { running: p.fino && p.vivo; from: 0; to: 6283.185; duration: 6283185; loops: Animation.Infinite }
        }
        Text { x: i.ex(1262) - width; y: i.ey(450) - height / 2; width: Math.min(implicitWidth, 142 * k); height: 60 * k; verticalAlignment: Text.AlignVCenter; horizontalAlignment: Text.AlignRight; fontSizeMode: Text.HorizontalFit; minimumPixelSize: 11
            text: p.falta; color: "#A3A3A9"; font { family: i.familia; pixelSize: Math.max(1, 35 * k); weight: Font.Medium } }
        IslaRedondo { visible: !p.cancela; x: i.ex(1312) - width / 2; y: i.ey(450) - height / 2; k: p.k; icono: "x"; fondo: "#232327"; onClic: i.pide("cancelar", 0) }
        IslaPuntos { visible: p.cancela; vivo: visible && p.vivo; k: p.k * 0.8; x: i.ex(1312) - width / 2; y: i.ey(450) - height / 2 }
    }
    // ---- abierta
    Item {
        id: ab
        anchors.fill: parent; opacity: p.amplia ? 1 : 0; visible: opacity > 0.004
        Behavior on opacity { id: ba; SequentialAnimation { PauseAnimation { duration: ba.targetValue > 0.5 ? 300 : 0 } NumberAnimation { duration: ba.targetValue > 0.5 ? 300 : 100 } } }
        Text { x: i.ex(432); y: i.ey(650) - height / 2; width: 470 * k; height: 80 * k; verticalAlignment: Text.AlignVCenter; fontSizeMode: Text.HorizontalFit; minimumPixelSize: 12; text: p.nombre; color: "white"; font { family: i.familia; pixelSize: Math.max(1, 42 * k); weight: Font.DemiBold; letterSpacing: -1.2 * k } }
        Text { x: i.ex(1112) - width; y: i.ey(650) - height / 2; text: p.falta; color: "#A3A3A9"; font { family: i.familia; pixelSize: Math.max(1, 35 * k); weight: Font.Medium } }
        IslaRedondo { visible: !p.cancela; x: i.ex(1150) - width / 2 + 8 * k; y: i.ey(650) - height / 2; k: p.k; icono: "x"; fondo: "#232327"; onClic: i.pide("cancelar", 0) }
        IslaPuntos { visible: p.cancela; vivo: visible && p.vivo; k: p.k * 0.8; x: i.ex(1158) - width / 2; y: i.ey(650) - height / 2 }
        Rectangle { x: i.ex(432); y: i.ey(698); width: 736 * k; height: 6 * k; radius: height / 2; color: "#2C2C31"; antialiasing: true
            Rectangle { height: parent.height; radius: height / 2; antialiasing: true; color: "white"; width: Math.max(height, parent.width * p.avance); Behavior on width { NumberAnimation { duration: 600; easing.type: Easing.OutCubic } } } }

        // ---- encima de la foto, el gesto de este paso (la foto apagada: lo negro no se nota fuera de ella, la pieza es negra)
        Item {
            id: sobre
            x: i.ex(398); y: i.ey(90); width: 804 * k; height: 484 * k
            Rectangle { anchors.fill: parent; color: "black"; opacity: p.que === "caras" ? 0.62 : p.que === "sello" && p.sello !== "" && p.selloMal ? 0.5 : p.que === "voz" && p.frase !== "" ? 0.28 : 0; visible: opacity > 0.004; Behavior on opacity { NumberAnimation { duration: 420 } } }
            component Gesto: Loader { id: g; property bool toca: false; anchors.fill: parent; active: toca || opacity > 0.004; opacity: toca && status === Loader.Ready ? 1 : 0; visible: opacity > 0.004; Behavior on opacity { id: bg; NumberAnimation { duration: bg.targetValue > 0.5 ? 320 : 160; easing.type: Easing.OutQuad } } }
            Gesto { toca: p.que === "caras" && !!p.an.caras
                sourceComponent: IslaEscenaCaras { k: p.k; personas: p.an.personas; caras: p.an.caras; vivo: p.vivo && p.amplia; quieta: p.quieta } }
            Gesto { toca: p.que === "mira" || p.que === "sello" && p.sello === "" && !p.juez; sourceComponent: IslaEscenaMira { k: p.k; quieta: !p.vivo || !p.amplia; mira: p.toma } }
            Gesto { toca: ["mide", "oye", "nivel"].indexOf(p.que) >= 0 && p.onda.cual !== ""
                sourceComponent: Item {
                    id: go
                    readonly property int paso: Math.floor(p.cabeza * 46)          // (de barra en barra, no en cada cuadro)
                    IslaEscenaOnda { k: p.k; quieta: p.quieta; x: (parent.width - width) / 2; y: parent.height - height - 26 * p.k; modo: p.onda.modo; alto: p.onda.alto; malo: p.onda.malo; va: p.cabeza }
                    IslaEscenaSello { k: p.k; lado: 72; quieta: p.quieta; x: 28 * p.k; y: 28 * p.k; icono: { var s = p.onda.suena, j, q, va = go.paso / 46; if (va < 1) for (j = 0; j < s.length; j++) for (q = 0; q < s[j][3].length; q++) if (va >= s[j][3][q][0] && va <= s[j][3][q][1]) return p.dibujo(s[j][5]); return "" } } } }
            Gesto { toca: p.que === "voz" && p.frase === ""; sourceComponent: Item { IslaEscenaSello { k: p.k; lado: 92; quieta: p.quieta; x: 28 * p.k; y: parent.height - height - 28 * p.k; icono: "microfono" } } }
            Gesto { toca: p.que === "sello" && p.sello !== ""; sourceComponent: Item { IslaEscenaSello { k: p.k; lado: 92; quieta: p.quieta; x: 28 * p.k; y: parent.height - height - 28 * p.k; icono: p.sello; oscuro: p.selloMal; cuenta: p.selloN } } }
            Gesto { toca: p.que === "tira" && tira.l.length > 3; sourceComponent: Item { IslaEscenaTira { k: p.k; quieta: p.quieta; x: 24 * p.k; y: parent.height - height - 24 * p.k; l: tira.l; clips: tira.cl; van: tira.van; ve: p.posada } } }
            // renderizando: lo que ya salió, claro; lo que falta, en penumbra
            Item {
                id: revela
                readonly property bool toca: p.que === "revela"
                property real f: toca ? Math.max(0, Math.min(1, (p.da.render || {}).p || 0)) : 0
                Behavior on f { enabled: p.vivo; NumberAnimation { duration: 1100; easing.type: Easing.InOutQuad } }
                anchors.fill: parent; opacity: toca ? 1 : 0; visible: opacity > 0.004; Behavior on opacity { NumberAnimation { duration: 320 } }
                Rectangle { x: parent.width * revela.f; width: parent.width - x; height: parent.height; color: "black"; opacity: 0.46 }
                Rectangle { x: Math.max(0, Math.min(parent.width - width, parent.width * revela.f - width / 2)); anchors.verticalCenter: parent.verticalCenter; width: 6 * k; height: 104 * k; radius: width / 2; antialiasing: true; color: "white" }
            }
            Text { anchors { horizontalCenter: parent.horizontalCenter; bottom: parent.bottom; bottomMargin: 40 * k } width: 700 * k; horizontalAlignment: Text.AlignHCenter; wrapMode: Text.WordWrap; maximumLineCount: 2; elide: Text.ElideRight; text: p.frase; color: "white"; opacity: p.que === "voz" && p.frase !== "" ? 1 : 0; visible: opacity > 0.004; Behavior on opacity { NumberAnimation { duration: 300 } }
                font { family: i.familia; pixelSize: Math.max(1, 34 * k); weight: Font.DemiBold; letterSpacing: -0.6 * k } }
        }
        // la película: lo que llevan la línea que se arma o, antes, las carpetas que DaVinci está leyendo
        QtObject {
            id: tira
            readonly property bool toca: p.que === "tira"
            readonly property bool pone: p.fase === "linea"
            readonly property var l: { if (!toca) return []; if (pone) return (p.da.fotos || {})[p.da.actual] || []; var r = [], c = (p.da.prepara || {}).carpetas || []; c.forEach(function (q) { r = r.concat((q.u || []).slice(0, 6)) }); return r }
            readonly property var cl: toca && pone ? ((p.da.lineas || {})[p.da.actual] || {}).clips || [] : []
            readonly property int van: pone ? p.da.puestos || 0 : l.length
        }
        // lo que va encontrando: su icono y su número, al llegar; a los doce segundos se va
        Row {
            id: ins
            property var l: []
            property int ya: 0
            readonly property int ultima: { var m = 0; (p.ev.insignias || []).forEach(function (q) { m = Math.max(m, q.id || 0) }); return m }
            readonly property bool ve: cuenta.running && !av.ver
            function _pon() { if (ultima === 0) { ya = 0; l = []; cuenta.stop(); return } l = (p.ev.insignias || []).filter(function (q) { return q.id > ins.ya && p.dibujo(q.icono) !== "" }).slice(-3).reverse(); if (l.length) cuenta.restart() }
            onUltimaChanged: _pon()
            Component.onCompleted: _pon()
            Timer { id: cuenta; interval: 12000; onTriggered: ins.ya = ins.ultima }
            x: i.ex(1202) - width - 26 * k; y: i.ey(90) + 26 * k; spacing: 8 * k; layoutDirection: Qt.RightToLeft; opacity: ve ? 1 : 0; visible: opacity > 0.01; Behavior on opacity { NumberAnimation { duration: 320 } }
            Repeater { model: ins.l
                Rectangle { id: una; required property var modelData; height: 48 * k; width: ri.width + 34 * k; radius: height / 2; color: "#B8101012"; antialiasing: true
                    property real llega: modelData.id === ins.ultima && !p.quieta ? 0 : 1; opacity: llega; scale: 0.88 + 0.12 * llega; Component.onCompleted: llega = 1; Behavior on llega { NumberAnimation { duration: 420; easing.type: Easing.OutCubic } }
                    Row { id: ri; anchors.centerIn: parent; spacing: 9 * k
                        IslaIcono { nombre: p.dibujo(una.modelData.icono); tam: 24 * k; anchors.verticalCenter: parent.verticalCenter }
                        Text { text: una.modelData.n; color: "white"; font { family: i.familia; pixelSize: Math.max(1, 24 * k); weight: Font.DemiBold } anchors.verticalCenter: parent.verticalCenter } } } }
        }
        // un aviso del armado, en una frase
        Rectangle {
            id: av
            readonly property int n: { var l = p.ev.avisos || []; return l.length ? l[l.length - 1].n || 0 : 0 }
            property string dice: ""
            property bool ver: false
            onNChanged: { if (n > 0) { dice = String(p.ev.avisos[p.ev.avisos.length - 1].t || ""); ver = dice !== ""; seVa.restart() } else ver = false }
            Timer { id: seVa; interval: 9000; onTriggered: av.ver = false }
            x: i.ex(398) + 26 * k; y: i.ey(90) + 26 * k; height: tav.height + 22 * k; radius: Math.min(height / 2, 26 * k); antialiasing: true; color: "#D9101012"; width: tav.width + 78 * k
            opacity: ver ? 1 : 0; visible: opacity > 0.01; Behavior on opacity { NumberAnimation { duration: 240 } }
            IslaIcono { x: 20 * k; anchors.verticalCenter: parent.verticalCenter; nombre: "aviso"; tam: 25 * k }
            Text { id: tav; x: 56 * k; anchors.verticalCenter: parent.verticalCenter; width: Math.min(implicitWidth, 660 * k); wrapMode: Text.WordWrap; maximumLineCount: 2; elide: Text.ElideRight; text: av.dice; color: "white"; font { family: i.familia; pixelSize: Math.max(1, 23 * k); weight: Font.Medium } }
        }
    }
    MouseArea { x: i.isla.x; y: i.isla.y; width: i.isla.width; height: i.isla.height; z: -1; cursorShape: Qt.PointingHandCursor; onClicked: i.tocaTrabajo() }
}
