// (25-dic, estilo «Isla») TRABAJANDO: estirada y fina (el paso, el avance en barras y lo que falta) o abierta, con una escena que cuenta sin palabras lo que
// el programa hace en ese momento. (la persona: «agrega más motion graphics») Cada cosa tiene la suya, en su IslaEscena*.qml, y con datos de verdad:
//   mide enfoque · caras hilos entre los novios y los suyos · mira el visor de la IA · oye la onda · voz la frase · dia de sol a luna · duelo elegir entre dos ·
//   juez la nota · hilo el plan · iris DaVinci se abre · carpetas el material entra · linea las tomas saltan a la línea · encuadra · limpia ruido y color ·
//   estable · intro las fotos en abanico · titulo el nombre se escribe · mezcla voces y canción · capas lo que lleva encima · revisa · revela · nivel
// QUÉ ESCENA TOCA lo dice _lista(): la principal de ese paso y las que la acompañan si el paso es largo («Armar» puede durar veinte minutos); se relevan
// solas (releva), nunca dos veces seguidas la misma si hay otra, y cada vez con lo siguiente (vuelta). LO QUE CADA UNA ENSEÑA lo pone _pasa().
// Todo sale de la página de trabajo de siempre (i.t = Trabajo.qml): pasos, progreso, eta, eventos, datosAnalisis y datosArmado.
// Para verlas con el evento de muestra: herramientas/ver_isla_trabajo.py.
import QtQuick
import "isla_iconos.js" as Trazos
import "isla_escenas.js" as Suyos

IslaPagina {
    id: p
    readonly property var yo: p                  // (dentro de una escena, `p` es la suya)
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
    readonly property var otros: ({ pelicula: "corte", aplausos: "aplauso", risas: "risa", campanas: "campana", llanto: "lagrima", voces: "microfono" })
    function dibujo(n) { n = otros[n] || n || ""; return Suyos.T[n] || Trazos.trazo(n) !== "" ? n : "" }
    function motivo(v) {                         // por qué no sirve, dicho por el juez, en un dibujo
        var l = [["movid|tirón|temblor", "movida"], ["borros|desenf|foco", "enfoque"], ["delante|tapa", "tapada"], ["espald|sin cara|cabeza", "sin_cara"], ["sin gente|nadie", "sinpersona"], ["piso|suelo", "al_piso"], ["techo", "al_techo"],
                 ["lade|encuad|cortad", "encuadre"], ["repet|igual", "repetida"], ["oscur", "luna"], ["luces|quemad|reventad", "sol"], ["corta", "reloj"], ["floj|destaque|nada", "floja"]], j
        for (j = 0; j < l.length; j++) if (new RegExp(l[j][0], "i").test(v || "")) return l[j][1]; return "" }

    // ================================================================ qué escena toca
    readonly property string escena: an.escena ? String(an.escena) : ""
    readonly property string fase: da.fase ? String(da.fase) : ""
    readonly property bool juez: fase === "juez" && (clave === "armar" || da.adelanto === true)
    readonly property bool escucha: !!da.oyendo && !!da.oyendo.u && !!da.prepara && (da.prepara.van || 0) < (da.prepara.oye || 0)      // DaVinci, antes de armar
    // lo que DaVinci hace ahora mismo con esa línea (datosArmado.haciendo, dicho por el armado al empezarlo): cada cosa tiene la suya
    readonly property string hace: {
        var x = da.haciendo ? String(da.haciendo.x || "") : "", j, l = [["ordenando sus|listo para render", "une"], ["encuadr", "encuadra"], ["ruido|nitidez", "limpia"], ["estabiliz|dejando firmes", "estable"], ["intro con las fotos", "intro"], ["títulos|textos|el nombre detrás", "titulo"], ["voces|mezcl", "mezcla"]].concat(con3308 ? [["transiciones", "viaja"], ["sonido|luces", "golpe"]] : [["sonido|luces|transiciones", "capas"]])
        if (x !== "") for (j = 0; j < l.length; j++) if (new RegExp(l[j][0], "i").test(x)) return l[j][1]; return "" }
    readonly property bool con3308: typeof pulido === "undefined" || pulido.m3308 !== false
    readonly property string evento: i && i.e ? String(i.e.nombre || "") : ""
    // (31-dic, mejora 3309) los letreros de este video: el nombre del evento y cada texto que DaVinci ya puso, con la toma sobre la que cae (IslaEscenaTitulo.qml)
    readonly property bool con3309: typeof pulido === "undefined" || pulido.m3309 !== false
    property int vaCarta: 0                      // cuántas se han visto ya de este video, y por cuál va al repetir
    property int otraCarta: 0
    property string _deCual: ""
    readonly property var cartas: {
        var r = evento !== "" ? [{ x: evento, u: "" }] : [], ls = (da.letreros || {})[da.actual] || [], j, c, u
        if (!con3309) return r
        if (r.length && lineaFotos.length > 3) r[0].u = lineaFotos[Math.floor(lineaFotos.length / 2)]
        for (j = 0; j < ls.length; j++) {
            for (c = 0, u = ""; c < lineaClips.length; c++) if (lineaClips[c].p === 1 && !lineaClips[c].i && lineaFotos[c]) { if (u === "" || lineaClips[c].a <= ls[j].s) u = lineaFotos[c]; if (lineaClips[c].a > ls[j].s) break }
            r.push({ x: ls[j].x, u: u })
        }
        return r }
    readonly property string momento: {          // lo que hace ahora: al cambiar, su escena entra ya
        if (clave === "analizar" || clave === "ia") return juez ? "juez" : ({ moviola: "mide", caras: "caras", oido: "oye", voz: "voz", dia: "dia", nombres: "dia", gusto: "duelo", mejor: "mira", mira: "mira" })[escena] || (escena.indexOf("mural") === 0 ? "mira" : "")
        if (clave === "armar") return juez ? "juez" : (fase === "linea" ? "linea" + (da.actual || "") : escucha ? "oye" : "prepara") + hace
        return clave }
    property string que: ""                      // la escena que se ve
    property bool sola: false                    // (ver_isla_trabajo.py escenas) la pone quien prueba, una a una: aquí no se releva nada
    property int vuelta: 0                       // cuántas van: cada una enseña lo siguiente
    property int _otra: 0
    property int _veces: 0                       // cuántas lleva la principal en este momento, y cuántas de las otras seguidas
    property int _seguidas: 0
    property int _lado: 0
    property int _desdeN: -9
    readonly property var siguen: ["mide", "mira", "oye", "juez", "revisa", "revela", "nivel", "voz", "iris", "limpia", "estable", "encuadra", "une", "viaja", "golpe"]      // estas no vuelven a empezar: les va llegando lo suyo
    function _lista() {                          // {m: las de este paso, o: las que las acompañan}
        var m = [], o = []
        if (clave === "analizar" || clave === "ia") {
            if (juez) { m = ["juez"]; o = ["duelo", "hilo", "dia", "mira", "caras"] }
            else if (momento === "mide") { m = ["mide"] }
            else if (momento !== "") { m = [momento]; o = momento === "voz" ? ["oye", "dia"] : momento === "dia" ? ["caras"] : ["dia", "caras", "duelo"] }
            else { m = ["mide", "mira"]; o = ["iris", "hilo"] }
        } else if (clave === "armar") {
            if (juez) { m = ["juez"]; o = ["duelo", "hilo", "iris", "dia", "mira", "caras"] }
            else if (fase === "linea") { m = hace !== "" && _puede(hace) ? [hace] : ["linea"]; o = ["linea", "capas", "hilo", "duelo", "dia", "caras"] }
            else { m = hace !== "" && _puede(hace) ? [hace] : escucha ? ["oye"] : ["iris", "carpetas"]; o = ["hilo", "carpetas", "duelo", "dia", "caras", "mira", "iris"] }
        } else if (clave === "revisar") { m = ["revisa"]; o = ["capas"] }
        else if (clave === "render") m = ["revela"]
        else m = ["nivel"]
        m = m.filter(_puede); return { m: m, o: o.filter(function (q) { return m.indexOf(q) < 0 && _puede(q) }) }
    }
    function _puede(q) {                         // ¿hay con qué contarla?
        var x
        switch (q) {
        case "mide": return (an.tomas || []).length > 0 || !!(ev.analiza && t.fotoDe(ev.analiza.archivo))
        case "mira": return escena === "mira" && !!an.mira || escena.indexOf("mural") === 0 && !!an.lupa || mejores.length > 1      // (una sola foto quieta no cuenta nada)
        case "caras": return !!gente && (gente.caras.c || []).length > 2
        case "oye": x = clave === "armar" ? da.oyendo : an.oido; return !!x && (x.onda || x.vol || []).length > 4
        case "voz": return !!an.vozya
        case "dia": return !!dia && fotosDia().length > 1
        case "duelo": return _duelo() !== null
        case "juez": return (da.cuadros || []).length > 0
        case "iris": return delEvento.length > 0
        case "carpetas": return !!da.prepara && (da.prepara.carpetas || []).filter(function (c) { return (c.u || []).length > 0 }).length > 1
        case "linea": return lineaFotos.length > 3
        case "capas": return !!lineaDato && (lineaDato.clips || []).length > 5 && (!!lineaDato.encima || !!lineaDato.onda && (lineaDato.onda.n || []).length > 0)
        case "encuadra": case "limpia": case "estable": case "intro": case "viaja": case "golpe": return tomas.length > 3
        case "une": return tomas.length > 5 && (typeof pulido === "undefined" || pulido.m3170 !== false)
        case "titulo": return cartas.length > 0
        case "mezcla": return !!lineaDato && !!lineaDato.onda && (lineaDato.onda.n || []).length > 0 && (((lineaDato.encima || {}).voces || []).length > 0 || lineaClips.some(function (c) { return !!c.v }))
        case "hilo": return delEvento.length > 4 || lineaFotos.length > 4
        case "revisa": return planos.length > 2
        case "revela": return !!da.render && !!da.render.e
        case "nivel": return (da.master || []).length > 0
        } return false
    }
    function releva(nueva) {
        if (!amplia || !t) return
        var l = _lista(), q, j
        if (nueva) { _veces = 0; _seguidas = 0 }
        // (la principal, una sí y una no; vista ya tres veces en un paso que no acaba, dos de las otras por cada una)
        if (!nueva && l.o.length && (l.m.indexOf(que) >= 0 || _veces > 2 && _seguidas < 2 && l.o.length > 2)) { q = l.o[_otra++ % l.o.length]; if (q === que) q = l.o[_otra++ % l.o.length]; _seguidas++ }
        else if (l.m.length) { j = l.m.indexOf(_ultima); q = l.m[(j + 1) % l.m.length]; _ultima = q; _veces++; _seguidas = 0 }
        else { q = l.o.length ? l.o[_otra++ % l.o.length] : ""; if (q === que && l.o.length > 1) q = l.o[_otra++ % l.o.length] }
        if (q === "" && _puede("iris")) q = "iris"                        // (sin nada que contar aún: el diafragma, con las fotos del evento)
        if (q === que && siguen.indexOf(q) >= 0) { relevo.restart(); return }
        _pon(q)
    }
    property string _ultima: ""
    function _pon(q) {
        if (q === "titulo" && _deCual !== String(da.actual || "")) { _deCual = String(da.actual || ""); vaCarta = 0; otraCarta = 0 }      // (otro video: sus letreros, desde el primero)
        vuelta++; que = q; _de = ""; _va = 0; _desde = 9; _desdeN = _n; medida = ({ id: "" }); _pasa()
        _lado = 1 - _lado; (_lado ? eb : ea).pieza = q; (_lado ? ea : eb).suelta.restart(); relevo.restart()
    }
    Timer { id: relevo; interval: { var x = (p._lado ? eb : ea).item; return Math.max(4000, x && x.dura ? x.dura : 7000) } running: p.vivo && p.amplia && !p.quieta && !p.sola; repeat: true; onTriggered: p.releva(false) }
    Timer { id: pronto; interval: 60; onTriggered: p.releva(true) }        // (lo que llega junto, de una vez; y ninguna escena dura menos de un suspiro)
    onMomentoChanged: if (amplia && !sola) { pronto.interval = _n - _desdeN > 1 ? 60 : 1500; pronto.restart() }
    onAmpliaChanged: if (amplia) { if (!sola) { pronto.interval = quieta ? 1 : 240; pronto.restart() } } else { pronto.stop(); que = ""; ea.suelta.restart(); eb.suelta.restart() }

    // ================================================================ lo que enseña cada una
    property string toma: ""                     // la foto que se ve (Isla.qml la pone en su sitio, también en el redondo de la pieza fina)
    property int _n: 0
    property int _desde: 0
    property string _de: ""
    property int _va: 0
    property var medida: ({ id: "" })            // mide: {id, u, alto, malo, modo}
    property int _medidas: 0
    property var mirada: ({})                    // mira: {id, u: dónde de la toma, nota, icono, notas}
    property var onda: ({ cual: "" })            // oye y nivel: {cual, modo, alto, luego, suena, ms, tope}
    property var voz: ({ id: "" })               // voz: {id, pal}
    property var duelo: ({})                     // duelo: {id, a, b, gana, na, nb, icono}
    property var cuadro: ({})                    // juez: {id, u, nota, mal, icono}
    // lo que el análisis dejó y «Armar» puede volver a contar cuando el análisis ya se fue de la página
    property var dia: null
    property var gente: null
    property var mejores: []
    property var _vistas: ({})                   // {toma: su imagen}: de lo que ha ido pasando
    readonly property var delEvento: { var r = t ? (t.fotos || []).map(String) : []; if (r.length < 2 && da.prepara) (da.prepara.carpetas || []).forEach(function (c) { r = r.concat((c.u || []).map(String)) }); return r }
    readonly property var lineaDato: (da.lineas || {})[da.actual] || null
    readonly property var lineaFotos: { var l = clave === "armar" || clave === "revisar" ? (da.fotos || {})[da.actual] || [] : [], hay = l.filter(function (u) { return !!u }).length; return hay > 3 ? l.map(function (u, j) { return u ? String(u) : p._cerca(l, j) }) : [] }
    readonly property var tomas: lineaFotos.length > 3 ? lineaFotos : delEvento      // (si la línea aún no se sabe, las del evento)
    readonly property var lineaClips: lineaDato ? lineaDato.clips || [] : []
    readonly property real lineaBpm: lineaDato ? lineaDato.bpm || 0 : 0
    readonly property int lineaVan: fase === "linea" ? da.puestos || 0 : lineaFotos.length
    readonly property var planos: {              // la revisión: los cuadros que DaVinci enseñó del video que mira (o del último que miró)
        if (clave !== "revisar") return []
        var l = (da.revisar || {}).videos || [], x = l.filter(function (q) { return q.s === "mira" })[0] || l.filter(function (q) { return q.s === "bien" }).slice(-1)[0] || l[0], e = x ? x.e : da.actual, y = (da.vistos || {})[e] || {}, r = [], f, j
        Object.keys(y).sort(function (a, b) { return a - b }).forEach(function (q) { if (y[q][1]) r.push({ u: String(y[q][1]), s: y[q][0] ? "ok" : "x" }) })
        if (r.length < 3) { f = ((da.fotos || {})[e] || []).filter(function (u) { return !!u }); r = []; for (j = 0; j < Math.min(14, f.length); j++) r.push({ u: String(f[Math.floor(j * f.length / Math.min(14, f.length))]), s: x && x.s === "bien" ? "ok" : "" }) }
        return r }
    readonly property var videos: { var h = (da.render || {}).hechos || [], e = (da.render || {}).e; return (t ? t.versiones || [] : []).map(function (v) { return { v: /vertical/i.test(v.etq), s: h.indexOf(v.etq) >= 0 ? "ya" : v.etq === e ? "va" : "" } }) }
    readonly property string fin: t ? t.final : ""
    onFinChanged: if (fin === "") { toma = ""; dia = null; gente = null; mejores = []; _vistas = ({}); onda = ({ cual: "" }); voz = ({ id: "" }); duelo = ({}); cuadro = ({}); mirada = ({}); _usados = ({}) }      // otro evento: nada del de antes
    property var _usados: ({})

    function _cerca(l, j) { for (var q = Math.min(l.length - 1, Math.max(0, j)); q >= 0; q--) if (l[q]) return String(l[q]); for (q = 0; q < l.length; q++) if (l[q]) return String(l[q]); return "" }
    function _abre(s) {                          // «0-9A-Za-z» → de 0 a 1 (datos_analisis._empaca)
        var L = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz", r = [], j; s = String(s || ""); for (j = 0; j < s.length; j++) r.push(Math.max(0, L.indexOf(s[j])) / 61); return r }
    function _barras(v, abajo) {                 // en 46, cada una con lo más alto de las suyas
        var r = [], j, q, a, b, m; if (!v || !v.length) return r
        for (j = 0; j < 46; j++) { a = Math.floor(j * v.length / 46); b = Math.max(a + 1, Math.floor((j + 1) * v.length / 46)); m = 0; for (q = a; q < b && q < v.length; q++) m = Math.max(m, v[q]); r.push(abajo + (1 - abajo) * Math.max(0, Math.min(1, m))) } return r }
    // de lo que se midió a alto de barra: entre lo más bajo y lo más alto (y nunca con menos campo que `campo`: una toma pareja se ve pareja)
    function _realza(l, campo) { if (!l.length) return l; var lo = Math.min.apply(null, l), hi = Math.max.apply(null, l), c = Math.max(campo, hi - lo); lo = (lo + hi - c) / 2; return l.map(function (v) { return Math.max(0, Math.min(1, (v - lo) / c)) }) }
    function _nivel(l, x) {                      // LUFS por momento, los dos con la misma regla: se ve cuánto subió o bajó
        var u = (x.a || []).concat(x.b || []).map(Number).filter(function (v) { return v > -50 }), lo = Math.min.apply(null, u), hi = Math.max.apply(null, u), c = Math.max(14, hi - lo)
        return _barras(l.map(function (v) { return Math.max(0, Math.min(1, (Number(v) - hi + c) / c)) }), 0.05) }
    function _duelo() {                          // lo último que el juez cambió por otra o, si no, la recién medida frente a la más bonita
        var l = da.cambios || [], j, x, g, n = {}, b, f
        for (j = l.length - 1; j >= 0; j--) if (l[j].ua && l[j].ub && !_usados["c" + l[j].id]) { x = l[j]; return { id: "c" + x.id, a: String(x.ua), b: String(x.ub), gana: 1, icono: motivo(x.v) } }
        g = an.gusto; if (!g || !g.a || !(g.a.luz || g.a.foto) || _usados["g" + g.a.id]) return null
        ;(g.v || []).forEach(function (q) { n[q[0]] = q[1] }); f = (g.f || [])[0] || []
        for (j = 0; j < f.length && !b; j++) if (f[j][0] !== g.a.i && (f[j][1] || _vistas[f[j][0]])) b = [f[j][0], f[j][1] || _vistas[f[j][0]]]
        if (!b || !n[g.a.i] || !n[b[0]]) return null
        return { id: "g" + g.a.id, a: String(g.a.foto || g.a.luz), b: String(b[1]), gana: n[g.a.i] > n[b[0]] ? 0 : 1, na: n[g.a.i], nb: n[b[0]], icono: "" }
    }
    function _anota(q, u) { if (q && q.i >= 0 && u && String(u).indexOf("image:") !== 0) _vistas[q.i] = String(u) }      // (las de memoria se van: solo archivos)
    function _guarda() {                         // lo del análisis que «Armar» volverá a contar
        var d = an.dia, x, f = [], j
        _anota(an.lupa, (an.lupa || {}).luz); _anota(an.mira, (an.mira || {}).luz); _anota(an.oido, (an.oido || {}).luz); _anota((an.gusto || {}).a, ((an.gusto || {}).a || {}).luz)
        ;(an.tomas || []).forEach(function (q) { p._anota(q, q.luz) }); ((an.mejor || {}).f || []).forEach(function (q) { p._anota(q, q.chico) })
        if (d && (d.m || []).length > 1 && (d.t || []).length > 5 && (!dia || dia.id !== d.id || !dia.con && an.resumen)) {
            // (con cientos de fotos el día no se lee y cuesta: primero los videos y, si aún son muchas, una de cada tantas)
            x = (d.t || []).map(function (q, n) { return [q, (d.u || [])[n]] }); if (x.length > 130) { j = x.filter(function (q) { return q[0][6] !== "f" }); x = j.length > 12 ? j : x }
            if (x.length > 130) { j = Math.ceil(x.length / 130); x = x.filter(function (q, n) { return n % j === 0 }) }
            dia = { id: d.id, u: x.map(function (q) { return q[1] }), t: x.map(function (q) { return q[0] }), m: d.m, resumen: (an.resumen || {}).fotos || {}, con: !!an.resumen } }
        if (an.caras && an.caras.c && (!gente || gente.personas !== an.personas || gente.caras !== an.caras)) gente = { personas: an.personas || null, caras: an.caras }
        if (an.mejor && (an.mejor.f || []).length && (!mejores.length || mejores[0].de !== an.mejor.id)) mejores = an.mejor.f.map(function (q) { return { de: an.mejor.id, u: String(q.chico || q.url), nota: q.nota, icono: q.icono } })
    }
    // las fotos del día, [hora (0-1), imagen]: las que han pasado, a su hora; a un momento sin ninguna, las de su resumen
    function fotosDia() {
        var r = [], j, m, q, l
        for (j = 0; j < dia.u.length; j++) if (_vistas[dia.u[j]] && dia.t[j]) r.push([dia.t[j][0], _vistas[dia.u[j]]])
        for (m = 0; m < dia.m.length; m++) { q = dia.m[m]; if (r.filter(function (z) { return z[0] >= q[0] - 0.001 && z[0] <= q[0] + q[1] }).length > 1) continue
            l = (dia.resumen[q[2]] || []).filter(function (z) { return !!z[0] }).slice(0, 3); for (j = 0; j < l.length; j++) r.push([q[0] + q[1] * j / l.length, String(l[j][0])]) }
        r.sort(function (a, b) { return a[0] - b[0] }); l = []
        for (j = 0; j < r.length; j++) if (!l.length || r[j][0] - l[l.length - 1][0] > 0.085) l.push(r[j])      // (cada una, el rato de verse)
        return l
    }
    function _pasa() {
        if (!t || !activa) return
        var u = "", l, x, y, j, e, s
        _n++; _guarda()
        if (que === "mide") {                    // la recién medida, con su medida; si esa ya se vio y va otra, la que mide ahora
            l = an.tomas || []; x = l.length ? l[l.length - 1] : null; y = ev.analiza ? t.fotoDe(ev.analiza.archivo) : ""; e = x ? t.fotoDe(String(x.pista || "").split(" · ")[0]) || x.luz || "" : ""
            if (x && e && medida.id !== "m" + x.id && _desde >= 3) {
                s = []; for (j = 0; j < 46; j++) s.push((x.malos || []).some(function (m) { return (j + 0.5) / 46 >= m[0] && (j + 0.5) / 46 <= m[1] }))
                j = _medidas++ % 3; j = j === 1 && x.lum ? 1 : j === 2 && x.pul ? 2 : 0          // (cada toma, una de sus medidas: lo nítida que está, la luz o el pulso)
                medida = { id: "m" + x.id, u: String(e), alto: _barras(_realza(_abre([x.nit, x.lum, x.pul][j]), 0.3), 0.12), malo: s, modo: ["nitidez", "luz", "pulso"][j] }; _desde = 0
            } else if (y && y !== medida.u && _desde >= (medida.id === "" ? 0 : 4)) { medida = { id: "a" + y, u: String(y), alto: [], malo: [] }; _desde = 0 } else _desde++
            u = medida.u || ""
        } else if (que === "caras") u = ev.caras ? t.fotoDe(ev.caras.archivo) : ""
        else if (que === "oye") {
            x = clave === "armar" ? da.oyendo : an.oido
            if (x && x.id !== undefined) {
                if (onda.cual !== "o" + x.id) { _va = 0; onda = { cual: "o" + x.id, modo: "oye", alto: _barras(clave === "armar" ? x.onda : _abre(x.vol), 0.05), suena: (x.de || []).filter(function (q) { return q[4] === 1 && p.dibujo(q[5]) !== "" }), ms: clave === "armar" ? 5200 : 8200 } }
                u = x.u || x.luz || ""; l = x.fotos || []; s = _va++ * 1250 / (onda.ms || 8200); for (j = 0; j < l.length; j++) if (l[j][1] && (j === 0 || l[j][0] <= s + 0.02)) u = l[j][1]
            }
        } else if (que === "voz") {
            x = an.vozya; if (x) { u = an.vozg && an.vozg.id === x.id ? an.vozg.url : x.foto || x.luz || ""; if (voz.id !== x.id) voz = { id: x.id, pal: (x.pal || []).length > 16 ? [] : x.pal || [] } }
        } else if (que === "mira") {
            if (an.mira && escena === "mira") {  // la toma entera: un par de sus cuadros y, al final, el mejor con su nota
                x = an.mira; if (_de !== "i" + x.id) { _de = "i" + x.id; _va = 0 }
                l = (x.marcas || []).filter(function (q) { return !!q[2] }); l = l.length > 3 ? [l[Math.floor(l.length * 0.2)], l[Math.floor(l.length * 0.6)]] : l.slice(0, 2); if (x.mejor && x.mejor[2]) l = l.concat([x.mejor])
                if (l.length) { j = Math.min(_va, l.length - 1); y = l[j]; u = String(j === l.length - 1 && an.mirag && an.mirag.id === x.id ? an.mirag.url : y[2]); if (_va < l.length) mirada = { id: "i" + x.id + "_" + j, u: y[0], nota: j === l.length - 1 ? y[4] || 0 : 0, icono: dibujo(y[1]), notas: x.notas || [] }; _va++ }
            } else if (escena.indexOf("mural") === 0 && an.lupa) { x = an.lupa; u = x.url || x.luz || ""; if (mirada.id !== "l" + x.id) mirada = { id: "l" + x.id, u: 0, nota: x.nota || 0, icono: dibujo(x.icono), notas: [] } }
            else {                               // las mejores, una tras otra
                l = escena === "mejor" && an.mejor && (an.mejor.f || []).length ? an.mejor.f : mejores
                if (l.length) { if (_va % 2 === 0 || !toma) { x = l[(Math.floor(_va / 2) + vuelta) % l.length]; mirada = { id: "b" + _va + "_" + vuelta, u: 0, nota: x.nota || 0, icono: dibujo(x.icono), notas: [] }; u = String(x.u || x.url || x.chico || "") } else u = toma; _va++ }
                else if (an.lupa) { x = an.lupa; u = x.url || x.luz || ""; mirada = { id: "l" + x.id, u: 0, nota: x.nota || 0, icono: dibujo(x.icono), notas: [] } }
                else if (an.mira) u = an.mira.luz || ""
            }
        } else if (que === "duelo") { x = _duelo(); if (x && (_va === 0 || _va >= 5)) { duelo = x; _usados[x.id] = true; _va = 0 } _va++; u = duelo.gana ? duelo.b || "" : duelo.a || "" }
        else if (que === "juez") {               // cada cuadro, el tiempo de ver cerrarse su aro
            l = da.cuadros || []; x = l.length ? l[l.length - 1] : null
            if (x && x.u && cuadro.id !== "j" + x.id && _desde >= 2) { s = !!x.v || x.n > 0 && x.n <= 4; cuadro = { id: "j" + x.id, u: String(x.u), nota: x.n || 0, mal: s, icono: s ? motivo(x.v) : "" }; _desde = 0 } else _desde++
            u = cuadro.u || ""
        } else if (que === "revela") {           // el cuadro por donde va, sin cambiar a cada momento
            x = da.render || {}; l = (da.fotos || {})[x.e] || (da.fotos || {})[da.actual] || []; if (_de !== String(x.e) || _desde >= (x.u ? 2 : 5) || !toma) { _de = String(x.e); y = x.u || _cerca(l, Math.floor((x.p || 0) * l.length)); if (y && y !== toma) u = y; _desde = 0 } else _desde++
        } else if (que === "nivel") {
            l = da.master || []; x = l.length ? l[l.length - 1] : null; y = (da.fotos || {})[x && x.e ? x.e : da.actual] || []; if (y.length && _n % 5 === 1) u = _cerca(y, _n * 3 % y.length)
            if (x && (x.b || []).length && onda.cual !== "n" + x.id) { s = _nivel(x.b, x); onda = { cual: "n" + x.id, modo: "nivel", alto: _nivel(x.a && x.a.length ? x.a : x.b, x), luego: s, tope: Math.max.apply(null, s), suena: [] } }
        }
        if (!u && toma === "" && delEvento.length) u = delEvento[(_n + vuelta) % delEvento.length]
        if (u && String(u) !== toma) toma = String(u)
    }
    Timer { interval: 1250; running: p.activa && !!p.i && p.i.activa; repeat: true; triggeredOnStart: true; onTriggered: p._pasa() }

    // ================================================================ la pieza
    // cuánto de abierta está ahora mismo (0 estirada, 1 abierta): el nombre, el hilo, la hora y la cruz viajan con ella
    readonly property real abre: i ? Math.max(0, Math.min(1, (i.isla.height / k - 148) / 528)) : 0
    function vx(a, b) { return i ? i.ex(a + (b - a) * abre) : 0 }
    function vy(a, b) { return i ? i.ey(a + (b - a) * abre) : 0 }
    // (al empezar, la línea blanca de «Empezar» llega antes que lo demás: i.semilla)
    readonly property real semilla: i && i.semilla !== undefined ? i.semilla : 0
    property bool _puesta: false                 // ya se leyó el nombre: de una forma a la otra ya no se va
    onActivaChanged: if (!activa) _puesta = false
    Timer { interval: p.quieta ? 1 : 620; running: p.activa && !p._puesta && (p.fino || p.amplia); onTriggered: p._puesta = true }

    // ---- al empezar sin la línea de «Empezar» (un armado que sigue), mientras la pieza hace sitio: los pasos, en puntos
    Row {
        id: puntos
        readonly property real x0: i ? i.ex(i._mix(i._fde[0] + i._fde[2], i._fa[0] + i._fa[2], i.p)) : 0
        readonly property real libre: i ? i.isla.x + i.isla.width - x0 : 0
        spacing: 18 * k; x: x0 + (libre - width) / 2; y: i ? i.isla.y + (i.isla.height - height) / 2 : 0
        opacity: p.fino && !p._puesta && libre > 260 * k && !(p.semilla > 0) ? 1 - fi.opacity : 0; visible: opacity > 0.01
        Repeater { model: p.t ? (p.t.pasos || []).length : 0
            Rectangle { required property int index; readonly property string es: p.t && p.t.pasos[index] ? p.t.pasos[index].estado : ""; readonly property bool va: !!p.paso && !!p.t.pasos[index] && p.t.pasos[index].clave === p.clave
                width: 13 * k; height: width; radius: width / 2; antialiasing: true; color: va || es === "hecho" ? "white" : "#4A4A50" } }
    }
    // ---- el paso, el hilo del avance, lo que falta y la cruz: los mismos en las dos formas
    Item {
        id: fi
        anchors.fill: parent; opacity: p._puesta ? 1 : 0; visible: opacity > 0.004
        Behavior on opacity { NumberAnimation { duration: fi.opacity > 0.5 ? 100 : 260 } }
        // al acabar un paso, su nombre se lleva la palomita y sube; el que sigue entra por debajo
        Item {
            id: nom
            property string antes: ""
            property string ahora: p.nombre
            property bool hecho: false
            property real f: 1                   // 0-1 el cambio
            property string _era: ""
            property string _clave: ""
            onAhoraChanged: { if (_era !== "" && ahora !== "" && !p.quieta && p._puesta && p.vivo) { antes = _era; hecho = !p.cancela && p.clave !== _clave; gira.stop(); f = 0; gira.start() } else { gira.stop(); f = 1 } _era = ahora; _clave = p.clave }
            Component.onCompleted: { _era = ahora; _clave = p.clave }
            NumberAnimation { id: gira; target: nom; property: "f"; from: 0; to: 1; duration: nom.hecho ? 2300 : 520 }
            readonly property bool puso: marca >= 1                                       // (29-dic, 3260) la palomita estalla al trazarse
            onPusoChanged: if (puso) chispaN.da()
            readonly property real marca: hecho ? Math.max(0, Math.min(1, (f - 0.38) / 0.18)) : 0           // (cuando la pieza ya se recogió)
            readonly property real q: hecho ? Math.max(0, Math.min(1, (f - 0.68) / 0.32)) : f
            readonly property real yaSube: Math.pow(Math.min(1, q / 0.45), 2)                         // (primero sube el que se va; luego entra el otro: nunca los dos encimados)
            readonly property real va: 1 - Math.pow(1 - Math.max(0, Math.min(1, (q - 0.38) / 0.62)), 4)
            x: p.vx(402, 432); y: p.vy(450, 650); width: (278 + 190 * p.abre) * k; height: 1
            // (mientras la foto crece o se recoge pasaría por encima de ella: se va y vuelve ya debajo)
            opacity: 1 - Math.max(0, Math.min(1, (p.abre - 0.005) / 0.045)) * (1 - Math.max(0, Math.min(1, (p.abre - 0.62) / 0.2)))
            component Titulo: Text { y: -height / 2; width: parent.width; height: 80 * k; verticalAlignment: Text.AlignVCenter; color: "white"; fontSizeMode: Text.HorizontalFit; minimumPixelSize: 12; font { family: i ? i.familia : "Segoe UI"; pixelSize: Math.max(1, 42 * k); weight: Font.DemiBold; letterSpacing: -1.2 * k } }
            Titulo { text: nom.ahora; opacity: nom.va; transform: Translate { y: 30 * k * (1 - nom.va) } }
            Titulo { id: era; text: nom.antes; visible: nom.yaSube < 1; opacity: 1 - nom.yaSube; transform: Translate { y: -30 * k * nom.yaSube }
                Estallido { id: chispaN; width: 190 * k; height: width; x: Math.min(era.contentWidth, era.width) + 32 * k - width / 2; anchors.verticalCenter: parent.verticalCenter
                    uno: "white"; dos: "#A9A9B0"; n: 14; vivo: p.vivo && !p.quieta }
                IslaIcono { visible: nom.hecho; nombre: "ok"; tam: 36 * k; grosor: 2.2; dibuja: nom.marca; x: Math.min(era.contentWidth, era.width) + 14 * k; anchors.verticalCenter: parent.verticalCenter } }
        }
        ShaderEffect {
            id: hilo
            readonly property real n: 38
            readonly property real grosor: Math.max(2, 5.6 * k)
            readonly property real linea: Math.max(2, 6 * k)
            property real onda: p.fino && p.abre < 0.12 && !(p.semilla > 0.02) ? 1 : 0      // (llega como línea y, ya en su sitio, se abre en barras)
            Behavior on onda { enabled: !p.quieta; NumberAnimation { duration: hilo.onda > 0.5 ? 300 : 760; easing.type: Easing.InOutCubic } }
            width: (400 + 336 * p.abre) * k; height: 74 * k; x: p.vx(700, 432); y: p.vy(450, 701) - height / 2
            property real t: 0
            property real vida: p.vivo && p.fino ? 1 : 0
            Behavior on vida { NumberAnimation { duration: 500 } }
            property real avance: p.avance
            Behavior on avance { enabled: p.vivo; NumberAnimation { duration: 700; easing.type: Easing.OutCubic } }
            property double _pt: 0
            onAvanceChanged: { var d = Date.now(); if (d - _pt > 6000 && avance > 0.02) { _pt = d; puntaH.da() } }
            readonly property color hecho: "white"
            readonly property color falta: "#3C3C41"
            fragmentShader: "isla_hilo.frag.qsb"
            NumberAnimation on t { running: p.fino && p.vivo; from: 0; to: 6283.185; duration: 6283185; loops: Animation.Infinite }
        }
        Estallido { id: puntaH; width: 130 * k; height: width; x: hilo.x + hilo.width * hilo.avance - width / 2; y: hilo.y + hilo.height / 2 - height / 2      // (29-dic, 3260) la punta, al avanzar
            uno: "white"; dos: "#A9A9B0"; n: 10; dura: 800; vivo: p.vivo && !p.quieta }
        Text { x: p.vx(1262, 1112) - width; y: p.vy(450, 650) - height / 2; width: Math.min(implicitWidth, 142 * k); height: 60 * k; verticalAlignment: Text.AlignVCenter; horizontalAlignment: Text.AlignRight; fontSizeMode: Text.HorizontalFit; minimumPixelSize: 11
            text: p.falta; color: "#9A9AA1"; font { family: i ? i.familia : "Segoe UI"; pixelSize: Math.max(1, 32 * k); weight: Font.Medium } }
        IslaRedondo { visible: !p.cancela; x: p.vx(1312, 1158) - width / 2; y: p.vy(450, 650) - height / 2; k: p.k; icono: "x"; nombre: qsTr("Cancelar"); fondo: "#232327"; onClic: i.pide("cancelar", 0) }
        IslaPuntos { visible: p.cancela; vivo: visible && p.vivo; k: p.k * 0.8; x: p.vx(1312, 1158) - width / 2; y: p.vy(450, 650) - height / 2 }
    }
    // ---- abierta: la escena
    Item {
        id: ab
        anchors.fill: parent; opacity: p.amplia ? 1 : 0; visible: opacity > 0.004
        Behavior on opacity { id: ba; SequentialAnimation { PauseAnimation { duration: ba.targetValue > 0.5 ? 300 : 0 } NumberAnimation { duration: ba.targetValue > 0.5 ? 320 : 120 } } }
        Item {
            id: sobre
            x: i ? i.ex(398) : 0; y: i ? i.ey(90) : 0; width: 804 * k; height: 484 * k
            // la foto se apaga lo que pida la escena (lo negro no se nota fuera de ella: la pieza es negra)
            Rectangle { anchors { fill: parent; margins: -1.5 * k } radius: 68 * k; antialiasing: true; color: "black"; opacity: ({ viaja: 1, golpe: 1, caras: 0.8, oye: 0.46, nivel: 0.62, voz: 0.36, dia: 1, iris: 1, carpetas: 1, linea: 1, capas: 1, duelo: 1, revisa: 1, revela: 1, hilo: 1, encuadra: 1, limpia: 1, estable: 1, intro: 1, titulo: 1, mezcla: 1 })[p.que] || 0; visible: opacity > 0.004; Behavior on opacity { NumberAnimation { duration: 420 } } }
            Component { id: cMide; IslaEscenaEnfoque { p: yo } }
            Component { id: cCaras; IslaEscenaCaras { p: yo } }
            Component { id: cMira; IslaEscenaMira { p: yo } }
            Component { id: cOnda; IslaEscenaOnda { p: yo } }
            Component { id: cVoz; IslaEscenaVoz { p: yo } }
            Component { id: cDia; IslaEscenaDia { p: yo } }
            Component { id: cDuelo; IslaEscenaDuelo { p: yo } }
            Component { id: cJuez; IslaEscenaJuez { p: yo } }
            Component { id: cIris; IslaEscenaIris { p: yo } }
            Component { id: cCarpetas; IslaEscenaCarpetas { p: yo } }
            Component { id: cLinea; IslaEscenaLinea { p: yo } }
            Component { id: cCapas; IslaEscenaCapas { p: yo } }
            Component { id: cRevisa; IslaEscenaRevisa { p: yo } }
            Component { id: cRevela; IslaEscenaRevela { p: yo } }
            Component { id: cHilo; IslaEscenaHilo { p: yo } }
            Component { id: cEncuadra; IslaEscenaEncuadra { p: yo } }
            Component { id: cLimpia; IslaEscenaLimpia { p: yo } }
            Component { id: cEstable; IslaEscenaEstable { p: yo } }
            Component { id: cIntro; IslaEscenaIntro { p: yo } }
            Component { id: cTitulo; IslaEscenaTitulo { p: yo } }
            Component { id: cMezcla; IslaEscenaMezcla { p: yo } }
            Component { id: cUne; IslaEscenaUne { p: yo } }
            Component { id: cViaja; IslaEscenaViaja { p: yo } }
            Component { id: cGolpe; IslaEscenaGolpe { p: yo } }
            readonly property var piezas: ({ mide: cMide, caras: cCaras, mira: cMira, oye: cOnda, nivel: cOnda, voz: cVoz, dia: cDia, duelo: cDuelo, juez: cJuez, iris: cIris, carpetas: cCarpetas, linea: cLinea, capas: cCapas, revisa: cRevisa, revela: cRevela, hilo: cHilo, encuadra: cEncuadra, limpia: cLimpia, estable: cEstable, intro: cIntro, titulo: cTitulo, mezcla: cMezcla, une: cUne, viaja: cViaja, golpe: cGolpe })
            // dos sitios: la que llega entra mientras la de antes se va
            component Sitio: Loader {
                id: g
                property string pieza: ""
                property bool es: false
                property alias suelta: quita
                anchors.fill: parent; active: pieza !== ""; sourceComponent: sobre.piezas[pieza] || null; opacity: es && pieza !== "" ? 1 : 0; visible: opacity > 0.004
                Behavior on opacity { enabled: !p.quieta; NumberAnimation { duration: g.es ? 420 : 300; easing.type: Easing.OutQuad } }
                Binding { target: g.item; property: "toca"; value: g.es; when: g.item !== null }
                Timer { id: quita; interval: 460; onTriggered: if (!g.es || !p.amplia) g.pieza = "" }
            }
            Sitio { id: ea; es: p._lado === 0 && p.amplia }
            Sitio { id: eb; es: p._lado === 1 && p.amplia }
        }
        // lo que va encontrando: su dibujo y su número, al llegar; a los diez segundos se va
        Row {
            id: ins
            property var l: []
            property int ya: 0
            readonly property int ultima: { var m = 0; (p.ev.insignias || []).forEach(function (q) { m = Math.max(m, q.id || 0) }); return m }
            readonly property bool cabe: p.amplia && ["mide", "mira", "juez", "voz"].indexOf(p.que) >= 0      // (sobre lo negro, estorban)
            property real queda: 0               // s que le quedan a la vista: solo corren mientras se ve
            readonly property bool ve: queda > 0 && cabe && !av.ver
            function _pon() { if (ultima === 0) { ya = 0; l = []; queda = 0; return } l = (p.ev.insignias || []).filter(function (q) { return q.id > ins.ya && p.dibujo(q.icono) !== "" }).slice(-3).reverse(); if (l.length) queda = 10 }
            onUltimaChanged: _pon()
            Component.onCompleted: _pon()
            Timer { interval: 1000; repeat: true; running: ins.ve && p.vivo; onTriggered: if (--ins.queda <= 0) ins.ya = ins.ultima }
            x: i ? i.ex(1202) - width - 26 * k : 0; y: i ? i.ey(90) + 26 * k : 0; spacing: 8 * k; layoutDirection: Qt.RightToLeft; opacity: ve ? 1 : 0; visible: opacity > 0.01; Behavior on opacity { NumberAnimation { duration: 320 } }
            Repeater { model: ins.l
                Rectangle { id: una; required property var modelData; height: 48 * k; width: ri.width + 34 * k; radius: height / 2; color: "#B8101012"; antialiasing: true
                    property real llega: modelData.id === ins.ultima && !p.quieta ? 0 : 1; opacity: llega; scale: 0.88 + 0.12 * llega; Component.onCompleted: { llega = 1; if (modelData.id === ins.ultima) dib.haz(260) } Behavior on llega { NumberAnimation { duration: 520; easing.type: Easing.OutQuint } }
                    Row { id: ri; anchors.centerIn: parent; spacing: 9 * k
                        IslaEscenaIcono { id: dib; nombre: p.dibujo(una.modelData.icono); tam: 24 * k; anchors.verticalCenter: parent.verticalCenter }
                        Text { text: una.modelData.n; color: "white"; font { family: i.familia; pixelSize: Math.max(1, 22 * k); weight: Font.DemiBold } anchors.verticalCenter: parent.verticalCenter } } } }
        }
        // un aviso del armado, en una frase
        Rectangle {
            id: av
            readonly property int n: { var l = p.ev.avisos || []; return l.length ? l[l.length - 1].n || 0 : 0 }
            property string dice: ""
            property bool ver: false
            onNChanged: { if (n > 0) { dice = String(p.ev.avisos[p.ev.avisos.length - 1].t || ""); ver = dice !== ""; seVa.restart() } else ver = false }
            Timer { id: seVa; interval: 9000; onTriggered: av.ver = false }
            x: i ? i.ex(398) + 26 * k : 0; y: i ? i.ey(90) + 26 * k : 0; height: tav.height + 22 * k; radius: Math.min(height / 2, 26 * k); antialiasing: true; color: "#D9101012"; width: tav.width + 78 * k
            opacity: ver ? 1 : 0; visible: opacity > 0.01; Behavior on opacity { NumberAnimation { duration: 240 } }
            IslaIcono { x: 20 * k; anchors.verticalCenter: parent.verticalCenter; nombre: "aviso"; tam: 25 * k; gesto: av.ver }
            Text { id: tav; x: 56 * k; anchors.verticalCenter: parent.verticalCenter; width: Math.min(implicitWidth, 660 * k); wrapMode: Text.WordWrap; maximumLineCount: 2; elide: Text.ElideRight; text: av.dice; color: "white"; font { family: i ? i.familia : "Segoe UI"; pixelSize: Math.max(1, 22 * k); weight: Font.Medium } }
        }
    }
    MouseArea { x: i ? i.isla.x : 0; y: i ? i.isla.y : 0; width: i ? i.isla.width : 0; height: i ? i.isla.height : 0; z: -1; cursorShape: Qt.PointingHandCursor; onClicked: i.tocaTrabajo()
        Accessible.role: Accessible.Button; Accessible.name: p.fino ? qsTr("Abrir") : qsTr("Recoger"); Accessible.onPressAction: i.tocaTrabajo() }
}
