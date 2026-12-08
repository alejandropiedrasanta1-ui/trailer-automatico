// (5-dic, la persona eligió la propuesta 4 de 10 en video: «Mosaico que se ordena»; «elimina la página de armado
// vieja y aplica este»; «todo con datos reales de análisis, nada ficticio») LA PÁGINA DE ARMADO ENTERA:
//   arriba   a la izquierda «EVENTO · ARMANDO», el nombre del paso y lo que hace ahora; al centro el % de todo,
//            «Listo a las · faltan · este paso» y su línea; a la derecha «Cancelar»
//   centro   la ESCENA (1150 x 650, como el video de la propuesta): el MURO de tomas reales entra girando; cada toma
//            que llega se ve en GRANDE (microanálisis: su foto con rejilla y escáner, su ficha real y el medidor de
//            nitidez; la IA: lo que dice de ella; el veredicto del armado: la descartada lleva sello, se rompe y sale)
//            y después una OLA de luz cruza el muro: cada tesela enseña su nitidez y la descartada CAE. Con los
//            capítulos, las tomas se juntan en un mazo y vuelan a la fila de su capítulo (en curva, girando, con estela
//            y chispas) mientras DaVinci pone sus planos; abajo, «por qué va aquí». Revisar: un haz recorre cada fila.
//            Renderizar: todo se funde en un cuadro 16:9 con el % real y su tira. Masterizar: LEDs con los LUFS
//            medidos. Final: el cuadro crece con un destello, «Abrir carpeta» y «Volver al inicio»
//   derecha  los videos en su tarjeta (miniatura, nombre con que sale, estado; doble clic en uno listo: se abre) y
//            «Lo que hace ahora»
//   abajo    los pasos con su tiempo
// NADA inventado: cada número y cada cartel sale de `eventos` (trailer_xv._evento_trabajo), `pasos`, `versiones` y
// `progreso`; lo que no tiene dato real no se muestra. Python (barra_qml.TrabajoQML) pone `pasos`, `versiones`, `eta`,
// `cancelarTexto`, `cancelarActivo`, `ahora`, `inicio`, `progreso`, `fotos`, `eventos`, `final` y `finalTexto`.
// Fluidez: nada infinito salvo puntos chicos (solo con `vivo`); capas con desenfoque solo el segundo del titular.
import QtQuick
import QtQuick.Effects
import QtQuick.Window

Item {
    id: raiz
    property real escala: 0.6
    property string familia: "Segoe UI"
    property var pasos: []            // [{clave, nombre, estado, detalle, tiempo, pct, desde}]
    property var versiones: []        // [{etq, estado, texto, pct, detalle}]
    property string eta: ""
    property bool editado: false      // (2-dic) «Renderizar lo editado»: el paso de en medio solo abre DaVinci
    property string cancelarTexto: "Cancelar"
    property bool cancelarActivo: true
    property string ahora: ""
    property double inicio: 0
    property double ahoraMs: Date.now()
    property real progreso: 0         // 0-1, el avance de todo
    property var fotos: []            // ["file:///…jpg"] miniaturas del material
    property var fotosNombres: []     // el archivo de cada miniatura
    property var notasMuro: ({})      // (7-dic) {archivo: nitidez 0-100} de lo ya analizado: la ola enseña la de cada tesela
    property var eventos: ({})        // lo REAL del armado (barra_qml.poner_eventos)
    property string evento: ""        // (5-dic) «ANA» o «MIS XV» (rutas.titulo_videos): arriba, como en el ejemplo
    property var _urlDe: ({})
    onFotosChanged: {                 // Python pone primero los nombres y después las fotos: aquí ya casan
        var d = {}, n = Math.min(fotos.length, fotosNombres.length)
        for (var i = 0; i < n; i++) if (fotosNombres[i]) d[fotosNombres[i]] = fotos[i]
        _urlDe = d
    }
    function fotoDe(nombre) { return _urlDe[nombre] || "" }
    property bool ventanaVista: true  // Python: false con la ventana minimizada (nada se mueve sin que se vea)
    property double finalDesde: 0     // cuándo terminó: el polvo del final no sigue toda la noche
    onFinalChanged: finalDesde = final !== "" ? Date.now() : 0
    property string final: ""         // "" trabajando · "ok" · "aviso" · "error"
    property string finalTexto: ""
    signal cancelarClic()
    signal abrirArchivo(string ruta)  // la hoja REVISAR: la abre Python con el visor de fotos
    signal abrirVideo(string etq)     // doble clic en la tarjeta de un video listo o armado
    signal volverClic()
    signal abrirCarpeta()
    property string recienListo: ""   // el último video que acaba de quedar listo
    property int vecesListo: 0
    function anunciarListo(etq) { recienListo = etq; vecesListo++ }
    function px(v) { return Math.round(v * escala) }
    readonly property bool quieto_: typeof quieto !== "undefined" && quieto
    property bool enPagina: false     // (5-dic) Python dice si la página de armado está a la vista (TrabajoQML.pagina)
    readonly property bool vivo: raiz.visible && enPagina && ventanaVista && !quieto_
    function reloj(ms) {
        var s = Math.max(0, Math.floor(ms / 1000)), h = Math.floor(s / 3600), m = Math.floor((s % 3600) / 60), x = s % 60
        return (h > 0 ? h + ":" + (m < 10 ? "0" : "") + m : "" + m) + ":" + (x < 10 ? "0" : "") + x
    }
    Timer {
        interval: 1000; repeat: true; triggeredOnStart: true
        running: raiz.vivo && (raiz.final === "" || raiz.ahoraMs - raiz.finalDesde < 30000)
        onTriggered: raiz.ahoraMs = Date.now()
    }

    // ---- medidas: la página se dibuja sobre 1600 x 900 y se ajusta a lo que haya (u = una unidad de ese lienzo)
    readonly property real k: Math.max(0.5, Math.min(width / 1600, height / 900))
    function u(v) { return Math.round(v * k) }
    readonly property color oro: "#E2B04F"
    readonly property color blanco: "#F4F5F5"
    readonly property color claro: "#C9D2D5"
    readonly property color gris: "#8C979B"
    readonly property color tenue: "#9DB0B6"
    readonly property color rojo: "#E0523F"
    readonly property color verde: "#FFFFFF"
    readonly property var coloresCap: ["#E2B04F", "#9FB7FF", "#E58FB5", "#8FD3B6"]     // un color por capítulo
    readonly property var coloresMomento: ({ "MAQUILLAJE": "#9B7BF2", "IGLESIA": "#2FBF71", "FIESTA": "#E46FA8" })
    function seg(t, a, b) { return Math.max(0, Math.min(1, (t - a) / (b - a))) }
    function mix(a, b, f) { return a + (b - a) * f }
    function oc(f) { f = Math.max(0, Math.min(1, f)); return 1 - Math.pow(1 - f, 3) }
    function ob(f) { f = Math.max(0, Math.min(1, f)); var c1 = 1.70158, c3 = c1 + 1; return 1 + c3 * Math.pow(f - 1, 3) + c1 * Math.pow(f - 1, 2) }
    function ruido(i) { var x = Math.sin(i * 12.9898 + 78.233) * 43758.5453; return x - Math.floor(x) }
    function nitDe(f) { var m = /n[ií]tida (\d+) %/.exec(f || ""); return m ? parseInt(m[1]) : -1 }
    function _clave(s) { return String(s || "").toLowerCase().replace(/\s+/g, "") }
    // «3min», «3 min», «VERTICAL 1min» y «1 min vertical» son el mismo video
    function _claveVideo(s) {
        s = String(s || "").toLowerCase()
        var m = /(\d+)\s*min/.exec(s)
        return m ? m[1] + "min" + (/vertical/.test(s) ? "vertical" : "") : _clave(s)
    }

    // (1.7.8) las filas se ACTUALIZAN en su sitio (ListModel.set): con la lista directa todo se rehacía y nada se animaba
    ListModel { id: mPasos }
    ListModel { id: mVers }
    ListModel { id: mFeed }           // «Lo que hace ahora»: cada hecho real del armado (trailer_xv.FEED)
    ListModel { id: mMuro }           // el muro: {nombre, nit, marca, juicio, ia, motivo, tira} · hasta 31 tomas reales
    readonly property int nMuro: 31
    property int _turno: 0
    property int _ultimoFeed: 0
    property int _ultimoVisto: 0
    property int _ultimoJuicio: 0
    property string _iaClave: ""
    property var _cola: []            // veredictos por mostrar (llegan de golpe; se enseñan uno a uno)
    property bool juzgando: false     // llegan veredictos de un video que aún no tiene capítulos
    // ---- la toma del microanálisis (la que se mide, mira o juzga AHORA)
    property int mId: 0
    property string mModo: ""         // "" · analiza · ia · juicio
    property string mNombre: ""
    property string mFicha: ""
    property string mTexto: ""
    property string mVeredicto: ""
    // (5-dic, la persona: «una animación del por qué se descartó el pedazo… o el video», «fotos malas») el PORQUÉ del
    // veredicto, con lo medido: de una toma, su mapa de pedazos («b12.M4.b30»: b = bueno, la letra = el motivo, en
    // medios segundos) y lo que dura; de una foto, la cara que decide, lo medido (0-100) y la foto que queda en su lugar
    property string mTipo: "toma"     // toma · foto
    property string mMapa: ""
    property real mDur: 0
    property string mCara: ""         // «x,y,ancho,alto» en partes de la foto
    property int mValor: -1
    property string mGemela: ""
    // (7-dic, la persona: «no es igual al ejemplo») CARAS: las cajas de cada cara de la foto (0-1), cuáles son la
    // festejada (o los novios), en cuántas fotos sale de cuántas y cómo se le dice (caras.repaso)
    property var mCaras: []
    property var mProta: []
    property int mEn: 0
    property int mDe: 0
    property string mQuien: ""
    property int _carasId: 0
    readonly property var nombreMotivo: ({ "P": "al piso o sin gente", "L": "ladeada", "O": "oscura", "Q": "luces reventadas",
                                           "M": "movida", "S": "grabada sin querer", "D": "desenfocada", "A": "acomodando la cámara",
                                           "E": "ojos cerrados", "F": "cara fuera de foco", "R": "repetida", "C": "muy corta",
                                           "G": "gente sin cabeza", "N": "no se ve ninguna cara" })
    // «b12.M4.b30» -> [{c: letra, a: dónde empieza (0-1), n: cuánto ocupa (0-1), s: segundos}]
    function tramosDe(mapa, dur) {      // dur: lo que dura la toma (una larga va en casillas de más de medio segundo)
        var out = [], total = 0, p = (mapa || "").split("."), i
        for (i = 0; i < p.length; i++) {
            var n = parseInt(p[i].substring(1))
            if (p[i] !== "" && n > 0) { out.push({ "c": p[i].charAt(0), "n": n }); total += n }
        }
        var a = 0
        for (i = 0; i < out.length; i++) { var crudo = out[i].n; out[i].s = dur > 0 && total > 0 ? Math.round(crudo / total * dur * 2) / 2 : crudo * 0.5; out[i].a = a / total; out[i].n = crudo / total; a += crudo }
        return out
    }
    // el motivo dicho con palabras (una foto, una toma que el análisis dejó fuera entera) -> su letra
    function letraDe(texto) {
        var t = (texto || "").toLowerCase()
        if (/ojos cerrados/.test(t)) return "E"
        if (/cara fuera de foco/.test(t)) return "F"
        if (/repetida/.test(t)) return "R"
        if (/acomodando/.test(t)) return "A"
        if (/sin querer/.test(t)) return "S"
        if (/sin cabeza/.test(t)) return "G"
        if (/ninguna cara|sin cara/.test(t)) return "N"
        if (/piso|techo|sin gente/.test(t)) return "P"
        if (/ladeada|de cabeza|torcida/.test(t)) return "L"
        if (/reventad|quemad/.test(t)) return "Q"
        if (/oscur/.test(t)) return "O"
        if (/desenfo|borros/.test(t)) return "D"
        if (/movid|tembl|barr/.test(t)) return "M"
        if (/corta/.test(t)) return "C"
        return ""
    }
    function seg1(v) {
        if (v >= 60) { var r = Math.round(v); return Math.floor(r / 60) + ":" + (r % 60 < 10 ? "0" : "") + (r % 60) }
        return (Math.round(v * 10) / 10 + " s").replace(".", ",")
    }
    function _conMalo(mapa) { return /[A-Z]/.test(mapa || "") }
    property var _colaA: []           // (7-dic) lo que mandan el análisis (o su repaso) y la IA: se enseña uno a uno
    // ---- los capítulos del video que se arma (build_trailers.capitulos_de)
    property int capId: -1
    property var caps: []
    property string capVersion: ""
    property int capK: -1
    property real capF: 0
    property bool capPuestos: false
    property var _tomasDe: ({})       // {clave del video: [archivos de sus capítulos]}: el cuadro del render los pasa

    function _slotDe(nombre) { for (var i = 0; i < mMuro.count; i++) if (mMuro.get(i).nombre === nombre) return i; return -1 }
    function ponerEnMuro(nombre) {
        var i = _slotDe(nombre)
        if (i >= 0) return i
        var nuevo = { "nombre": nombre, "nit": -1, "marca": 0, "juicio": "", "ia": false, "motivo": "", "tira": "" }
        if (mMuro.count < nMuro) { mMuro.append(nuevo); return mMuro.count - 1 }
        for (i = 0; i < mMuro.count; i++) if (mMuro.get(i).nombre === "") { mMuro.set(i, nuevo); return i }
        for (var v = 0; v < nMuro; v++) {
            _turno = (_turno + 1) % nMuro
            var m = mMuro.get(_turno)
            if (m.nombre !== mNombre && m.juicio !== "fuera") break
        }
        mMuro.set(_turno, nuevo)
        return _turno
    }
    function _vaciar(i) { if (i >= 0 && i < mMuro.count) mMuro.set(i, { "nombre": "", "nit": -1, "marca": 0, "juicio": "", "ia": false, "motivo": "", "tira": "" }) }
    function _llenarMuro() {
        if (_ultimoJuicio > 0) return                    // ya hay veredictos: los huecos son de las que cayeron
        for (var i = 0; i < fotosNombres.length && mMuro.count < nMuro; i++)
            if (fotosNombres[i] && _slotDe(fotosNombres[i]) < 0)
                mMuro.append({ "nombre": fotosNombres[i], "nit": -1, "marca": 0, "juicio": "", "ia": false, "motivo": "", "tira": "" })
    }
    onFotosNombresChanged: { _llenarMuro(); _notasAlMuro() }
    // (7-dic, la persona: «pule más las animaciones de analizar ya que no es igual al ejemplo») como en el ejemplo, cada
    // tesela con su número: lo ya medido se anota y la próxima ola lo enseña
    function _notasAlMuro() {
        var n = notasMuro || {}
        for (var i = 0; i < mMuro.count; i++) {
            var m = mMuro.get(i)
            if (m.nombre !== "" && m.nit < 0 && n[m.nombre] !== undefined) mMuro.set(i, { "nit": n[m.nombre], "marca": m.marca + 1 })
        }
    }
    onNotasMuroChanged: _notasAlMuro()
    // «… · fuera: ojos cerrados» (el repaso del análisis): el motivo, o ""
    function _fueraDe(ficha) { var m = /(?:^| · )fuera: ([^·]+)$/.exec(ficha || ""); return m ? m[1].trim() : "" }
    function _mostrar(modo, nombre, ficha, texto, veredicto, j) {
        mModo = modo; mNombre = nombre; mFicha = ficha || ""; mTexto = texto || ""; mVeredicto = veredicto || ""
        mTipo = (j && j.tipo) || "toma"; mMapa = (j && j.mapa) || ""; mDur = (j && j.dur) || 0
        mCara = (j && j.cara) || ""; mValor = (j && j.valor !== undefined) ? j.valor : -1; mGemela = (j && j.gemela) || ""
        mCaras = (j && j.c) || []; mProta = (j && j.p) || []; mEn = (j && j.en) || 0; mDe = (j && j.de) || 0; mQuien = (j && j.q) || ""
        mId++
    }
    // ---- el microanálisis y el muro se TURNAN, como en el ejemplo: unas fichas en grande sobre el muro tenue y después
    //      una OLA de luz cruza el muro; al pasarle, cada tesela enseña lo que se midió de ella (su nitidez, su veredicto)
    //      y la descartada cae. Todo con lo que llega de verdad: sin nada nuevo, el muro queda a la vista y quieto
    property string turno: "muro"     // "muro" · "micro" · "ola"
    property real microVis: 0         // 0 el muro · 1 el microanálisis encima
    // (7-dic, la persona: «no es igual al ejemplo») «IA y oído»: el muro late como ecualizador (un golpe cada 0,577 s,
    // como en el ejemplo) solo mientras se ve y la IA mira o escucha; sin eso, nada corre
    // (7-dic, la persona: «va muy lento y trabado… las animaciones no se ven fluidas» en Renderizar) mientras DaVinci
    // renderiza usa la tarjeta al máximo: nada se mueve sin parar (el polvo y el arco quietos, el REC parpadea a saltos
    // como una cámara); solo lo que cuenta el avance real (el %, el cruce de tomas) pide cuadros
    readonly property bool rindiendo: escena === "render" && final === ""
    readonly property bool oyendo: vivo && fase === "muro" && (escena === "ia" || ((mModo === "ia" || mModo === "caras") && (turno !== "muro" || _hay)))
    property real eqT: 0
    NumberAnimation on eqT { from: 0; to: 600; duration: 600000; loops: Animation.Infinite; running: raiz.oyendo }
    readonly property real golpeMuro: oyendo ? Math.exp(-(eqT % 0.577) * 7) * (1 - microVis) : 0
    Behavior on microVis { NumberAnimation { duration: 240; easing.type: Easing.OutCubic } }
    property int _enTurno: 0
    property int _ocioso: 0           // latidos sin nada nuevo con la ficha a la vista (se deja leer antes de la ola)
    property int olaSerie: 0          // sube cada vez que la ola cruza: las teselas revelan lo nuevo
    readonly property bool _hay: _cola.length > 0 || _colaA.length > 0
    function invIo(y) { return y < 0.5 ? Math.pow(y / 4, 1 / 3) : 1 - Math.pow(2 * (1 - y), 1 / 3) / 2 }
    // el análisis va más rápido que el ojo: cada archivo entra al muro al instante y el microanálisis enseña los
    // últimos, uno a uno (7-dic: antes solo el último; el repaso del material llega de golpe y se veía uno solo)
    function _pedir(modo, nombre, ficha, texto, j) {
        var c = _colaA.slice()
        c.push({ "modo": modo, "nombre": nombre, "ficha": ficha, "texto": texto, "j": j || null })
        // (7-dic) el repaso del armado (fichas, IA y caras: ~12) llega de golpe y se ve entero; con un análisis de
        // verdad, que manda sin parar, la cola guarda solo los últimos
        _colaA = c.length > 12 ? c.slice(c.length - 12) : c
        _despierta()
    }
    function _despierta() { if (!latido.running && turno !== "ola" && fase === "muro") { _tic(); latido.restart() } }
    Timer { id: latido; repeat: true; interval: 780; onTriggered: raiz._tic() }
    // (5-dic) un veredicto con algo que contar (un pedazo fuera, una descartada) se queda lo que dura su animación;
    // la toma limpia pasa rápido
    function _pausaDe(j, cola) {
        var prisa = cola > 8
        if (j.veredicto === "fuera") return j.tipo === "foto" && prisa ? 1420 : prisa ? 1560 : 2350     // sin dejar la tarjeta vacía
        if (_conMalo(j.mapa)) return prisa ? 1500 : 2300
        return prisa ? 400 : 820
    }
    function _alMuro(j) {
        var i = ponerEnMuro(j.archivo)
        mMuro.set(i, { "juicio": j.veredicto, "motivo": j.veredicto === "fuera" ? (j.texto || "") : "", "tira": j.mapa || "",
                       "marca": mMuro.get(i).marca + 1 })
    }
    function _tic() {
        if (turno === "ola") return
        if (fase !== "muro") { latido.stop(); return }
        if (turno === "micro") {
            // la ficha se queda un par de latidos si no llega otra; con 4 vistas (8 si hay cola), le toca al muro
            if (!_hay) { if (++_ocioso >= 2) _olear(); return }
            if (_enTurno >= (_cola.length > 8 ? 8 : 4)) { _olear(); return }
        }
        if (!_hay) { latido.stop(); return }
        if (turno === "muro") { turno = "micro"; _enTurno = 0; microVis = 1 }
        _enTurno++; _ocioso = 0
        if (_colaA.length) {
            // primero lo del análisis y la IA: llega antes que los veredictos del armado (como en el ejemplo)
            var ca = _colaA.slice(), p = ca.shift()
            _colaA = ca
            var fueraA = p.modo === "analiza" ? _fueraDe(p.ficha) : ""
            if (fueraA !== "") {                    // la que queda fuera: la ola la tira del muro
                var sa = ponerEnMuro(p.nombre)
                mMuro.set(sa, { "juicio": "fuera", "motivo": fueraA, "marca": mMuro.get(sa).marca + 1 })
            }
            _mostrar(p.modo, p.nombre, p.ficha, fueraA !== "" ? fueraA : p.texto, fueraA !== "" ? "fuera" : "", p.j)
            // (7-dic) lo que dijo la IA se tiene que poder leer: en el repaso llegan juntas y pasaban en menos de 1 s
            latido.interval = fueraA !== "" || p.modo === "caras" ? 2600 : p.modo === "ia" ? (_colaA.length > 3 ? 1500 : 2400)
                            : /→/.test(p.ficha) ? 2000 : _colaA.length > 3 ? 420 : 780
        } else if (_cola.length) {
            var c = _cola.slice(), j = c.shift()       // una lista NUEVA: con la misma, QML no avisa del cambio
            // con mucha cola, las tomas limpias solo se anotan en el muro (la ola las enseña): el tiempo es para las
            // que tienen algo que contar
            for (var salto = 0; c.length > 10 && salto < 12 && j.veredicto === "sirve" && !_conMalo(j.mapa); salto++) { _alMuro(j); j = c.shift() }
            // la que aún no tiene su miniatura deja pasar a otra que sí: el porqué se enseña SOBRE la imagen
            if (fotoDe(j.archivo) === "")
                for (var q = 0; q < Math.min(c.length, 8); q++)
                    if (fotoDe(c[q].archivo) !== "") { var o = c[q]; c[q] = j; j = o; break }
            _cola = c
            _alMuro(j)
            _mostrar("juicio", j.archivo, "", j.texto, j.veredicto, j)
            latido.interval = _pausaDe(j, c.length)
        }
        latido.restart()
    }
    // se cierra el turno del microanálisis: la ola cruza el muro y revela
    function _olear() {
        latido.stop()
        microVis = 0
        if (!vivo || fase !== "muro") {
            turno = "muro"; olaSerie++
            if (_hay && fase === "muro") latido.restart()
            return
        }
        turno = "ola"
        olaA.restart()
    }
    function _finOla() { turno = "muro"; if (_hay) _despierta() }
    function _soltarTurno() { latido.stop(); olaA.stop(); ola.f = 1; turno = "muro"; microVis = 0; _enTurno = 0; _ocioso = 0 }
    onEventosChanged: {
        var ev = eventos || {}, i
        // «lo que hace ahora»
        var f = ev.feed || []
        if (!f.length) { if (mFeed.count) mFeed.clear(); _ultimoFeed = 0 }
        else {
            var nuevos = f.filter(function (x) { return x.id > raiz._ultimoFeed })
            for (i = nuevos.length - 1; i >= 0; i--)
                mFeed.insert(0, { "fid": nuevos[i].id, "icono": nuevos[i].icono, "texto": nuevos[i].texto, "hora": nuevos[i].hora })
            if (nuevos.length) _ultimoFeed = nuevos[0].id
            while (mFeed.count > 7) mFeed.remove(mFeed.count - 1)
        }
        // cada archivo que el análisis acaba de medir (con su ficha): a su tesela
        var vs = ev.vistos || []
        if (!vs.length) _ultimoVisto = 0
        for (i = vs.length - 1; i >= 0; i--) {
            if (vs[i].id <= _ultimoVisto) continue
            _ultimoVisto = vs[i].id
            var s = ponerEnMuro(vs[i].archivo)
            mMuro.set(s, { "nit": nitDe(vs[i].ficha), "marca": mMuro.get(s).marca + 1 })
            _pedir("analiza", vs[i].archivo, vs[i].ficha, "")
        }
        // la toma que la IA mira y lo que dice de ella
        if (ev.ia) {
            var ck = ev.ia.n + "|" + ev.ia.archivo
            if (ck !== _iaClave) {
                _iaClave = ck
                s = ponerEnMuro(ev.ia.archivo)
                mMuro.set(s, { "ia": true, "marca": mMuro.get(s).marca + 1 })
                _pedir("ia", ev.ia.archivo, "", ev.ia.texto)
            }
        } else _iaClave = ""
        // (7-dic) una foto con sus caras y la festejada en oro (caras.repaso)
        if (ev.caras) {
            if (ev.caras.id !== _carasId) {
                _carasId = ev.caras.id
                ponerEnMuro(ev.caras.archivo)
                _pedir("caras", ev.caras.archivo, "", "", ev.caras)
            }
        } else _carasId = 0
        // el veredicto del armado por toma («sirve: …» / «fuera: motivo»)
        var jl = (ev.juicio && ev.juicio.lista) || []
        if (!ev.juicio) _ultimoJuicio = 0
        var c = _cola.slice(), llego = false
        for (i = 0; i < jl.length; i++) {
            if (jl[i].id <= _ultimoJuicio) continue
            _ultimoJuicio = jl[i].id
            c.push(jl[i]); llego = true
        }
        if (llego) {
            // (5-dic) si no caben, primero se van las tomas limpias (la ola las enseña en el muro) y después las fotos
            // repetidas: antes se perdían las primeras, que eran justo las tomas con algo que contar
            if (c.length > 60) {
                for (i = 0; i < c.length && c.length > 60; ) { if (c[i].veredicto === "sirve" && !_conMalo(c[i].mapa)) { _alMuro(c[i]); c.splice(i, 1) } else i++ }
                for (i = c.length - 1; i >= 0 && c.length > 60; i--) if (c[i].texto === "repetida") c.splice(i, 1)
                if (c.length > 60) c = c.slice(c.length - 60)
            }
            _cola = c
            juzgando = true
            _despierta()
        }
        // los capítulos del video que se arma y por cuál va DaVinci
        var cp = ev.capitulos
        if (!cp) { if (capId !== -1) { capId = -1; caps = []; capVersion = ""; capK = -1; capF = 0; capPuestos = false } }
        else {
            if (cp.id !== capId) {
                capId = cp.id; capVersion = cp.version || ""
                var noms = [], d = {}
                for (i = 0; i < cp.lista.length; i++) {
                    var l = [cp.lista[i].portada || ""].concat(cp.lista[i].fotos || []).concat(cp.lista[i].tomas || [])
                    for (var w = 0; w < l.length; w++) if (l[w] && noms.indexOf(l[w]) < 0) noms.push(l[w])
                }
                for (var q in _tomasDe) d[q] = _tomasDe[q]
                d[_claveVideo(capVersion)] = noms
                _tomasDe = d
                capK = -1; capF = 0; capPuestos = false
                caps = cp.lista
                juzgando = false; _cola = []; _colaA = []; _soltarTurno()
                for (var z = 0; z < mMuro.count; z++) if (mMuro.get(z).juicio === "fuera") _vaciar(z)   // las descartadas no van al mazo
            }
            capK = cp.k; capF = cp.f; capPuestos = !!cp.puestos
        }
    }
    function _norm(o, campos) { var r = {}; for (var k in campos) r[k] = (o && o[k] !== undefined && o[k] !== null) ? o[k] : campos[k]; return r }
    // las que ya están se actualizan en su sitio; solo se agregan o quitan las de más (clear() las hacía parpadear)
    function _sync(m, l, campos) {
        l = l || []
        while (m.count > l.length) m.remove(m.count - 1)
        for (var j = 0; j < l.length; j++) {
            if (j < m.count) m.set(j, _norm(l[j], campos))
            else m.append(_norm(l[j], campos))
        }
    }
    onPasosChanged: _sync(mPasos, pasos, { "clave": "", "nombre": "", "estado": "pendiente", "detalle": "",
                                           "tiempo": "", "pct": -1.0, "desde": 0.0, "resta": -1.0 })
    onVersionesChanged: _sync(mVers, versiones, { "etq": "", "estado": "cola", "texto": "", "pct": 0.0, "detalle": "",
                                                  "hora": "", "ruta": false, "nombre": "" })

    // el paso que corre y su detalle («37 de 90», «62 %»)
    readonly property var pasoActivo: {
        for (var i = 0; i < pasos.length; i++) if (pasos[i].estado === "activo") return pasos[i]
        return null
    }
    readonly property string escena: final !== "" ? "final" : (pasoActivo ? pasoActivo.clave : "analizar")
    readonly property string detalleActivo: pasoActivo ? (pasoActivo.detalle || "") : ""
    readonly property var versionRender: {
        for (var i = 0; i < versiones.length; i++) if (versiones[i].estado === "render") return versiones[i]
        return null
    }
    readonly property string etqRender: versionRender ? (versionRender.etq || "") : ""
    property string _etqCuadro: ""
    onEtqRenderChanged: if (etqRender !== "") _etqCuadro = etqRender
    // sin contar los pasos que este trabajo no hace («Renderizar lo editado»: «Paso 2 de 3»)
    readonly property int numeroPaso: {
        var n = 0
        for (var i = 0; i < pasos.length; i++) {
            if (pasos[i].estado === "saltado") continue
            n++
            if (pasos[i].estado === "activo") return n
        }
        return 0
    }
    readonly property int cuantosPasos: {
        var n = 0
        for (var i = 0; i < pasos.length; i++) if (pasos[i].estado !== "saltado") n++
        return n
    }
    // cuánto le falta al paso que corre: lo calcula progreso.py con lo mismo que el total
    readonly property string faltaPaso: {
        if (final !== "" || !pasoActivo) return ""
        if (pasoActivo.resta === -2) return ""               // pasado lo estimado no se dice nada
        if (!(pasoActivo.resta >= 0)) return ""
        var resta = pasoActivo.resta / 60
        return resta < 1 ? "este paso menos de 1 min" : "este paso ~" + Math.round(resta) + " min"
    }
    readonly property string tituloAhora: final === "ok" || final === "aviso" ? "Listo"
                                          : final === "error" ? (/^Cancelado/.test(finalTexto) ? "Cancelado" : "Se detuvo")    // el detalle va en la escena
                                          : (pasoActivo ? (pasoActivo.nombre || "") : "Preparando")
    function nombreVersion(etq) {
        etq = etq || ""
        if (/\dmin$/.test(etq)) return etq.replace("min", " min").replace("VERTICAL", "Vertical")
        etq = etq.replace(/ HORIZONTAL$/, "")
        return etq.charAt(0) + etq.slice(1).toLowerCase()
    }
    // el avance del paso que corre (0-1) o -1 si no hay cuenta
    readonly property real pctActivo: pasoActivo && pasoActivo.pct !== undefined && pasoActivo.pct >= 0 ? pasoActivo.pct : -1

    // ---- qué se ve en la escena: el muro (analizar, IA, elegir tomas) · los capítulos · el cuadro del render
    readonly property string faseCalc: (escena === "render" || escena === "master" || (escena === "final" && final !== "error")) ? "cuadro"
        : ((escena === "armar" || escena === "revisar") && caps.length > 0 && !juzgando) ? "caps" : "muro"
    property string fase: "muro"
    onFaseCalcChanged: if (final !== "error") fase = faseCalc
    onFaseChanged: if (fase !== "muro") _soltarTurno()
    // las tomas reales del video que se renderiza (las de sus capítulos; si no se saben, las del material)
    function nombresDe(etq) { return _tomasDe[_claveVideo(etq)] || [] }
    function portadaDe(etq, orden) {
        var n = nombresDe(etq)
        for (var i = 0; i < n.length; i++) { var x = fotoDe(n[i]); if (x) return x }
        return fotos.length ? fotos[orden % fotos.length] : ""
    }
    readonly property var tomasCuadro: {
        var n = nombresDe(_etqCuadro), r = [], i, x
        for (i = 0; i < n.length; i++) { x = fotoDe(n[i]); if (x && r.indexOf(x) < 0) r.push(x) }
        if (r.length === 0) for (i = 0; i < fotos.length && r.length < 27; i++) r.push(fotos[i])
        return r.slice(0, 27)
    }

    implicitHeight: px(1180)          // lo mínimo con que se ve bien; Python la estira a toda la página

    // al empezar a trabajar todo aparece por partes y el muro entra girando (Python llama entrar())
    property double entradaMs: 0
    function entrar() {
        entradaMs = Date.now()
        enPagina = true
        recienListo = ""
        mMuro.clear(); _turno = 0; _ultimoVisto = 0; _ultimoJuicio = 0; _iaClave = ""; _cola = []; juzgando = false
        _colaA = []; _soltarTurno()
        mModo = ""; mNombre = ""; mFicha = ""; mTexto = ""; mVeredicto = ""; mMapa = ""; mCara = ""; mGemela = ""; mValor = -1; mId++
        marco.srcA = ""; marco.srcB = ""
        capId = -1; caps = []; capVersion = ""; capK = -1; capF = 0; capPuestos = false; _tomasDe = ({}); _etqCuadro = ""
        fase = faseCalc
        _llenarMuro()
        raiz.opacity = 0; baja.y = quieto_ ? 0 : u(18)
        cabeza.opacity = 0; centro.opacity = 0; abajo.opacity = 0
        entra.restart()
        if (!quieto_) { entra3d.restart(); primerGolpe.restart() }
    }
    transform: Translate { id: baja; y: 0 }
    SequentialAnimation {
        id: entra
        ParallelAnimation {
            NumberAnimation { target: raiz; property: "opacity"; to: 1; duration: 200; easing.type: Easing.OutCubic }
            NumberAnimation { target: baja; property: "y"; to: 0; duration: 320; easing.type: Easing.OutQuint }
            NumberAnimation { target: cabeza; property: "opacity"; to: 1; duration: 260; easing.type: Easing.OutCubic }
        }
        NumberAnimation { target: centro; property: "opacity"; to: 1; duration: 260; easing.type: Easing.OutCubic }
        NumberAnimation { target: abajo; property: "opacity"; to: 1; duration: 240; easing.type: Easing.OutCubic }
    }
    // «Volver al inicio»: la pantalla se funde y baja un poco; después Python vuelve al Inicio
    SequentialAnimation {
        id: salida
        ParallelAnimation {
            NumberAnimation { target: raiz; property: "opacity"; to: 0; duration: raiz.quieto_ ? 0 : 200; easing.type: Easing.InCubic }
            NumberAnimation { target: baja; property: "y"; to: raiz.quieto_ ? 0 : raiz.u(14); duration: raiz.quieto_ ? 0 : 220; easing.type: Easing.InCubic }
        }
        ScriptAction { script: { raiz.volverClic(); restaurar.restart() } }
    }
    Timer { id: restaurar; interval: 400; onTriggered: { raiz.opacity = 1; baja.y = 0 } }

    // cada cambio de paso es un MOMENTO: la escena da una patada, una ola de luz cruza el muro y el nombre del paso
    // pasa en grande (un segundo)
    property real patada: 0
    NumberAnimation { id: patadaA; target: raiz; property: "patada"; from: 0.035; to: 0; duration: 620; easing.type: Easing.OutCubic }
    Timer { id: primerGolpe; interval: 520; onTriggered: raiz.golpe() }
    function golpe() {
        if (!vivo) return
        patadaA.restart()
        var n = function (x) { return (x < 10 ? "0" : "") + x }
        if (final === "ok" || final === "aviso") titular.decir("TERMINADO", "Listo")
        else if (final === "" && pasoActivo) titular.decir(numeroPaso > 0 ? n(numeroPaso) + "  /  " + n(cuantosPasos) : "", pasoActivo.nombre || "")
    }
    onEscenaChanged: {
        if (turno === "micro" && !(mModo === "juicio" && escena === "armar")) _olear()
        if (entradaMs > 0 && Date.now() - entradaMs > 900) Qt.callLater(golpe)
    }
    onVecesListoChanged: if (vivo && recienListo !== "" && final === "") titular.decir("LISTO", nombreVersion(recienListo))

    // ================================================================== ARRIBA: el paso, el % de todo y «Cancelar»
    Item {
        id: cabeza
        width: parent.width
        height: raiz.u(150)

        Text {
            x: raiz.u(60); y: raiz.u(28)
            text: (raiz.evento !== "" ? raiz.evento.toUpperCase() + "  ·  " : "") + (raiz.final === "error" ? "SE DETUVO" : raiz.final !== "" ? "TERMINADO" : "ARMANDO")
            color: raiz.gris; font.family: raiz.familia; font.pixelSize: raiz.u(15); font.letterSpacing: raiz.u(3)
        }
        Text {
            id: tituloPaso
            x: raiz.u(58); y: raiz.u(48)
            width: parent.width / 2 - raiz.u(300)
            text: raiz.tituloAhora
            elide: Text.ElideRight; fontSizeMode: Text.HorizontalFit; minimumPixelSize: raiz.u(24)
            color: raiz.final === "error" ? "#FF8A80" : raiz.blanco
            font.family: raiz.familia; font.pixelSize: raiz.u(40); font.weight: Font.Bold
            onTextChanged: if (raiz.vivo) cambiaTitulo.restart()
            transform: Translate { id: tituloSube; y: 0 }
            ParallelAnimation {
                id: cambiaTitulo
                NumberAnimation { target: tituloPaso; property: "opacity"; from: 0; to: 1; duration: 320; easing.type: Easing.OutCubic }
                NumberAnimation { target: tituloSube; property: "y"; from: raiz.u(10); to: 0; duration: 360; easing.type: Easing.OutQuint }
            }
        }
        Text {
            id: lineaAhora
            x: raiz.u(60); y: raiz.u(104)
            width: parent.width / 2 - raiz.u(300)
            elide: Text.ElideRight
            text: raiz.final === "error" ? "" : raiz.final !== "" ? raiz.finalTexto : raiz.ahora
            color: raiz.claro; font.family: raiz.familia; font.pixelSize: raiz.u(19)
            onTextChanged: if (raiz.vivo) cambiaAhora.restart()
            NumberAnimation { id: cambiaAhora; target: lineaAhora; property: "opacity"; from: 0; to: 1; duration: 350; easing.type: Easing.OutCubic }
        }

        // ---- el % de todo, al centro
        property real visto: raiz.progreso
        Behavior on visto { NumberAnimation { duration: 700; easing.type: Easing.OutCubic } }
        Text {
            anchors.horizontalCenter: parent.horizontalCenter; y: raiz.u(14)
            text: Math.round((raiz.final === "ok" || raiz.final === "aviso" ? 1 : cabeza.visto) * 100) + "%"
            color: raiz.blanco; font.family: raiz.familia; font.pixelSize: raiz.u(68); font.weight: Font.Bold
        }
        Text {
            anchors.horizontalCenter: parent.horizontalCenter; y: raiz.u(102)
            width: Math.min(implicitWidth, raiz.u(560)); elide: Text.ElideRight
            // «Lleva 12:34 · Listo a las 21:05 · faltan 8 min · este paso: faltan ~3 min»: el reloj cuenta cada segundo
            text: raiz.final === "ok" || raiz.final === "aviso" ? "Terminado" : raiz.final === "error" ? ""
                  : raiz.eta + (raiz.eta && raiz.faltaPaso ? "  ·  " : "") + raiz.faltaPaso
            textFormat: Text.RichText
            color: raiz.claro; font.family: raiz.familia; font.pixelSize: raiz.u(16)
        }
        Rectangle {
            id: carril
            anchors.horizontalCenter: parent.horizontalCenter; y: raiz.u(132)
            width: raiz.u(320); height: raiz.u(3); radius: height / 2; color: "#1FFFFFFF"
            RectangularShadow { width: carrilLleno.width; height: parent.height; radius: height / 2; blur: raiz.u(10)
                color: raiz.fase === "cuadro" ? Qt.rgba(226 / 255, 176 / 255, 79 / 255, 0.6) : Qt.rgba(1, 1, 1, 0.45) }
            Rectangle {
                id: carrilLleno
                height: parent.height; radius: height / 2
                width: parent.width * (raiz.final === "ok" || raiz.final === "aviso" ? 1 : cabeza.visto)
                color: raiz.fase === "cuadro" ? raiz.oro : raiz.blanco
                Behavior on color { ColorAnimation { duration: 400 } }
            }
        }

        // ---- «Cancelar» (al terminar se va: abajo del cuadro quedan «Abrir carpeta» y «Volver al inicio»)
        Item {
            id: botonCancelar
            anchors.right: parent.right; anchors.rightMargin: raiz.u(56)
            y: raiz.u(40)
            width: textoCancelar.implicitWidth + raiz.u(48); height: raiz.u(44)
            visible: opacity > 0.01
            opacity: raiz.final !== "" ? 0 : raiz.cancelarActivo ? 1 : 0.55
            Behavior on opacity { NumberAnimation { duration: 220 } }
            scale: zonaC.pressed ? 0.96 : zonaC.containsMouse && raiz.cancelarActivo ? 1.03 : 1
            Behavior on scale { NumberAnimation { duration: zonaC.pressed ? 90 : 300; easing.type: zonaC.pressed || raiz.quieto_ ? Easing.OutQuad : Easing.OutBack; easing.overshoot: 2.2 } }
            Vidrio { anchors.fill: parent; radio: height / 2; tinteA: 0.07
                encima: zonaC.containsMouse && raiz.cancelarActivo; apretado: zonaC.pressed }
            Text { id: textoCancelar; anchors.centerIn: parent
                text: raiz.cancelarTexto
                color: "#F4F5F5"; font.family: raiz.familia; font.pixelSize: raiz.u(16); font.weight: Font.DemiBold }
            MouseArea { id: zonaC; anchors.fill: parent; hoverEnabled: true
                enabled: raiz.cancelarActivo && raiz.final === ""; cursorShape: Qt.PointingHandCursor
                onClicked: raiz.cancelarClic() }
        }
    }

    // ================================================================== CENTRO: la escena y, a la derecha, los videos
    Item {
        id: centro
        x: raiz.u(60); y: cabeza.height
        width: parent.width - raiz.u(116)
        height: abajo.y - y - raiz.u(8)

        // la luz de la toma que se mira: su miniatura muy chica, desenfocada UNA vez (solo se rehace al cambiar de
        // toma). La foto va metida hacia dentro y el desenfoque la deshace hacia los bordes: un resplandor sin
        // rectángulo ni costuras
        Item {
            id: ambi
            x: -raiz.u(30); y: -raiz.u(16); width: escenario.width + raiz.u(60); height: escenario.height + raiz.u(32)
            readonly property string url: raiz.fase === "muro" ? (raiz.mNombre !== "" ? raiz.fotoDe(raiz.mNombre) : (raiz.fotos.length ? raiz.fotos[0] : ""))
                : raiz.fase === "caps" ? (raiz.caps.length ? raiz.fotoDe(raiz.caps[Math.max(0, Math.min(raiz.caps.length - 1, raiz.capK))].portada || "") : "")
                : marco.srcB
            property bool lado: false
            onUrlChanged: ambi.poner()
            function poner() {                      // (5-dic) con su nombre: suelto daba «not an lvalue» al abrir
                if (ambi.url === "") return
                if (ambi.lado) ambiA.source = ambi.url; else ambiB.source = ambi.url
                ambi.lado = !ambi.lado
            }
            opacity: 0.17
            // chica (192 x 108) y estirada: así el desenfoque alcanza a toda la escena. (7-dic, MEDIDO) cada foto en SU
            // capa desenfocada, quieta por dentro; el cruce de 700 ms mueve la opacidad de la capa (antes cruzaban
            // DENTRO de una sola capa: se rehacía en cada cuadro y el QQuickWidget pedía el doble, ~120 c/s)
            Item {
                width: 192; height: 108
                transform: Scale { xScale: ambi.width / 192; yScale: ambi.height / 108 }
                opacity: ambi.lado ? 0 : 1; Behavior on opacity { NumberAnimation { duration: 700 } }
                visible: opacity > 0.001
                layer.enabled: true; layer.smooth: true
                layer.effect: MultiEffect { blurEnabled: true; blurMax: 48; blur: 1.0; saturation: 0.2; autoPaddingEnabled: false }
                Image { id: ambiA; x: 40; y: 26; width: 112; height: 56; fillMode: Image.PreserveAspectCrop; smooth: true
                    asynchronous: true; sourceSize: Qt.size(48, 28) }
            }
            Item {
                width: 192; height: 108
                transform: Scale { xScale: ambi.width / 192; yScale: ambi.height / 108 }
                opacity: ambi.lado ? 1 : 0; Behavior on opacity { NumberAnimation { duration: 700 } }
                visible: opacity > 0.001
                layer.enabled: true; layer.smooth: true
                layer.effect: MultiEffect { blurEnabled: true; blurMax: 48; blur: 1.0; saturation: 0.2; autoPaddingEnabled: false }
                Image { id: ambiB; x: 40; y: 26; width: 112; height: 56; fillMode: Image.PreserveAspectCrop; smooth: true
                    asynchronous: true; sourceSize: Qt.size(48, 28) }
            }
        }

        Item {
            id: escenario
            width: parent.width - raiz.u(334); height: parent.height
            clip: true
            // (8-dic, mejora 88) si el trabajo se detiene con error, la escena tiembla una vez (6 px, 420 ms) antes
            // de la cruz; con «menos movimiento», nada
            transform: Translate { id: tiembla; x: 0 }
            SequentialAnimation {
                id: temblor
                NumberAnimation { target: tiembla; property: "x"; to: raiz.u(6); duration: 50; easing.type: Easing.OutQuad }
                NumberAnimation { target: tiembla; property: "x"; to: -raiz.u(6); duration: 90; easing.type: Easing.InOutQuad }
                NumberAnimation { target: tiembla; property: "x"; to: raiz.u(4); duration: 80; easing.type: Easing.InOutQuad }
                NumberAnimation { target: tiembla; property: "x"; to: -raiz.u(2); duration: 80; easing.type: Easing.InOutQuad }
                NumberAnimation { target: tiembla; property: "x"; to: 0; duration: 120; easing.type: Easing.OutCubic }
            }
            Connections {
                target: raiz
                function onFinalChanged() {
                    if (raiz.final === "error" && !raiz.quieto_ && raiz.visible) temblor.restart()
                }
            }


            // ---- el lienzo de la escena: 1150 x 650, ajustado al hueco
            Item {
                id: lienzo
                readonly property real ke: Math.min(escenario.width / 1150, escenario.height / 650)
                // (5-dic) las capas con esquinas curvas (máscara) se pintan al tamaño que se VE, no al del lienzo
                readonly property real nitido: Math.max(0.5, ke) * Math.max(1, Screen.devicePixelRatio)
                width: 1150; height: 650
                scale: ke; transformOrigin: Item.TopLeft
                x: (escenario.width - 1150 * ke) / 2; y: (escenario.height - 650 * ke) / 2

                Item {
                    id: camara
                    anchors.fill: parent
                    scale: 1 + raiz.patada

                    // ============================================ EL MURO y el microanálisis
                    Item {
                        id: capaMuro
                        anchors.fill: parent
                        property real vis: raiz.fase === "muro" ? 1 : 0
                        Behavior on vis { NumberAnimation { duration: 1100 } }
                        visible: vis > 0

                        // ---- el muro: 8 x 4 teselas con las tomas reales (entra girando en 3D)
                        Item {
                            id: muro
                            anchors.fill: parent
                            opacity: 1 - 0.82 * raiz.microVis        // (7-dic) tenue detrás de la ficha, como en el ejemplo
                            readonly property int casillas: Math.min(32, mMuro.count + (raiz.eventos.analiza && raiz.eventos.analiza.total > mMuro.count ? 1 : 0))
                            property real y0: 137 + (4 - Math.max(1, Math.ceil(casillas / 8))) * 48
                            Behavior on y0 { enabled: raiz.vivo; NumberAnimation { duration: 700; easing.type: Easing.InOutCubic } }
                            property real e3: 1
                            NumberAnimation { id: entra3d; target: muro; property: "e3"; from: 0; to: 1; duration: 1500; easing.type: Easing.InOutCubic }
                            transform: [
                                Rotation { origin.x: 575; origin.y: 325; axis { x: 1; y: 0; z: 0 } angle: 58 * (1 - muro.e3) },
                                Rotation { origin.x: 575; origin.y: 325; axis { x: 0; y: 1; z: 0 } angle: -28 * (1 - muro.e3) }
                            ]
                            // «+417»: los archivos que no caben en el muro
                            Rectangle {
                                readonly property int resto: raiz.eventos.analiza ? raiz.eventos.analiza.total - mMuro.count : 0
                                visible: resto > 0 && opacity > 0.01
                                readonly property int sitio: Math.min(mMuro.count, 31)
                                x: 17 + (sitio % 8) * 140; y: muro.y0 + Math.floor(sitio / 8) * 96; width: 132; height: 88; radius: 6.5
                                color: "#121618"; border.color: "#2A3034"
                                opacity: raiz.fase === "muro" ? 1 : 0
                                Behavior on opacity { NumberAnimation { duration: 300 } }
                                Text { anchors.centerIn: parent; text: "+" + parent.resto; color: raiz.gris
                                    font.family: raiz.familia; font.pixelSize: 26; font.weight: Font.DemiBold }
                            }
                            // (7-dic) el ecualizador bajo el muro: 56 barras que saltan con cada golpe, más altas al centro
                            Item {
                                id: eq
                                readonly property real base: muro.y0 + Math.max(1, Math.ceil(muro.casillas / 8)) * 96 + 92
                                opacity: raiz.oyendo ? 1 - 0.85 * raiz.microVis : 0
                                Behavior on opacity { NumberAnimation { duration: 400 } }
                                visible: opacity > 0.01
                                readonly property real golpe: Math.exp(-(raiz.eqT % 0.577) * 7)
                                readonly property int paso: Math.floor(raiz.eqT / 0.577)
                                RectangularShadow { x: 17; y: eq.base - 22; width: 1112; height: 26; radius: 13; blur: 36; spread: 0
                                    color: "#3AE2B04F"; opacity: 0.4 + 0.6 * eq.golpe }
                                Repeater {
                                    model: 56
                                    Rectangle {
                                        readonly property real e: Math.max(0, Math.min(1, eq.golpe * (0.35 + 0.65 * raiz.ruido(index + eq.paso * 13)) * (1 - Math.abs(index - 28) / 40)
                                                                                + 0.12 * (0.5 + 0.5 * Math.sin((raiz.eqT + index * 0.13) * 3.7))))
                                        x: 17 + index * 19.86; width: 10; radius: 3
                                        height: 6 + 80 * e; y: eq.base - height
                                        color: e > 0.6 ? "#FFF1CF" : raiz.oro
                                    }
                                }
                            }
                            // la ola de luz: al pasar, cada toma enseña lo que se midió de ella
                            Item {
                                id: ola
                                property real f: 1
                                SequentialAnimation {
                                    id: olaA
                                    PauseAnimation { duration: 200 }
                                    ScriptAction { script: raiz.olaSerie++ }
                                    // (5-dic, la persona: «no me gusta ese barrido de luz») sin luz que cruce: `f` solo
                                    // lleva el tiempo del turno del muro; cada tesela se revela con su salto, en cascada
                                    NumberAnimation { target: ola; property: "f"; from: 0; to: 1; duration: 1900 }
                                    ScriptAction { script: raiz._finOla() }
                                }
                                visible: false
                            }
                            Repeater {
                                model: mMuro
                                Item {
                                    id: tes
                                    readonly property int i: index
                                    readonly property string nombre: model.nombre
                                    readonly property int nit: model.nit
                                    readonly property int marca: model.marca
                                    readonly property string juicio: model.juicio
                                    readonly property bool ia: model.ia
                                    readonly property bool actual: nombre !== "" && nombre === raiz.mNombre && raiz.turno === "micro"
                                    property string url: ""
                                    readonly property string urlViva: nombre === "" ? "" : raiz.fotoDe(nombre)
                                    onUrlVivaChanged: if (urlViva !== "") url = urlViva
                                    // lo que la tesela ENSEÑA: se pone al día cuando le pasa la ola
                                    property int marcaVista: 0
                                    property int nitV: -1
                                    property string juicioV: ""
                                    property bool iaV: false
                                    property string motivoV: ""       // (5-dic) por qué cae, en su banda roja
                                    property var tiraV: []            // la que sirve a medias: sus pedazos (oro y rojo)
                                    function revelar() {
                                        nitV = nit; juicioV = juicio; iaV = ia; marcaVista = marca; motivoV = model.motivo
                                        tiraV = juicio === "sirve" && raiz._conMalo(model.tira) ? raiz.tramosDe(model.tira) : []
                                    }
                                    property real giro: 0
                                    property real destello: 0
                                    property real pastilla: 1
                                    property real cae: 0
                                    property real entro: raiz.quieto_ ? 1 : 0
                                    Component.onCompleted: { url = urlViva; if (!raiz.quieto_) nace.start() }
                                    SequentialAnimation { id: nace
                                        PauseAnimation { duration: 50 * ((tes.i % 8) + Math.floor(tes.i / 8)) }
                                        NumberAnimation { target: tes; property: "entro"; to: 1; duration: 500; easing.type: Easing.OutCubic } }
                                    onNombreChanged: {
                                        revela.stop(); caida.stop(); cae = 0
                                        nitV = -1; juicioV = ""; iaV = false; marcaVista = 0; motivoV = ""; tiraV = []
                                        url = raiz.fotoDe(nombre)
                                        if (nombre !== "" && raiz.vivo) vuelta.restart()
                                    }
                                    NumberAnimation { id: vuelta; target: tes; property: "giro"; from: 90; to: 0; duration: 380; easing.type: Easing.OutBack }
                                    Connections {
                                        target: raiz
                                        function onOlaSerieChanged() {
                                            if (tes.marca === tes.marcaVista || tes.nombre === "") return
                                            if (!raiz.vivo) { tes.revelar(); if (tes.juicioV === "fuera") raiz._vaciar(tes.i); return }
                                            // en cascada, de la esquina de arriba a la de abajo (toda en ~0,4 s)
                                            esperaOla.duration = Math.round(34 * ((tes.i % 8) + Math.floor(tes.i / 8) * 1.5))
                                            revela.restart()
                                        }
                                    }
                                    SequentialAnimation { id: revela
                                        PauseAnimation { id: esperaOla; duration: 0 }
                                        ScriptAction { script: { tes.revelar(); flash.restart(); if (tes.juicioV === "fuera") caida.restart() } } }
                                    property real pop: 0              // el salto al revelarse
                                    ParallelAnimation { id: flash
                                        SequentialAnimation {
                                            NumberAnimation { target: tes; property: "pop"; from: 0; to: 1; duration: 110; easing.type: Easing.OutCubic }
                                            NumberAnimation { target: tes; property: "pop"; to: 0; duration: 320; easing.type: Easing.OutBack } }
                                        NumberAnimation { target: tes; property: "destello"; from: 1; to: 0; duration: 540; easing.type: Easing.OutCubic }
                                        NumberAnimation { target: tes; property: "pastilla"; from: 0; to: 1; duration: 300; easing.type: Easing.OutBack } }
                                    SequentialAnimation { id: caida
                                        PauseAnimation { duration: tes.motivoV !== "" ? 850 : 450 }       // el motivo se alcanza a leer
                                        NumberAnimation { target: tes; property: "cae"; from: 0; to: 1; duration: raiz.quieto_ ? 1 : 720; easing.type: Easing.InQuad }
                                        ScriptAction { script: raiz._vaciar(tes.i) } }
                                    // del muro al mazo cuando llegan los capítulos
                                    property real alMazo: raiz.fase === "muro" ? 0 : 1
                                    Behavior on alMazo { SequentialAnimation {
                                        PauseAnimation { duration: 12 * tes.i }
                                        NumberAnimation { duration: 550; easing.type: Easing.InOutCubic } } }
                                    readonly property real gx: 17 + (i % 8) * 140
                                    readonly property real gy: muro.y0 + Math.floor(i / 8) * 96
                                    x: raiz.mix(gx, 575 - 44 + (i - 15) * 12, alMazo)
                                    y: raiz.mix(gy, 582 - (i % 3) * 5, alMazo) + 760 * cae * cae
                                    width: raiz.mix(132, 88, alMazo); height: raiz.mix(88, 59, alMazo)
                                    rotation: (raiz.ruido(i) > 0.5 ? 55 : -55) * cae + (raiz.ruido(i + 40) - 0.5) * 22 * alMazo
                                    opacity: entro * (1 - cae) * (1 - raiz.seg(alMazo, 0.7, 1))
                                    visible: nombre !== "" && opacity > 0.01
                                    z: cae > 0 ? 40 : pop > 0.01 ? 20 : 1
                                    scale: 1 + 0.07 * pop + 0.05 * raiz.golpeMuro * (0.5 + 0.5 * Math.sin((i % 8) * 0.9 + Math.floor(i / 8) * 0.5 + raiz.eqT * 3))
                                    transform: Rotation { origin.x: tes.width / 2; origin.y: tes.height / 2; axis { x: 0; y: 1; z: 0 } angle: tes.giro }
                                    // (5-dic) esquinas curvas SIN máscara: la imagen va 2 px adentro y el marco opaco, de
                                    // 2,5 px y radio 6,5, tapa sus cuatro esquinas (vale mientras radio de adentro <= 2,4 x marco)
                                    Rectangle { anchors.fill: parent; anchors.margins: -5; radius: 11; color: "#000000"; opacity: 0.4 }
                                    Rectangle { anchors.fill: parent; radius: 6.5; color: "#121618" }
                                    Text { anchors.centerIn: parent; width: parent.width - 12; horizontalAlignment: Text.AlignHCenter; elide: Text.ElideMiddle
                                        visible: imgT.status !== Image.Ready
                                        text: tes.nombre; color: "#5C676B"; font.family: raiz.familia; font.pixelSize: 11 }
                                    Image { id: imgT; anchors.fill: parent; anchors.margins: 2; source: tes.url; fillMode: Image.PreserveAspectCrop
                                        asynchronous: true; sourceSize: Qt.size(264, 176) }
                                    Rectangle { anchors.fill: parent; anchors.margins: 2; color: "#C40F1113"; visible: tes.juicioV === "fuera" }
                                    // por qué cae: su motivo real en una banda roja (debajo del marco: sus esquinas quedan curvas)
                                    Rectangle {
                                        visible: tes.juicioV === "fuera" && tes.motivoV !== ""
                                        x: 2; y: parent.height - 2 - height; width: parent.width - 4; height: 21; color: "#F0C23B2A"
                                        opacity: (1 - tes.alMazo) * Math.min(1, tes.pastilla)
                                        Text { anchors.centerIn: parent; width: parent.width - 8; horizontalAlignment: Text.AlignHCenter; elide: Text.ElideRight
                                            text: tes.motivoV.toUpperCase(); color: "#FFFFFF"
                                            font.family: raiz.familia; font.pixelSize: 10; font.weight: Font.Bold; font.letterSpacing: 0.6 }
                                    }
                                    Rectangle { anchors.fill: parent; radius: 6.5; color: "transparent"
                                        border.width: 2.5
                                        border.color: tes.juicioV === "fuera" ? raiz.rojo : tes.actual ? "#FFFFFF" : tes.juicioV === "sirve" ? "#A98743" : "#262C30" }
                                    // al revelarse: un aro de su color que se abre y se va (sin destello de luz)
                                    Rectangle {
                                        visible: tes.destello > 0.01
                                        anchors.fill: parent; anchors.margins: -1 - 8 * (1 - tes.destello); radius: 7.5 + 8 * (1 - tes.destello)
                                        color: "transparent"; border.width: 2; opacity: 0.9 * tes.destello
                                        border.color: tes.juicioV === "fuera" ? raiz.rojo : raiz.oro
                                    }
                                    // la pastilla: la nitidez medida (en rojo si quedó fuera)
                                    Rectangle {
                                        visible: tes.juicioV !== "" || tes.nitV >= 0
                                        x: parent.width - width - 7; y: 7; height: 22; radius: 11
                                        width: tes.nitV >= 0 ? 34 : 22
                                        color: tes.juicioV === "fuera" ? raiz.rojo : raiz.oro
                                        scale: tes.pastilla; opacity: 1 - tes.alMazo     // en el mazo, sin pastilla
                                        Text { anchors.centerIn: parent; visible: tes.nitV >= 0; text: tes.nitV
                                            color: tes.juicioV === "fuera" ? "#FFFFFF" : "#101214"; font.family: raiz.familia; font.pixelSize: 13; font.weight: Font.Bold }
                                        Image { anchors.centerIn: parent; width: 13; height: 13; visible: tes.nitV < 0
                                            source: tes.juicioV === "fuera" ? "image://icono/x/FFFFFF/26" : "image://icono/check/101214/26" }
                                    }
                                    // la que sirve a medias: su tira a escala (oro lo bueno, rojo lo que queda fuera)
                                    Item {
                                        visible: tes.tiraV.length > 0
                                        x: 8; y: parent.height - 9; width: parent.width - 16; height: 3
                                        opacity: (1 - tes.alMazo) * tes.pastilla
                                        Rectangle { anchors.fill: parent; anchors.margins: -2; radius: 2; color: "#B0000000" }
                                        Repeater {
                                            model: tes.tiraV.length
                                            Rectangle {
                                                readonly property var t: tes.tiraV[index] || ({ "c": "b", "a": 0, "n": 0 })
                                                x: parent.width * t.a; width: Math.max(1.5, parent.width * t.n - 0.5); height: 3
                                                color: t.c === "b" ? raiz.oro : raiz.rojo
                                            }
                                        }
                                    }
                                    // la IA ya la miró
                                    Rectangle {
                                        visible: tes.iaV && tes.juicioV !== "fuera"; opacity: 1 - tes.alMazo
                                        x: 8; y: parent.height - 26; width: 26; height: 18; radius: 9; color: "#E6F4F5F5"
                                        Text { anchors.centerIn: parent; text: qsTr("IA"); color: "#101214"; font.family: raiz.familia; font.pixelSize: 10; font.weight: Font.Bold }
                                    }
                                }
                            }
                        }

                        // ---- MICROANÁLISIS: la toma de ahora en grande, con lo que se MIDIÓ de ella (980 x 420)
                        Item {
                            id: micro
                            x: 85; y: 110; width: 980; height: 420
                            opacity: raiz.microVis
                            visible: opacity > 0.01
                            // (7-dic) también en el análisis: el repaso dice «fuera: motivo» con las reglas de las fotos
                            readonly property bool fuera: raiz.mVeredicto === "fuera" && (raiz.mModo === "juicio" || raiz.mModo === "analiza")
                            readonly property string url: raiz.fotoDe(raiz.mNombre)
                            readonly property var partes: raiz.mFicha !== "" ? raiz.mFicha.split(" · ") : []
                            // (7-dic) como en el ejemplo, tres renglones: tamaño (cuadros, duración) y cámara · la
                            // exposición de la foto · la hora y su momento
                            readonly property var datos: partes.filter(function (p) { return !/^n[ií]tida |^m[ií]n \d|^firme$|^tiembla |oscuros$|^no se pudo|^luz \d|^hora |^fuera: |^sirve: |^f\/|^1\/\d+$|^ISO |^\d+ mm$|^\d+(,\d+)? s$/.test(p) })
                            readonly property string linea1: datos.map(function (p) { return p.replace(/^(\d+)x(\d+)$/, "$1 × $2") }).join("  ·  ")
                            readonly property string linea2: partes.filter(function (p) { return /^f\/|^1\/\d+$|^ISO |^\d+ mm$|^\d+(,\d+)? s$/.test(p) }).join("  ·  ")
                            readonly property string linea3: parte(/^hora /)
                            function numero(re) { var m = re.exec(raiz.mFicha); return m ? parseInt(m[1]) : -1 }
                            readonly property int minimo: numero(/(?:^| · )m[ií]n (\d+) %/)
                            readonly property int luz: numero(/(?:^| · )luz (\d+) %/)
                            readonly property string sirveA: { var m = /(?:^| · )sirve: ([^·]+)$/.exec(raiz.mFicha); return m ? m[1].trim() : "" }
                            function parte(re) { for (var i = 0; i < partes.length; i++) if (re.test(partes[i])) return partes[i]; return "" }
                            readonly property string pulso: parte(/^firme$|^tiembla /)
                            readonly property string oscuro: parte(/oscuros$/)
                            readonly property string ilegible: parte(/^no se pudo/)
                            // la nitidez: la de su ficha o, al juzgarla, la que se le midió antes (la del muro)
                            property int nit: -1
                            property real entra: 1
                            property real barrido: 1
                            property real mide: 1
                            property real sello: 0
                            property real rompe: 0
                            readonly property bool caras: raiz.mModo === "caras"
                            property real zoomC: 0            // (7-dic) caras: se acerca a la festejada
                            // ---- (5-dic) el PORQUÉ del veredicto: la tira de la toma con sus pedazos y la cabeza que la lee
                            readonly property bool juicio: raiz.mModo === "juicio"
                            readonly property bool esFoto: juicio && raiz.mTipo === "foto"
                            property var tramos: []           // los pedazos de la toma, a escala (raiz.tramosDe)
                            property var motivos: []          // [{c, s}] lo que queda fuera, sumado por motivo, de más a menos
                            property real buenos: 0           // segundos que sirven
                            property string letra: ""         // sin mapa (una foto, una toma descartada entera): el motivo
                            property real aguja: 1            // 0-1: la cabeza lectora recorre la tira
                            property real corte: 0            // 0-1: los pedazos malos caen de la tira
                            property real reloj: 0            // corre mientras dura el juicio (el temblor de la cámara)
                            readonly property bool prisa: raiz._cola.length > 8
                            readonly property bool cuenta: tramos.length > 0 ? motivos.length > 0 : letra !== ""
                            readonly property int enTramo: {
                                for (var i = 0; i < tramos.length; i++) if (aguja < tramos[i].a + tramos[i].n) return i
                                return tramos.length - 1
                            }
                            // el motivo que está bajo la cabeza lectora ("" = un pedazo bueno)
                            readonly property string bajo: !juicio ? "" : tramos.length > 0
                                                           ? (aguja < 1 && enTramo >= 0 && tramos[enTramo].c !== "b" ? tramos[enTramo].c : "")
                                                           : (aguja > 0.04 && rompe === 0 ? letra : "")
                            property string fxLetra: ""       // el efecto que se ve en la foto y cuánto (0-1)
                            property real fx: 0
                            property real fxSeg: 0            // los segundos del pedazo que se enseña
                            onBajoChanged: {
                                if (bajo !== "") { fxLetra = bajo; fxSeg = tramos.length > 0 && enTramo >= 0 ? tramos[enTramo].s : 0 }
                                if (!raiz.vivo) { fx = bajo !== "" ? 1 : 0; return }
                                fxA.stop(); fxA.to = bajo !== "" ? 1 : 0; fxA.start()
                            }
                            NumberAnimation { id: fxA; target: micro; property: "fx"; duration: 150; easing.type: Easing.OutCubic }
                            function tipea(txt, a, b) { return txt.substring(0, Math.round(txt.length * raiz.seg(mide, a, b))) }
                            Connections { target: raiz; function onMIdChanged() { micro.cambiar() } }
                            function cambiar() {
                                var s = raiz._slotDe(raiz.mNombre)
                                nit = raiz.mFicha !== "" ? raiz.nitDe(raiz.mFicha) : (s >= 0 ? mMuro.get(s).nit : -1)
                                juicioA.stop(); relojA.stop(); fxA.stop(); rotura.stop(); analizaA.stop(); rompe = 0; sello = 0; fx = 0; fxLetra = ""
                                var ts = juicio ? raiz.tramosDe(raiz.mMapa, raiz.mDur) : [], suma = {}, b = 0, ms = []
                                for (var k = 0; k < ts.length; k++) {
                                    if (ts[k].c === "b") b += ts[k].s
                                    else suma[ts[k].c] = (suma[ts[k].c] || 0) + ts[k].s
                                }
                                for (var q in suma) ms.push({ "c": q, "s": suma[q] })
                                ms.sort(function (x, y) { return y.s - x.s })
                                tramos = ts; motivos = ms; buenos = b
                                letra = fuera ? raiz.letraDe(raiz.mTexto) : ""
                                carasA.stop(); zoomC = 0
                                if (!raiz.vivo) { llegada.stop(); micro.entra = 1; barrido = 1; mide = 1; aguja = 1; corte = 1; sello = fuera ? 1 : 0; zoomC = caras ? 1 : 0; return }
                                llegada.restart()
                                if (juicio) { aguja = 0; corte = 0; reloj = 0; relojA.restart(); juicioA.restart() }
                                else { aguja = 1; corte = 0; if (fuera || caras) { reloj = 0; relojA.restart() } if (fuera) analizaA.restart(); if (caras) carasA.restart() }
                            }
                            // primero se LEE la toma (la cabeza recorre la tira y la foto enseña lo que pasa en cada
                            // pedazo malo), después lo malo cae de la tira; la descartada lleva además su sello y se rompe
                            SequentialAnimation {
                                id: juicioA
                                PauseAnimation { duration: 180 }
                                NumberAnimation { target: micro; property: "aguja"; from: 0; to: 1
                                    duration: !micro.cuenta ? 320 : micro.prisa ? 760 : 1180; easing.type: Easing.InOutSine }
                                ScriptAction { script: if (micro.fuera) rotura.restart() }
                                NumberAnimation { target: micro; property: "corte"; from: 0; to: 1; duration: micro.prisa ? 300 : 480; easing.type: Easing.InCubic }
                            }
                            NumberAnimation { id: relojA; target: micro; property: "reloj"; from: 0; to: 1; duration: 2600 }
                            // (7-dic) la del ANÁLISIS que queda fuera (como en el ejemplo): sube su medidor, se ve por qué
                            // (borrosa, oscura...), lleva su sello y sale rota
                            SequentialAnimation {
                                id: analizaA
                                PauseAnimation { duration: 420 }
                                ScriptAction { script: micro.fxLetra = micro.letra }
                                NumberAnimation { target: micro; property: "fx"; from: 0; to: 1; duration: 260; easing.type: Easing.OutCubic }
                                PauseAnimation { duration: 520 }
                                ScriptAction { script: rotura.restart() }
                            }
                            // (7-dic) caras: primero aparecen los recuadros, después se acerca a la festejada
                            SequentialAnimation {
                                id: carasA
                                PauseAnimation { duration: 420 }
                                NumberAnimation { target: micro; property: "zoomC"; from: 0; to: 1; duration: 1100; easing.type: Easing.InOutCubic }
                            }
                            ParallelAnimation {
                                id: llegada
                                NumberAnimation { target: micro; property: "entra"; from: 0; to: 1; duration: 240; easing.type: Easing.OutQuint }
                                NumberAnimation { target: micro; property: "barrido"; from: 0; to: 1; duration: 520; easing.type: Easing.InOutCubic }
                                NumberAnimation { target: micro; property: "mide"; from: 0; to: 1; duration: 600; easing.type: Easing.OutCubic }
                            }
                            SequentialAnimation {
                                id: rotura
                                PauseAnimation { duration: raiz._cola.length > 8 ? 30 : 140 }
                                NumberAnimation { target: micro; property: "sello"; from: 0; to: 1; duration: 160; easing.type: Easing.OutQuint }
                                PauseAnimation { duration: raiz._cola.length > 8 ? 0 : 150 }
                                NumberAnimation { target: micro; property: "rompe"; from: 0; to: 1; duration: raiz._cola.length > 8 ? 220 : 320; easing.type: Easing.OutCubic }
                            }

                            // (7-dic, la persona: «no es igual al ejemplo») sin tarjeta: la foto flota con su sombra sobre el
                            // muro tenue y la ficha va al lado, como en el ejemplo; detrás de la ficha, una sombra suave
                            RectangularShadow { x: 610; y: -30; width: 400; height: 460; radius: 60; blur: 90; spread: 0; color: "#9A000000" }
                            // ================= la foto (600 x 400)
                            Item {
                                id: fotoM
                                width: 600; height: 400
                                // entra de frente: sube un poco, crece y aparece (antes giraba en 3D en cada toma)
                                opacity: 0.2 + 0.8 * micro.entra
                                scale: 0.955 + 0.045 * micro.entra
                                transform: Translate { y: 14 * (1 - micro.entra) }
                                RectangularShadow { anchors.fill: parent; anchors.margins: -10; radius: 24; blur: 46; spread: 0
                                    color: "#C8000000"; visible: micro.rompe === 0 }
                                Rectangle { anchors.fill: parent; radius: 14; color: "#101315"; visible: micro.rompe === 0 }
                                Text { anchors.centerIn: parent; width: parent.width - 60; horizontalAlignment: Text.AlignHCenter; elide: Text.ElideMiddle
                                    visible: imgM.status !== Image.Ready && micro.rompe === 0
                                    text: raiz.mNombre; color: raiz.gris; font.family: raiz.familia; font.pixelSize: 18 }
                                Item {
                                    anchors.fill: parent; clip: true; visible: micro.rompe === 0
                                    // la cara que decide (ojos cerrados, fuera de foco), llevada a los 600 x 400 de la foto
                                    QtObject {
                                        id: cara
                                        readonly property var p: micro.caras ? (raiz.mProta.length > 0 && raiz.mCaras[raiz.mProta[0]] ? raiz.mCaras[raiz.mProta[0]] : [])
                                                                 : raiz.mCara !== "" ? raiz.mCara.split(",") : []
                                        readonly property real iw: imgM.implicitWidth > 0 ? imgM.implicitWidth : 600
                                        readonly property real ih: imgM.implicitHeight > 0 ? imgM.implicitHeight : 400
                                        readonly property real e: Math.max(600 / iw, 400 / ih)        // PreserveAspectCrop
                                        readonly property real rx: p.length === 4 ? (600 - iw * e) / 2 + p[0] * iw * e : 0
                                        readonly property real ry: p.length === 4 ? (400 - ih * e) / 2 + p[1] * ih * e : 0
                                        readonly property real rw: p.length === 4 ? p[2] * iw * e : 0
                                        readonly property real rh: p.length === 4 ? p[3] * ih * e : 0
                                        readonly property bool hay: micro.esFoto && p.length === 4 && imgM.status === Image.Ready
                                                                    && (micro.letra === "E" || micro.letra === "F")
                                                                    && rx + rw / 2 > 0 && rx + rw / 2 < 600 && ry + rh / 2 > 0 && ry + rh / 2 < 400
                                        // caras: la festejada reconocida, con la foto ya cargada
                                        readonly property bool enCaras: micro.caras && p.length === 4 && imgM.status === Image.Ready
                                        // se ACERCA a la cara hasta verla de unos 150 px (caras: sin perder a los demás, hasta 1,6 x)
                                        readonly property real acerca: hay ? Math.max(0, Math.min(1.7, 150 / Math.max(1, rh) - 1)) * raiz.oc(raiz.seg(micro.aguja, 0.02, 0.62))
                                                                       : enCaras ? (Math.max(1, Math.min(1.6, 156 / Math.max(1, rw))) - 1) * micro.zoomC : 0
                                    }
                                    Item {
                                        id: vista        // la foto con el EFECTO de su motivo: tiembla, cae, se ladea, se apaga
                                        width: 600; height: 400
                                        readonly property real k: micro.fx
                                        readonly property string l: micro.fxLetra
                                        readonly property real tiembla: l === "M" || l === "S" ? 1 : l === "A" ? 0.5 : 0
                                        x: tiembla * k * 12 * Math.sin(micro.reloj * 330)
                                        y: tiembla * k * 8 * Math.sin(micro.reloj * 437 + 1) + (l === "P" ? 150 * k : l === "G" ? -70 * k : 0)
                                        rotation: l === "L" ? 13 * k : l === "P" ? -6 * k : 0
                                        scale: 1 + (l === "L" ? 0.24 * k : l === "G" ? 0.6 * k : l === "A" ? 0.05 * k * Math.sin(micro.reloj * 70) : tiembla * k * 0.06)
                                        transform: Scale { origin.x: cara.rx + cara.rw / 2; origin.y: cara.ry + cara.rh / 2; xScale: 1 + cara.acerca; yScale: 1 + cara.acerca }
                                        Image { id: imgM; anchors.fill: parent; source: micro.url; fillMode: Image.PreserveAspectCrop
                                            asynchronous: true; sourceSize: Qt.size(960, 640)
                                            scale: 1.0 + 0.03 * micro.mide }
                                        // desenfocada: la misma foto leída diminuta y estirada (un desenfoque que no cuesta nada)
                                        Image { anchors.fill: parent; source: micro.juicio || micro.fuera ? micro.url : ""; fillMode: Image.PreserveAspectCrop
                                            asynchronous: true; sourceSize: Qt.size(30, 20); smooth: true
                                            opacity: (vista.l === "D" ? 1 : vista.l === "F" ? 0.45 : 0) * vista.k; visible: opacity > 0.01 }
                                        Rectangle { anchors.fill: parent; color: "#000000"; opacity: (vista.l === "O" ? 0.76 : vista.l === "S" ? 0.42 : vista.l === "P" ? 0.3 : vista.l === "N" ? 0.5 : vista.l === "G" ? 0.18 : 0) * vista.k; visible: opacity > 0.01 }
                                        Rectangle { anchors.fill: parent; color: "#FFFFFF"; opacity: (vista.l === "Q" ? 0.68 : 0) * vista.k; visible: opacity > 0.01 }
                                        // la cara que decide, en su recuadro
                                        Rectangle {
                                            visible: cara.hay && micro.aguja > 0.08
                                            x: cara.rx - 4; y: cara.ry - 4; width: cara.rw + 8; height: cara.rh + 8; radius: 5
                                            color: "transparent"; border.width: 2.5 / (1 + cara.acerca); border.color: raiz.rojo
                                            scale: raiz.mix(1.6, 1, raiz.ob(raiz.seg(micro.aguja, 0.08, 0.4)))
                                        }
                                        // (7-dic) caras: un recuadro por cara (las de YuNet), la festejada en oro con su halo
                                        Repeater {
                                            model: micro.caras && imgM.status === Image.Ready ? raiz.mCaras.length : 0
                                            Item {
                                                readonly property var c: raiz.mCaras[index] || [0, 0, 0, 0]
                                                readonly property bool prota: raiz.mProta.indexOf(index) >= 0
                                                readonly property real a0: 0.08 + Math.min(index, 10) * 0.035
                                                x: (600 - cara.iw * cara.e) / 2 + c[0] * cara.iw * cara.e
                                                y: (400 - cara.ih * cara.e) / 2 + c[1] * cara.ih * cara.e
                                                width: c[2] * cara.iw * cara.e; height: c[3] * cara.ih * cara.e
                                                scale: raiz.mix(1.6, 1, raiz.ob(raiz.seg(micro.mide, a0, a0 + 0.3)))
                                                opacity: raiz.seg(micro.mide, a0, a0 + 0.14)
                                                Rectangle { anchors.centerIn: parent; width: Math.max(parent.width, 18); height: Math.max(parent.height, 22); radius: 3
                                                    color: "transparent"; border.width: (parent.prota ? 3 : 1.6) / (1 + cara.acerca)
                                                    border.color: parent.prota ? raiz.oro : "#D9FFFFFF" }
                                                Rectangle { visible: parent.prota; anchors.centerIn: parent; radius: 6; color: "transparent"
                                                    width: Math.max(parent.width, 18) + 14 / (1 + cara.acerca); height: Math.max(parent.height, 22) + 14 / (1 + cara.acerca)
                                                    border.width: 1.2 / (1 + cara.acerca); border.color: raiz.oro
                                                    opacity: 0.4 + 0.6 * (0.5 + 0.5 * Math.sin(micro.reloj * 26)) }
                                            }
                                        }
                                    }
                                    // (7-dic) caras: debajo de la festejada, quién es y en cuántas fotos sale (con Translate:
                                    // un «y» aquí quedaba en 0)
                                    Rectangle {
                                        id: lblC; visible: cara.enCaras && opacity > 0.01
                                        readonly property real cx: cara.rx + cara.rw / 2
                                        readonly property real abajo: cara.ry + cara.rh / 2 + cara.rh / 2 * (1 + cara.acerca)
                                        x: Math.max(8, Math.min(600 - width - 8, cx - width / 2))
                                        transform: Translate { y: Math.min(360, lblC.abajo + 12) }
                                        width: lblF.implicitWidth + 28; height: 30; radius: 15
                                        color: "#E614110A"; border.width: 1; border.color: raiz.oro
                                        opacity: raiz.seg(micro.mide, 0.5, 0.85)
                                        Text { id: lblF; anchors.centerIn: parent; text: raiz.mQuien + "  ·  " + raiz.mEn + " de " + raiz.mDe + " fotos"
                                            color: raiz.blanco; font.family: raiz.familia; font.pixelSize: 14 }
                                    }
                                    // repetida: detrás asoma la foto que QUEDA en su lugar
                                    Item {
                                        id: gemela
                                        readonly property string url: micro.esFoto && raiz.mGemela !== "" ? raiz.fotoDe(raiz.mGemela) : ""
                                        readonly property real k: raiz.oc(raiz.seg(micro.aguja, 0.1, 0.75))
                                        visible: micro.letra === "R" && url !== ""
                                        x: 600 - 300 * k; y: 40; width: 280; height: 187; rotation: 5 * (1 - k)
                                        RectangularShadow { anchors.fill: parent; radius: 9; blur: 30; spread: 4; color: "#C0000000" }
                                        Rectangle { anchors.fill: parent; radius: 9; color: "#101315" }
                                        Image { anchors.fill: parent; anchors.margins: 2.5; source: gemela.url; fillMode: Image.PreserveAspectCrop; asynchronous: true; sourceSize: Qt.size(560, 374) }
                                        Rectangle { anchors.fill: parent; radius: 9; color: "transparent"; border.width: 3; border.color: raiz.oro }
                                        Rectangle { x: 11; y: parent.height - 33; height: 22; radius: 11; width: quedaT.implicitWidth + 20; color: raiz.oro
                                            Text { id: quedaT; anchors.centerIn: parent; text: qsTr("QUEDA ESTA"); color: "#101214"
                                                font.family: raiz.familia; font.pixelSize: 11; font.weight: Font.Bold; font.letterSpacing: 1 } }
                                    }
                                    // rejilla de análisis y escáner
                                    Repeater { model: raiz.mModo === "analiza" ? 5 : 0
                                        Rectangle { x: (index + 1) * 100; width: 1; height: 400; color: "#22FFFFFF" } }
                                    Repeater { model: raiz.mModo === "analiza" ? 3 : 0
                                        Rectangle { y: (index + 1) * 100; height: 1; width: 600; color: "#22FFFFFF" } }
                                    Rectangle { anchors.fill: parent; color: raiz.rojo; opacity: micro.fuera ? 0.28 * micro.sello : 0 }
                                    // ---- (5-dic) qué pasa en ESTE pedazo: el motivo y lo que dura, mientras la cabeza lo lee
                                    Rectangle {
                                        visible: micro.juicio && micro.fx > 0.01 && micro.fxLetra !== "" && micro.sello < 0.5
                                        x: 16; y: 16 - 10 * (1 - micro.fx); height: 34; radius: 17; width: porT.implicitWidth + 46
                                        color: "#E61A0A08"; border.width: 1.5; border.color: raiz.rojo; opacity: micro.fx
                                        Rectangle { x: 13; anchors.verticalCenter: parent.verticalCenter; width: 10; height: 10; radius: 5; color: raiz.rojo }
                                        Text { id: porT; x: 32; anchors.verticalCenter: parent.verticalCenter
                                            text: (raiz.nombreMotivo[micro.fxLetra] || raiz.mTexto).toUpperCase()
                                                  + (micro.tramos.length > 0 && micro.fxSeg > 0 ? "   ·   " + raiz.seg1(micro.fxSeg)
                                                     : micro.esFoto && raiz.mValor >= 0 && micro.fxLetra === "E" ? "   ·   " + raiz.mValor + " %" : "")
                                            color: "#FFFFFF"; font.family: raiz.familia; font.pixelSize: 15; font.weight: Font.Bold; font.letterSpacing: 1.5 }
                                    }
                                    // ---- la TIRA de la toma, a escala: oro lo que sirve, rojo lo que queda fuera; la cabeza la
                                    //      recorre y al terminar lo malo CAE de la tira
                                    Item {
                                        id: tira
                                        visible: micro.juicio && micro.tramos.length > 0
                                        x: 20; y: 400 - 40; width: 560; height: 12
                                        Rectangle { x: -20; y: -72; width: 600; height: 112
                                            gradient: Gradient { GradientStop { position: 0; color: "#00000000" } GradientStop { position: 1; color: "#E0000000" } } }
                                        Rectangle { anchors.fill: parent; radius: 6; color: "#2EFFFFFF" }
                                        Repeater {
                                            model: micro.tramos.length
                                            Rectangle {
                                                readonly property var t: micro.tramos[index] || ({ "c": "b", "a": 0, "n": 0, "s": 0 })
                                                readonly property bool malo: t.c !== "b"
                                                readonly property real cae: malo ? micro.corte : 0
                                                x: tira.width * t.a + 0.5; width: Math.max(3, tira.width * t.n - 1.5); height: tira.height; radius: Math.min(4, width / 2)
                                                y: 64 * cae * cae; rotation: (index % 2 ? 1 : -1) * 26 * cae
                                                opacity: (micro.aguja >= t.a ? 1 : 0.2) * (1 - cae)
                                                color: malo ? raiz.rojo : raiz.oro
                                            }
                                        }
                                        Text { y: -20; text: "0:00"; color: "#C9D2D5"; font.family: raiz.familia; font.pixelSize: 11 }
                                        Text { y: -20; anchors.right: parent.right; visible: raiz.mDur > 0
                                            text: Math.floor(raiz.mDur / 60) + ":" + (Math.floor(raiz.mDur % 60) < 10 ? "0" : "") + Math.floor(raiz.mDur % 60)
                                            color: "#C9D2D5"; font.family: raiz.familia; font.pixelSize: 11 }
                                        // la cabeza lectora
                                        Item {
                                            visible: micro.aguja < 1 && micro.aguja > 0
                                            x: tira.width * micro.aguja
                                            RectangularShadow { x: -3; y: -9; width: 6; height: 30; radius: 3; blur: 16; spread: 0; color: micro.bajo !== "" ? "#C0E0523F" : "#C0FFF1CF" }
                                            Rectangle { x: -1; y: -9; width: 2; height: 30; color: "#FFFFFF" }
                                        }
                                    }
                                }
                                // (5-dic) sus esquinas curvas SIN máscara (con máscara la página pintaba 118 cuadros/s: la capa
                                // pedía otro cuadro en cada uno): un marco de 7 px del color de la tarjeta, por FUERA de la
                                // foto y con radio 21, deja adentro un hueco de radio 14 y tapa las cuatro esquinas
                                Rectangle { x: -7; y: -7; width: 614; height: 414; radius: 21; color: "transparent"; visible: micro.rompe === 0
                                    border.width: 7; border.color: "#0D0F11" }
                                Rectangle { anchors.fill: parent; radius: 14; color: "transparent"; visible: micro.rompe === 0
                                    border.width: micro.fuera ? 2 : 1; border.color: micro.fuera ? raiz.rojo : "#40FFFFFF" }
                                // la descartada sale ROTA en pedazos
                                Repeater {
                                    model: micro.rompe > 0 && micro.rompe < 1 ? 12 : 0
                                    Item {
                                        readonly property int cx: index % 4
                                        readonly property int cy: Math.floor(index / 4)
                                        readonly property real k: raiz.oc(micro.rompe)
                                        x: cx * 150 + ((cx + 0.5) / 4 - 0.5) * 520 * k
                                        y: cy * 133.33 + ((cy + 0.5) / 3 - 0.5) * 380 * k + 260 * micro.rompe * micro.rompe
                                        width: 150; height: 133.33; clip: true
                                        rotation: (raiz.ruido(index) - 0.5) * 140 * k
                                        opacity: 1 - raiz.seg(micro.rompe, 0.5, 1)
                                        Image { x: -parent.cx * 150; y: -parent.cy * 133.33; width: 600; height: 400; source: micro.url
                                            fillMode: Image.PreserveAspectCrop; sourceSize: Qt.size(960, 640) }
                                        Rectangle { anchors.fill: parent; color: raiz.rojo; opacity: 0.35 }
                                        Rectangle { anchors.fill: parent; radius: 4; color: "transparent"; border.color: "#FF8A7A"; border.width: 2 }
                                    }
                                }
                                Rectangle {   // el destello rojo al romperse
                                    anchors.centerIn: parent; width: 600 * (0.4 + 1.4 * raiz.oc(micro.rompe)); height: width; radius: width / 2
                                    color: "transparent"; border.width: 6; border.color: raiz.rojo
                                    visible: micro.rompe > 0 && micro.rompe < 1; opacity: 1 - micro.rompe
                                }
                                // el sello de la descartada, con su motivo real
                                Rectangle {
                                    visible: micro.fuera && micro.sello > 0 && micro.rompe < 1
                                    anchors.centerIn: parent; anchors.verticalCenterOffset: 100; anchors.horizontalCenterOffset: 40; rotation: -8
                                    width: selloT.width + 44; height: 64; radius: 14
                                    color: "#D01A0A08"; border.width: 3; border.color: raiz.rojo
                                    scale: raiz.mix(2.2, 1, micro.sello); opacity: micro.sello * (1 - micro.rompe)
                                    Text { id: selloT; anchors.centerIn: parent
                                        readonly property bool largo: text.length > 22
                                        width: Math.min(implicitWidth, 500); elide: Text.ElideRight
                                        text: "FUERA" + (raiz.mTexto !== "" ? "  ·  " + (raiz.nombreMotivo[micro.letra] || raiz.mTexto).toUpperCase() : ""); color: raiz.rojo
                                        font.family: raiz.familia; font.pixelSize: largo ? 21 : 28; font.weight: Font.Black; font.letterSpacing: largo ? 2 : 3 }
                                }
                            }

                            // ================= la ficha: lo que se midió
                            Item {
                                x: 634; width: 346; height: 400
                                opacity: micro.rompe > 0 ? 1 - micro.rompe : 1
                                Text {
                                    text: raiz.mModo === "ia" ? "LA IA MIRA ESTA TOMA" : micro.caras ? "CARAS  ·  IA" : micro.fuera ? "MICROANÁLISIS  ·  DESCARTE"
                                          : micro.juicio && micro.cuenta ? "MICROANÁLISIS  ·  SE RECORTA" : "MICROANÁLISIS"
                                    color: micro.fuera ? raiz.rojo : raiz.oro
                                    font.family: raiz.familia; font.pixelSize: 13; font.letterSpacing: 3; font.weight: Font.DemiBold
                                }
                                Text {
                                    y: 22 + (24 - font.pixelSize) * 0.6; width: parent.width; elide: Text.ElideMiddle
                                    text: micro.tipea(raiz.mNombre, 0, 0.35)
                                    color: raiz.blanco; font.family: raiz.familia; font.pixelSize: nomCabe.fontInfo.pixelSize; font.weight: Font.Bold
                                }
                                // el nombre ENTERO a la vista («…015 (CEREMONIA)»): la letra baja hasta que quepa
                                Text {
                                    id: nomCabe
                                    opacity: 0; width: parent.width; text: raiz.mNombre
                                    font.family: raiz.familia; font.pixelSize: 24; font.weight: Font.Bold
                                    fontSizeMode: Text.HorizontalFit; minimumPixelSize: 15
                                }
                                // lo que se leyó del archivo, renglón por renglón: tamaño, cuadros, duración y cámara;
                                // la toma (diafragma, obturador, ISO, lente); la hora y el momento del día al que va
                                Column {
                                    y: 60; width: parent.width; spacing: 6
                                    visible: raiz.mModo !== "ia" && !micro.caras
                                    // al juzgarla: lo que dura y cuántos pedazos quedan fuera (o qué foto queda en su lugar)
                                    Text { width: parent.width; elide: Text.ElideRight
                                        readonly property int malos: { var n = 0; for (var i = 0; i < micro.tramos.length; i++) if (micro.tramos[i].c !== "b") n++; return n }
                                        readonly property string deJuicio: micro.esFoto ? (raiz.mGemela !== "" ? "foto  ·  queda " + raiz.mGemela : "foto")
                                            : micro.tramos.length > 0 ? raiz.seg1(raiz.mDur) + "   ·   " + (malos === 0 ? "toda sirve" : malos === 1 ? "1 pedazo fuera" : malos + " pedazos fuera")
                                            : ""
                                        readonly property string todo: micro.juicio ? deJuicio : micro.linea1
                                        visible: todo !== ""
                                        text: micro.tipea(todo, 0.1, 0.45)
                                        color: raiz.claro; font.family: raiz.familia; font.pixelSize: 16 }
                                    Text { width: parent.width; elide: Text.ElideRight
                                        visible: !micro.juicio && micro.linea2 !== ""
                                        text: micro.tipea(micro.linea2, 0.16, 0.52)
                                        color: raiz.claro; font.family: raiz.familia; font.pixelSize: 16 }
                                    Text { width: parent.width; elide: Text.ElideRight
                                        readonly property string todo: micro.linea3.replace(/^hora /, "").replace(/\s*→\s*/, "   →   ")
                                        visible: !micro.juicio && todo !== ""
                                        text: micro.tipea(todo, 0.22, 0.6)
                                        color: raiz.oro; font.family: raiz.familia; font.pixelSize: 16; font.weight: Font.DemiBold }
                                }
                                // el medidor de nitidez, con lo que se midió y la raya del mínimo que pide el armado
                                Item {
                                    id: medidor
                                    visible: raiz.mModo !== "ia" && !micro.caras && micro.nit >= 0
                                    y: micro.juicio ? 96 : 150; width: parent.width; height: 60
                                    readonly property real v: Math.max(0, micro.nit) * raiz.oc(raiz.seg(micro.mide, 0.2, 1))
                                    readonly property bool bajo: micro.fuera || (micro.minimo >= 0 && micro.nit >= 0 && micro.nit < micro.minimo)
                                    Text { text: qsTr("Nitidez"); color: raiz.gris; font.family: raiz.familia; font.pixelSize: 14 }
                                    Text { anchors.right: parent.right; text: Math.round(medidor.v) + " %"
                                        color: medidor.bajo ? raiz.rojo : raiz.blanco; font.family: raiz.familia; font.pixelSize: 20; font.weight: Font.Bold }
                                    Rectangle { y: 30; width: parent.width; height: 10; radius: 5; color: "#1A1E20" }
                                    RectangularShadow { x: 0; y: 30; width: lleno.width; height: 10; radius: 5; blur: 14; spread: 1
                                        color: medidor.bajo ? Qt.rgba(224 / 255, 82 / 255, 63 / 255, 0.55) : Qt.rgba(226 / 255, 176 / 255, 79 / 255, 0.55) }
                                    Rectangle { id: lleno; y: 30; width: parent.width * medidor.v / 100; height: 10; radius: 5
                                        color: medidor.bajo ? raiz.rojo : raiz.oro }
                                    // el mínimo: una raya fina sobre la barra y su número debajo
                                    Item {
                                        visible: !micro.juicio && micro.minimo >= 0
                                        x: parent.width * micro.minimo / 100
                                        opacity: raiz.oc(raiz.seg(micro.mide, 0.35, 0.7))
                                        Rectangle { x: -1; y: 25; width: 2; height: 20; radius: 1; color: raiz.blanco }
                                        Text { x: -width / 2; y: 47; text: "mínimo " + micro.minimo
                                            color: raiz.gris; font.family: raiz.familia; font.pixelSize: 12 }
                                    }
                                }
                                // la luz medida (al analizar): la media de la imagen, en blanco
                                Item {
                                    id: luzM
                                    visible: raiz.mModo === "analiza" && micro.luz >= 0
                                    y: 222; width: parent.width; height: 44
                                    readonly property real v: Math.max(0, micro.luz) * raiz.oc(raiz.seg(micro.mide, 0.32, 1))
                                    Text { text: qsTr("Luz"); color: raiz.gris; font.family: raiz.familia; font.pixelSize: 14 }
                                    Text { anchors.right: parent.right; text: Math.round(luzM.v) + " %"
                                        color: raiz.blanco; font.family: raiz.familia; font.pixelSize: 20; font.weight: Font.Bold }
                                    Rectangle { y: 30; width: parent.width; height: 10; radius: 5; color: "#1A1E20" }
                                    RectangularShadow { x: 0; y: 30; width: luzLleno.width; height: 10; radius: 5; blur: 14; spread: 1
                                        color: Qt.rgba(1, 1, 1, 0.30) }
                                    Rectangle { id: luzLleno; y: 30; width: parent.width * luzM.v / 100; height: 10; radius: 5
                                        color: "#E9EEEF" }
                                }
                                // el pulso y la luz medidos (videos)
                                Row {
                                    y: luzM.visible ? 288 : 236; spacing: 10; visible: raiz.mModo === "analiza"
                                    scale: raiz.ob(raiz.seg(micro.mide, 0.5, 1)); transformOrigin: Item.Left
                                    Chip { texto: micro.pulso; tono: micro.pulso === "firme" ? raiz.blanco : raiz.oro }
                                    Chip { texto: micro.oscuro; tono: raiz.oro }
                                    Chip { texto: micro.ilegible; tono: raiz.rojo }
                                }
                                // lo que la IA dice de la toma
                                Text {
                                    visible: raiz.mModo === "ia"; y: 66; width: parent.width
                                    wrapMode: Text.WordWrap; maximumLineCount: 9; elide: Text.ElideRight; lineHeight: 1.18
                                    text: micro.tipea(raiz.mTexto, 0.05, 1)
                                    color: raiz.blanco; font.family: raiz.familia; font.pixelSize: 21; font.weight: Font.DemiBold
                                }
                                // ---- (5-dic) POR QUÉ: lo que sirve y cada motivo de lo que queda fuera, con sus segundos reales
                                Column {
                                    id: porque2
                                    visible: micro.juicio && (micro.tramos.length > 0 || micro.letra !== "")
                                    y: micro.nit >= 0 ? 170 : 100; width: parent.width; spacing: 9
                                    // lo que sirve
                                    FilaPor {
                                        visible: micro.tramos.length > 0 && micro.buenos > 0
                                        nombre: "sirve"; valor: raiz.seg1(micro.buenos); tono: raiz.oro
                                        parte: raiz.mDur > 0 ? micro.buenos / raiz.mDur : 0
                                        ve: raiz.oc(raiz.seg(micro.aguja, 0.05, 0.3))
                                    }
                                    // cada motivo de lo que queda fuera (hasta 3, de más a menos)
                                    Repeater {
                                        model: Math.min(3, micro.motivos.length)
                                        FilaPor {
                                            readonly property var m: micro.motivos[index] || ({ "c": "", "s": 0 })
                                            nombre: raiz.nombreMotivo[m.c] || ""; valor: raiz.seg1(m.s)
                                            parte: raiz.mDur > 0 ? m.s / raiz.mDur : 0
                                            ve: raiz.oc(raiz.seg(micro.aguja, 0.3 + 0.2 * index, 0.55 + 0.2 * index))
                                        }
                                    }
                                    // sin mapa (una foto, una toma que el análisis dejó fuera): su motivo y lo medido
                                    FilaPor {
                                        visible: micro.tramos.length === 0 && micro.letra !== ""
                                        nombre: raiz.nombreMotivo[micro.letra] || raiz.mTexto
                                        valor: raiz.mValor < 0 ? "" : (micro.letra === "E" ? "cierre " : micro.letra === "O" ? "luz "
                                               : micro.letra === "Q" ? "reventado " : micro.letra === "F" ? "foco " : "nitidez ") + raiz.mValor + " %"
                                        parte: raiz.mValor >= 0 ? raiz.mValor / 100 : 1
                                        ve: raiz.oc(raiz.seg(micro.aguja, 0.25, 0.7))
                                    }
                                }
                                // (7-dic) caras: cuántas hay, la festejada en oro, los demás y en cuántas fotos sale
                                Column {
                                    visible: micro.caras; y: 74; width: parent.width; spacing: 12
                                    readonly property string quienM: raiz.mQuien.charAt(0).toUpperCase() + raiz.mQuien.slice(1)
                                    Text { text: raiz.mCaras.length + (raiz.mCaras.length === 1 ? " cara en esta foto" : " caras en esta foto")
                                        opacity: raiz.seg(micro.mide, 0.05, 0.4)
                                        color: raiz.blanco; font.family: raiz.familia; font.pixelSize: 28; font.weight: Font.Bold }
                                    Row { spacing: 10; visible: raiz.mProta.length > 0; opacity: raiz.seg(micro.mide, 0.3, 0.7)
                                        Rectangle { width: 16; height: 16; y: 3; radius: 3; color: "transparent"; border.color: raiz.oro; border.width: 2.5 }
                                        Text { text: parent.parent.quienM + ", en oro"; color: raiz.oro; font.family: raiz.familia; font.pixelSize: 16; font.weight: Font.DemiBold } }
                                    Row { spacing: 10; visible: raiz.mCaras.length > raiz.mProta.length; opacity: raiz.seg(micro.mide, 0.4, 0.8)
                                        Rectangle { width: 16; height: 16; y: 3; radius: 3; color: "transparent"; border.color: "#B3FFFFFF"; border.width: 1.2 }
                                        Text { text: "los demás: " + (raiz.mCaras.length - raiz.mProta.length); color: raiz.claro; font.family: raiz.familia; font.pixelSize: 16 } }
                                    Text { visible: raiz.mDe > 0; opacity: raiz.seg(micro.mide, 0.5, 0.9)
                                        text: parent.quienM + (/^los /.test(raiz.mQuien) ? ": salen en " : ": sale en ") + raiz.mEn + " de " + raiz.mDe + " fotos"
                                        color: raiz.claro; font.family: raiz.familia; font.pixelSize: 15 }
                                }
                                // el veredicto del armado
                                Rectangle {
                                    readonly property bool deAnalisis: raiz.mModo === "analiza" && (micro.fuera || micro.sirveA !== "")
                                    visible: raiz.mModo === "juicio" || deAnalisis; y: 330
                                    height: 44; radius: 22; width: Math.min(parent.width, verT.implicitWidth + 60)
                                    color: micro.fuera ? "#331A0A08" : "#14FFFFFF"
                                    border.width: 1.5; border.color: micro.fuera ? raiz.rojo : raiz.blanco
                                    scale: raiz.ob(raiz.seg(micro.mide, 0.3, 0.9)); transformOrigin: Item.Left
                                    Image { x: 15; anchors.verticalCenter: parent.verticalCenter; width: 18; height: 18
                                        source: micro.fuera ? "image://icono/x/E0523F/36" : "image://icono/check/F4F5F5/36" }
                                    Text { id: verT; x: 43; anchors.verticalCenter: parent.verticalCenter
                                        width: Math.min(implicitWidth, 346 - 60); elide: Text.ElideRight
                                        // con la tira a la vista, el detalle va en sus filas: aquí solo el veredicto
                                        text: raiz.mModo === "analiza" ? (micro.fuera ? "fuera  ·  " + raiz.mTexto : "sirve  ·  " + micro.sirveA)
                                              : (micro.fuera ? "fuera  ·  " : "sirve  ·  ") + (micro.tramos.length > 0 ? raiz.mTexto.replace(/\s*\(fuera:.*\)$/, "") : raiz.mTexto)
                                        color: micro.fuera ? raiz.rojo : raiz.blanco
                                        font.family: raiz.familia; font.pixelSize: 17; font.weight: Font.DemiBold }
                                }
                                // por cuál va, de cuántas (la cuenta real del paso)
                                Text {
                                    y: 384; width: parent.width; elide: Text.ElideRight
                                    readonly property var a: raiz.eventos.analiza || null
                                    readonly property var q: raiz.eventos.ia || null
                                    readonly property var j: raiz.eventos.juicio || null
                                    text: raiz.mModo === "analiza" && a ? "archivo " + a.n + " de " + a.total
                                          : raiz.mModo === "ia" && q ? "toma " + q.n + " de " + q.total
                                          : raiz.mModo === "juicio" && j ? (micro.esFoto && j.fotos ? "fotos:  " + j.fotos.sirven + " sirven  ·  " + j.fotos.fuera + " fuera"
                                                                              : "tomas:  " + j.sirve + " sirven  ·  " + j.fuera + " fuera") : ""
                                    color: raiz.gris; font.family: raiz.familia; font.pixelSize: 13
                                }
                            }
                        }
                    }

                    // ============================================ LOS CAPÍTULOS del video que se arma
                    Item {
                        id: capas
                        anchors.fill: parent
                        opacity: raiz.fase === "muro" ? 0 : 1
                        Behavior on opacity { NumberAnimation { duration: 280 } }
                        property real vis: raiz.fase === "caps" ? 1 : 0
                        Behavior on vis { NumberAnimation { duration: 800 } }
                        visible: vis > 0 && raiz.caps.length > 0
                        readonly property int nc: raiz.caps.length
                        readonly property real paso: 122          // de fila a fila, como en el ejemplo
                        readonly property real tilesX: 206
                        readonly property bool revisa: raiz.escena === "revisar"
                        // la fila que trabaja: la que DaVinci llena o la que se revisa. Caben 4: las demás se corren solas
                        readonly property int foco: nc === 0 ? 0
                            : revisa && raiz.pctActivo >= 0 ? Math.min(nc - 1, Math.floor(raiz.pctActivo * nc))
                            : raiz.capPuestos ? nc - 1 : Math.max(0, raiz.capK)
                        property real corre: Math.max(0, Math.min(nc - 4, foco - 2)) * paso
                        Behavior on corre { enabled: raiz.vivo; NumberAnimation { duration: 700; easing.type: Easing.InOutCubic } }
                        function verY(y) { return raiz.seg(y, -50, 16) * (1 - raiz.seg(y, 424, 474)) }
                        property real fund: raiz.fase === "cuadro" ? 1 : 0       // al renderizar todo se funde en el cuadro
                        Behavior on fund { NumberAnimation { duration: 650; easing.type: Easing.InOutCubic } }
                        property int _ich: 0
                        function chispa(x, y) {
                            var c = [chA, chB, chC, chD][_ich % 4]
                            _ich++
                            c.x = x; c.y = y; c.saltar()
                        }
                        // las tomas reales de un capítulo (build_trailers «tomas»; si no, su portada y sus fotos)
                        function tomasDe(c) {
                            var l = (c.tomas && c.tomas.length) ? c.tomas : [c.portada || ""].concat(c.fotos || []), r = []
                            for (var j = 0; j < l.length; j++) if (l[j] && r.indexOf(l[j]) < 0) r.push(l[j])
                            if (r.length > 9 || (r.length === 9 && (Number(c.n) || 0) > 9)) r = r.slice(0, 8)
                            return r
                        }
                        readonly property var bases: {
                            var b = [], s = 0
                            for (var i = 0; i < nc; i++) { b.push(s); s += tomasDe(raiz.caps[i]).length }
                            return b
                        }
                        readonly property int planosTodos: { var s = 0; for (var i = 0; i < nc; i++) s += Number(raiz.caps[i].n) || 0; return s }
                        readonly property int puestosTodos: {
                            if (raiz.capPuestos) return planosTodos
                            var s = 0
                            for (var i = 0; i < nc && i <= raiz.capK; i++)
                                s += i < raiz.capK ? (Number(raiz.caps[i].n) || 0) : Math.round(raiz.capF * (Number(raiz.caps[i].n) || 0))
                            return s
                        }
                        // «por qué va aquí»: la toma que acaba de caer y su capítulo
                        property string pqNombre: ""
                        property int pqCap: -1
                        property real pqCambio: 1
                        NumberAnimation { id: pqA; target: capas; property: "pqCambio"; from: 0; to: 1; duration: 220; easing.type: Easing.OutCubic }
                        function cayo(nombre, k) { pqNombre = nombre; pqCap = k; if (raiz.vivo) pqA.restart() }
                        Connections { target: raiz; function onCapIdChanged() { capas.pqNombre = ""; capas.pqCap = -1 } }

                        Repeater {
                            model: raiz.caps
                            Item {
                                id: fila
                                readonly property var c: modelData
                                readonly property int i: index
                                readonly property color tinte: raiz.coloresCap[index % 4]
                                readonly property string est: (raiz.capPuestos || index < raiz.capK) ? "hecho" : index === raiz.capK ? "llenando" : "espera"
                                readonly property int planos: Math.max(1, Number(c.n) || 1)
                                readonly property var imgs: capas.tomasDe(c)
                                readonly property int resto: planos - imgs.length
                                readonly property int base: capas.bases[index] || 0
                                readonly property real ys: 46 + index * capas.paso - capas.corre     // dónde cae en la escena
                                readonly property real ver: capas.verY(ys)
                                y: ys; width: 1150; height: 65
                                z: vuelan > 0 ? 10 : 0
                                property int vuelan: 0
                                // la fila aparece cuando DaVinci empieza su capítulo
                                property real nace: est === "espera" ? 0 : 1
                                Behavior on nace { enabled: raiz.vivo; NumberAnimation { duration: 620; easing.type: Easing.OutCubic } }
                                // un haz revisa la fila (Revisar): con el avance real del paso
                                readonly property bool revisada: capas.revisa && raiz.pctActivo >= (index + 1) / capas.nc - 0.001
                                property real haz: 1
                                property real visto: 0
                                onRevisadaChanged: {
                                    if (!revisada) { repaso.stop(); haz = 1; visto = 0; return }
                                    if (!raiz.vivo) { haz = 1; visto = 1; return }
                                    repaso.restart()
                                }
                                SequentialAnimation { id: repaso
                                    NumberAnimation { target: fila; property: "haz"; from: 0; to: 1; duration: 550; easing.type: Easing.InOutCubic }
                                    ScriptAction { script: capas.chispa(38, fila.ys + 33) }
                                    NumberAnimation { target: fila; property: "visto"; from: 0; to: 1; duration: 350; easing.type: Easing.OutBack } }

                                Item {
                                    width: parent.width; height: parent.height
                                    opacity: fila.nace * fila.ver * (1 - capas.fund)
                                    visible: opacity > 0.01
                                    Rectangle { x: 36; y: 4; width: 4; height: 58; radius: 2; color: fila.tinte }
                                    Text { x: 62; y: 6; width: capas.tilesX - 70; elide: Text.ElideRight
                                        text: fila.c.t || ""
                                        color: raiz.blanco; font.family: raiz.familia; font.pixelSize: 16; font.weight: Font.DemiBold
                                        font.letterSpacing: 10 * (1 - fila.nace) }
                                    Text { x: 62; y: 30; width: capas.tilesX - 70; elide: Text.ElideRight
                                        text: (fila.c.h ? fila.c.h + "  ·  " : "") + (fila.c.a || "")
                                        color: fila.c.vivo ? raiz.oro : raiz.gris; font.family: raiz.familia; font.pixelSize: 13 }
                                    // «+N»: los planos que no caben en la fila
                                    Rectangle {
                                        visible: fila.resto > 0
                                        x: capas.tilesX + fila.imgs.length * 104; width: 98; height: 65; radius: 4
                                        color: "#121618"; border.color: fila.est === "hecho" ? fila.tinte : "#2A3034"
                                        opacity: fila.est === "hecho" ? 1 : 0.5
                                        Behavior on opacity { NumberAnimation { duration: 300 } }
                                        Text { anchors.centerIn: parent; text: "+" + fila.resto; color: raiz.gris
                                            font.family: raiz.familia; font.pixelSize: 22; font.weight: Font.DemiBold }
                                    }
                                }
                                // el haz
                                Rectangle {
                                    visible: fila.haz < 1; z: 30
                                    x: raiz.mix(170, 1120, fila.haz) - 60; y: -12; width: 120; height: 92
                                    opacity: fila.ver
                                    gradient: Gradient { orientation: Gradient.Horizontal
                                        GradientStop { position: 0; color: "#00FFFFFF" } GradientStop { position: 0.5; color: "#70FFFFFF" } GradientStop { position: 1; color: "#00FFFFFF" } }
                                }
                                // el visto
                                Rectangle {
                                    visible: fila.visto > 0.01; z: 31
                                    x: 25; y: 20; width: 26; height: 26; radius: 13; color: raiz.blanco
                                    scale: fila.visto; opacity: (1 - capas.fund) * fila.ver
                                    Image { anchors.centerIn: parent; width: 16; height: 16; source: "image://icono/check/101214/32" }
                                }

                                // las tomas reales del capítulo: del mazo a su sitio, en curva, girando, con estela y chispas
                                Repeater {
                                    model: fila.imgs
                                    Item {
                                        id: tc
                                        readonly property int j: index
                                        readonly property string nombre: modelData
                                        property string url: ""
                                        readonly property string urlViva: raiz.fotoDe(nombre)
                                        onUrlVivaChanged: if (urlViva !== "") url = urlViva
                                        readonly property int g: fila.base + j
                                        readonly property real sx: capas.tilesX + j * 104
                                        readonly property real px0: 575 - 44 + ((g % 27) - 13) * 12
                                        readonly property real py0: 582 - (g % 3) * 5 - fila.ys
                                        readonly property bool puesta: fila.est === "hecho" || (fila.est === "llenando" && raiz.capF * fila.imgs.length >= j)
                                        property real v: 0
                                        Component.onCompleted: { url = urlViva; if (puesta) v = 1 }
                                        onPuestaChanged: {
                                            if (!puesta) { va.stop(); v = 0; return }
                                            if (!raiz.vivo) { v = 1; return }
                                            va.restart()
                                        }
                                        SequentialAnimation { id: va
                                            ScriptAction { script: fila.vuelan++ }
                                            PauseAnimation { duration: 110 * tc.j }
                                            NumberAnimation { target: tc; property: "v"; from: 0; to: 1; duration: 720; easing.type: Easing.InOutCubic }
                                            ScriptAction { script: { fila.vuelan--; capas.chispa(tc.sx + 49, fila.ys + 32); capas.cayo(tc.nombre, fila.i) } } }
                                        function bx(f) { var q = 1 - f; return q * q * px0 + 2 * q * f * ((px0 + sx) / 2 + 170) + f * f * sx }
                                        function by(f) { var q = 1 - f; return q * q * py0 + 2 * q * f * (Math.min(py0, 0) - 200) }
                                        readonly property bool volando: v > 0 && v < 1
                                        width: raiz.mix(88, 98, v); height: raiz.mix(59, 65, v)
                                        x: raiz.mix(bx(v), 575 - width / 2, capas.fund)
                                        y: raiz.mix(by(v), 255 - fila.ys - height / 2, capas.fund)
                                        scale: (1 + 0.35 * Math.sin(Math.PI * v)) * (1 + 3 * capas.fund)
                                        rotation: (raiz.ruido(g) - 0.5) * 22 * (1 - v)
                                        opacity: raiz.mix(1, fila.ver, v) * (1 - raiz.seg(capas.fund, 0.5, 1))
                                        visible: opacity > 0.01
                                        z: volando ? 20 : 1
                                        transform: Rotation { origin.x: tc.width / 2; origin.y: tc.height / 2; axis { x: 0; y: 1; z: 0 } angle: 360 * tc.v }
                                        // la estela
                                        Repeater {
                                            model: tc.volando ? 3 : 0
                                            Image {
                                                readonly property real f: Math.max(0, tc.v - 0.045 * (index + 1))
                                                x: tc.bx(f) - tc.bx(tc.v); y: tc.by(f) - tc.by(tc.v)
                                                width: tc.width; height: tc.height; source: tc.url; fillMode: Image.PreserveAspectCrop
                                                sourceSize: Qt.size(196, 130); opacity: 0.3 / (index + 1)
                                            }
                                        }
                                        Rectangle { anchors.fill: parent; anchors.margins: -4; radius: 8; color: "#000000"; opacity: 0.4 }
                                        Rectangle { anchors.fill: parent; radius: 5; color: "#121618" }
                                        Text { anchors.centerIn: parent; width: parent.width - 8; horizontalAlignment: Text.AlignHCenter; elide: Text.ElideMiddle
                                            visible: imgC.status !== Image.Ready
                                            text: tc.nombre; color: "#5C676B"; font.family: raiz.familia; font.pixelSize: 10 }
                                        Image { id: imgC; anchors.fill: parent; anchors.margins: 1.5; source: tc.url; fillMode: Image.PreserveAspectCrop; asynchronous: true; sourceSize: Qt.size(196, 130) }
                                        Rectangle { anchors.fill: parent; radius: 5; color: "transparent"; border.width: 2
                                            border.color: tc.v >= 1 ? fila.tinte : "#4A5459" }
                                    }
                                }
                            }
                        }
                        Chispas { id: chA } Chispas { id: chB } Chispas { id: chC } Chispas { id: chD }

                        // ---- «por qué va aquí»: la toma que acaba de caer, su capítulo y la cuenta real de planos
                        Item {
                            id: porque
                            x: 245; y: 486; width: 660; height: 58; z: 40
                            readonly property var c: capas.pqCap >= 0 && capas.pqCap < capas.nc ? raiz.caps[capas.pqCap] : null
                            readonly property color tinte: raiz.coloresCap[Math.max(0, capas.pqCap) % 4]
                            opacity: c !== null && capas.pqNombre !== "" && !capas.revisa && raiz.fase === "caps" ? 1 : 0
                            Behavior on opacity { NumberAnimation { duration: 300 } }
                            visible: opacity > 0.01 && c !== null     // sin toma no se queda apagándose con el texto vacío
                            Rectangle { anchors.fill: parent; radius: 14; color: "#E00C0E10"; border.color: "#2A3034" }
                            Rectangle { y: 10; width: 3; height: 38; radius: 1.5; color: porque.tinte }
                            Item {
                                x: 12; y: 8; width: 63; height: 42
                                scale: 0.8 + 0.2 * capas.pqCambio
                                Rectangle { anchors.fill: parent; radius: 5; color: "#121618" }
                                Image { anchors.fill: parent; anchors.margins: 1.5; source: raiz.fotoDe(capas.pqNombre); fillMode: Image.PreserveAspectCrop
                                    asynchronous: true; sourceSize: Qt.size(126, 84) }
                                Rectangle { anchors.fill: parent; radius: 5; color: "transparent"; border.width: 2; border.color: porque.tinte }
                            }
                            Text { x: 88; y: 8 + 6 * (1 - capas.pqCambio); width: 560; elide: Text.ElideRight
                                opacity: 0.35 + 0.65 * capas.pqCambio
                                text: capas.pqNombre + (porque.c && porque.c.h ? "  ·  " + porque.c.h : "")
                                      + "  →  Capítulo " + (capas.pqCap + 1) + " · " + (porque.c ? porque.c.t : "")
                                color: raiz.blanco; font.family: raiz.familia; font.pixelSize: 15; font.weight: Font.DemiBold }
                            Text { x: 88; y: 31; width: 560; elide: Text.ElideRight
                                opacity: 0.35 + 0.65 * capas.pqCambio
                                text: "capítulo " + (capas.pqCap + 1) + " de " + capas.nc
                                      + (porque.c && porque.c.a ? "  ·  " + porque.c.a : "") + (porque.c && porque.c.b ? "  ·  " + porque.c.b : "")
                                      + "  ·  " + capas.puestosTodos + " de " + capas.planosTodos + " planos"
                                color: raiz.gris; font.family: raiz.familia; font.pixelSize: 13 }
                        }
                    }

                    // ============================================ EL CUADRO: renderizar, masterizar y el final
                    Item {
                        id: capaCuadro
                        anchors.fill: parent
                        readonly property bool activa: raiz.fase === "cuadro"
                        property real nace: activa ? 1 : 0
                        Behavior on nace { NumberAnimation { duration: 620; easing.type: Easing.OutBack } }
                        visible: nace > 0.01
                        readonly property bool alFinal: raiz.final === "ok" || raiz.final === "aviso"
                        property real crece: alFinal ? 1 : 0
                        Behavior on crece { NumberAnimation { duration: 1000; easing.type: Easing.InOutCubic } }
                        readonly property var tomas: raiz.tomasCuadro
                        // el % REAL del render del video que sale ahora
                        readonly property real meta: raiz.versionRender ? (raiz.versionRender.pct || 0) : -1
                        property real visto: 0
                        property int idx: 0
                        onMetaChanged: {
                            if (meta < 0) return
                            if (meta < visto || !raiz.vivo) { sube.stop(); visto = meta }
                            else { sube.from = visto; sube.to = meta; sube.restart() }
                        }
                        NumberAnimation { id: sube; target: capaCuadro; property: "visto"; duration: 900; easing.type: Easing.OutCubic }
                        onVistoChanged: if (meta >= 0 && tomas.length) idx = Math.max(0, Math.min(tomas.length - 1, Math.floor(visto * tomas.length)))
                        readonly property string urlAhora: tomas.length ? tomas[Math.min(idx, tomas.length - 1)] : ""
                        onUrlAhoraChanged: marco.pasar(urlAhora)

                        // polvo de oro (solo mientras el cuadro se ve)
                        property real tic: 0
                        NumberAnimation on tic { running: raiz.vivo && capaCuadro.activa && !raiz.rindiendo && (raiz.final === "" || raiz.ahoraMs - raiz.finalDesde < 20000); from: 0; to: 600; duration: 600000; loops: Animation.Infinite }
                        Repeater {
                            model: raiz.quieto_ ? 0 : 24
                            Rectangle {
                                readonly property real vel: 8 + 14 * raiz.ruido(index + 3)
                                x: (raiz.ruido(index) * 1150 + capaCuadro.tic * (raiz.ruido(index + 20) - 0.5) * 9 + 1150) % 1150
                                y: 650 - ((raiz.ruido(index + 9) * 650 + capaCuadro.tic * vel) % 650)
                                width: 2 + 2 * raiz.ruido(index + 5); height: width; radius: width / 2
                                color: raiz.oro; opacity: (0.12 + 0.3 * raiz.ruido(index + 7)) * capaCuadro.nace
                            }
                        }

                        Item {
                            id: marco
                            x: 175; y: 30 + 14 * capaCuadro.crece; width: 800; height: 450
                            scale: (0.7 + 0.3 * capaCuadro.nace) * (1 + 0.1 * capaCuadro.crece)
                            opacity: Math.min(1, capaCuadro.nace)
                            property string srcA: ""
                            property string srcB: ""
                            property real mezcla: 1
                            property real barre: 1
                            function pasar(x) {
                                if (!x || x === srcB) return
                                srcA = srcB; srcB = x
                                if (raiz.vivo && srcA !== "") cruza.restart(); else mezcla = 1
                            }
                            Component.onCompleted: pasar(capaCuadro.urlAhora)
                            NumberAnimation { id: cruza; target: marco; property: "mezcla"; from: 0; to: 1; duration: 460; easing.type: Easing.OutCubic }
                            Item {
                                id: mascMarco
                                anchors.fill: parent; visible: false
                                layer.enabled: true; layer.smooth: true
                                layer.textureSize: Qt.size(Math.ceil(800 * lienzo.nitido), Math.ceil(450 * lienzo.nitido))
                                Rectangle { anchors.fill: parent; radius: 16; color: "#FFFFFF" }
                            }
                            RectangularShadow { anchors.fill: parent; radius: 16; blur: 70; spread: 6
                                color: Qt.rgba(226 / 255, 176 / 255, 79 / 255, raiz.escena === "render" ? 0.42 : 0.26) }
                            // (7-dic, MEDIDO: 123 c/s en vez de 62 mientras cruzaba la toma) cada toma en SU capa con
                            // la máscara, quieta por dentro; el cruce mueve solo la opacidad de la capa de encima (si se
                            // anima lo de DENTRO de una capa, la capa se rehace y el QQuickWidget pide otro cuadro)
                            Repeater {
                                model: 2
                                Item {
                                    anchors.fill: parent
                                    opacity: index === 0 ? 1 : marco.mezcla
                                    layer.enabled: true; layer.smooth: true
                                    layer.textureSize: Qt.size(Math.ceil(800 * 1.1 * lienzo.nitido), Math.ceil(450 * 1.1 * lienzo.nitido))
                                    // (8-dic, mejora 89) la toma nueva entra desenfocada y se aclara mientras cruza (la IA
                                    // «enfoca»): solo cambia el blur del efecto, la capa de dentro sigue quieta
                                    layer.effect: MultiEffect { maskEnabled: true; maskSource: mascMarco; maskThresholdMin: 0.5; maskSpreadAtMin: 1.0
                                        blurEnabled: index === 1 && !raiz.quieto_; blurMax: 32; blur: 0.85 * (1 - marco.mezcla) }
                                    Rectangle { anchors.fill: parent; color: "#0B0D0E" }
                                    Image { anchors.fill: parent; source: index === 0 ? marco.srcA : marco.srcB; fillMode: Image.PreserveAspectCrop
                                        asynchronous: true; sourceSize: Qt.size(800, 450); scale: 1.02 }
                                }
                            }
                            Rectangle { anchors.fill: parent; radius: 16; color: "transparent"; border.width: 1; border.color: "#50FFFFFF" }
                            // al terminar: un aro de oro que se abre desde el cuadro (antes una luz lo barría)
                            Rectangle {
                                visible: marco.barre < 1
                                readonly property real k: raiz.oc(marco.barre)
                                anchors.fill: parent; anchors.margins: -26 * k; radius: 16 + 26 * k
                                color: "transparent"; border.width: 2.5; border.color: raiz.oro; opacity: 1 - marco.barre
                            }
                            // «REC · 3 MIN · 62 %» con lo que dice DaVinci del render
                            Item {
                                x: 18; y: 16; visible: raiz.versionRender !== null && raiz.final === ""
                                Rectangle { id: rec; width: 12; height: 12; radius: 6; y: 4; color: raiz.rojo
                                    property bool encendido: true
                                    opacity: encendido ? 1 : 0.25
                                    // (7-dic) a saltos, como el REC de una cámara: 2 cuadros por segundo y no 60
                                    Timer { interval: 650; repeat: true
                                        running: raiz.vivo && raiz.versionRender !== null && capaCuadro.activa
                                        onTriggered: rec.encendido = !rec.encendido
                                        onRunningChanged: rec.encendido = true } }
                                Text { x: 22; color: raiz.blanco; font.family: raiz.familia; font.pixelSize: 15; font.letterSpacing: 2
                                    style: Text.Outline; styleColor: "#60000000"
                                    text: ((raiz.versionRender && raiz.versionRender.nombre) || raiz.nombreVersion(raiz.etqRender).toUpperCase())
                                          + "  ·  " + Math.round(100 * capaCuadro.visto) + "%" }
                            }
                            Chispas { id: chFinal; x: 400; y: 225; n: 40; alcance: 520; dura: 1500 }
                        }
                        // la tira: las tomas del video; en oro lo ya renderizado
                        Item {
                            opacity: capaCuadro.alFinal ? 0 : capaCuadro.nace
                            Behavior on opacity { NumberAnimation { duration: 300 } }
                            visible: opacity > 0.01
                            Repeater {
                                model: capaCuadro.tomas
                                Item {
                                    readonly property bool hecha: raiz.versionRender === null || index <= capaCuadro.idx
                                    x: 575 - capaCuadro.tomas.length * 16 + index * 32; y: 496; width: 30; height: 20
                                    Image { anchors.fill: parent; source: modelData; fillMode: Image.PreserveAspectCrop; asynchronous: true
                                        sourceSize: Qt.size(60, 40); opacity: parent.hecha ? 1 : 0.4 }
                                    Rectangle { anchors.fill: parent; color: raiz.oro; opacity: parent.hecha ? 0.25 : 0 }
                                    Rectangle { anchors.fill: parent; color: "transparent"; border.width: 2
                                        border.color: raiz.versionRender !== null && index === capaCuadro.idx ? raiz.blanco : "transparent" }
                                }
                            }
                        }
                        // el medidor de LEDs con los LUFS que se MIDIERON del video (antes y después)
                        Item {
                            id: led
                            x: 167; y: 540
                            opacity: raiz.escena === "master" ? 1 : 0
                            Behavior on opacity { NumberAnimation { duration: 320 } }
                            visible: opacity > 0.01
                            readonly property var m: raiz.eventos.master || null
                            readonly property string clave: m ? m.archivo + "|" + m.ahora : ""
                            property real v: -40
                            onClaveChanged: {
                                if (!m) { v = -40; return }
                                subeLed.stop()
                                if (!raiz.vivo) { v = m.ahora; return }
                                v = Math.max(-40, Math.min(-6, m.antes)); subeLed.from = v; subeLed.to = Math.max(-40, Math.min(-6, m.ahora)); subeLed.restart()
                            }
                            NumberAnimation { id: subeLed; target: led; property: "v"; duration: 1400; easing.type: Easing.OutCubic }
                            readonly property int lit: m ? Math.round(v + 40) : 0
                            Repeater {
                                model: 34
                                Rectangle { x: index * 24; width: 20; height: 14; radius: 2
                                    color: index < led.lit ? (index >= 24 ? raiz.oro : "#D9DEE0") : "#1A1E20" }
                            }
                            Rectangle { x: 26 * 24 - 3; y: -8; width: 2; height: 30; color: raiz.blanco }
                            Text { x: 26 * 24 - width / 2; y: -28; text: "-14"; color: raiz.blanco; font.family: raiz.familia; font.pixelSize: 14 }
                            Text { x: 34 * 24 + 14; y: -4; visible: led.m !== null; text: led.v.toFixed(1) + " LUFS"
                                color: raiz.blanco; font.family: raiz.familia; font.pixelSize: 17; font.weight: Font.DemiBold }
                        }
                        // al final: las hojas REVISAR (si hay avisos), «Abrir carpeta» y «Volver al inicio»
                        Row {
                            id: botonesFinal
                            anchors.horizontalCenter: parent.horizontalCenter; y: 566
                            spacing: 14
                            scale: Math.min(1, 1110 / Math.max(1, width)); transformOrigin: Item.Top
                            opacity: capaCuadro.alFinal ? capaCuadro.crece : 0
                            visible: opacity > 0.01
                            Repeater {
                                model: capaCuadro.alFinal ? (raiz.eventos.hojas || []) : []
                                Item {
                                    width: 96 + 12 + hojaT.implicitWidth; height: 54
                                    Rectangle { width: 96; height: 54; radius: 6; clip: true; color: "#141516"
                                        border.width: 2; border.color: zonaH.containsMouse ? "#F4F5F5" : Qt.rgba(226 / 255, 176 / 255, 79 / 255, 0.85)
                                        Image { anchors.fill: parent; anchors.margins: 3; fillMode: Image.PreserveAspectFit; source: modelData.url; asynchronous: true; sourceSize.width: 384 } }
                                    Text { id: hojaT; x: 108; anchors.verticalCenter: parent.verticalCenter
                                        text: modelData.n + (modelData.n === 1 ? " cosa para revisar" : " cosas para revisar")
                                        color: "#F3D58C"; font.family: raiz.familia; font.pixelSize: 15; font.weight: Font.DemiBold }
                                    MouseArea { id: zonaH; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor
                                        onClicked: raiz.abrirArchivo(modelData.ruta) }
                                }
                            }
                            BotonFinal { texto: "Abrir carpeta"; lleno: true; onClic: raiz.abrirCarpeta() }
                            BotonFinal { texto: "Volver al inicio"; onClic: salida.restart() }
                        }
                        // el final: destello, la luz barre el cuadro y saltan chispas
                        Connections {
                            target: raiz
                            function onFinalChanged() { if ((raiz.final === "ok" || raiz.final === "aviso") && raiz.vivo) fiestaFinal.restart() }
                        }
                        SequentialAnimation {
                            id: fiestaFinal
                            NumberAnimation { target: destelloFinal; property: "opacity"; from: 0.5; to: 0; duration: 620; easing.type: Easing.OutCubic }
                            ScriptAction { script: chFinal.saltar() }
                            NumberAnimation { target: marco; property: "barre"; from: 0; to: 1; duration: 900; easing.type: Easing.InOutCubic }
                        }
                    }
                }

                // el nombre del paso, en grande, en cada cambio (tipografía que entra desenfocada y se cierra)
                Item {
                    id: titular
                    anchors.fill: parent
                    property real f: 1
                    property string arriba: ""
                    property string grande: ""
                    readonly property real env: raiz.seg(f, 0, 0.12) * (1 - raiz.seg(f, 0.7, 1))
                    visible: f < 1
                    function decir(a, g) {
                        if (!raiz.vivo || !g) return
                        arriba = a; grande = g
                        pasaT.restart()
                    }
                    NumberAnimation { id: pasaT; target: titular; property: "f"; from: 0; to: 1; duration: 1050 }
                    RectangularShadow { anchors.centerIn: parent; width: 900; height: 200; radius: 100; blur: 240; spread: 0
                        color: "#E6000000"; opacity: titular.env }
                    Rectangle { anchors.centerIn: parent; anchors.verticalCenterOffset: 62
                        width: parent.width * 0.75 * raiz.oc(raiz.seg(titular.f, 0.05, 0.6)); height: 2; color: raiz.oro; opacity: titular.env }
                    Item {
                        anchors.fill: parent
                        opacity: titular.env
                        layer.enabled: titular.visible
                        layer.effect: MultiEffect { blurEnabled: true; blurMax: 48
                            blur: (1 - raiz.oc(raiz.seg(titular.f, 0, 0.32))) * 0.9 + raiz.seg(titular.f, 0.72, 1) * 0.9 }
                        Text { anchors.horizontalCenter: parent.horizontalCenter; anchors.verticalCenter: parent.verticalCenter
                            anchors.verticalCenterOffset: -64
                            text: titular.arriba; color: raiz.oro; font.family: raiz.familia; font.pixelSize: 18; font.weight: Font.DemiBold
                            font.letterSpacing: raiz.mix(18, 8, raiz.oc(titular.f)) }
                        Text { anchors.centerIn: parent
                            text: titular.grande; color: raiz.blanco; font.family: raiz.familia; font.weight: Font.Black
                            font.pixelSize: titular.grande.length > 12 ? 84 : 130
                            font.letterSpacing: raiz.mix(46, -2, raiz.oc(raiz.seg(titular.f, 0, 0.55))) + 14 * raiz.seg(titular.f, 0.7, 1)
                            scale: raiz.mix(1.22, 1.0, raiz.oc(titular.f)) }
                    }
                }
                Rectangle { id: destelloFinal; anchors.fill: parent; color: "#FFF6E0"; opacity: 0; visible: opacity > 0.01 }

                // se detuvo: lo que pasó y la salida
                Item {
                    anchors.fill: parent
                    opacity: raiz.final === "error" ? 1 : 0
                    Behavior on opacity { NumberAnimation { duration: 320 } }
                    visible: opacity > 0.01
                    RectangularShadow { anchors.centerIn: parent; width: 900; height: 430; radius: 60; blur: 220; spread: 0; color: "#F2050607" }
                    Image { anchors.horizontalCenter: parent.horizontalCenter; y: 190; width: 64; height: 64; source: "image://icono/aviso/E0523F/128" }
                    Text { anchors.horizontalCenter: parent.horizontalCenter; y: 274; width: 860; horizontalAlignment: Text.AlignHCenter
                        wrapMode: Text.WordWrap; maximumLineCount: 4; elide: Text.ElideRight
                        text: raiz.finalTexto || "Se detuvo"
                        color: raiz.blanco; font.family: raiz.familia; font.pixelSize: 24; font.weight: Font.DemiBold }
                    BotonFinal { anchors.horizontalCenter: parent.horizontalCenter; y: 420; texto: "Volver al inicio"; lleno: true; onClic: salida.restart() }
                }
            }
        }

        // ---- a la derecha: los videos y «Lo que hace ahora»
        Item {
            id: lado
            x: escenario.width + raiz.u(26); width: raiz.u(308); height: parent.height
            readonly property int n: mVers.count
            readonly property real hueco: raiz.u(12)
            // cada tarjeta como en el ejemplo (104 de alto); con muchos videos se encogen para que quepan todas
            readonly property real libre: height - raiz.u(34) - raiz.u(16 + 26) - raiz.u(2 * 52)
            readonly property real altoT: n === 0 ? raiz.u(104) : Math.max(raiz.u(54), Math.min(raiz.u(104), Math.floor(libre / n) - hueco))
            readonly property real totalV: n * (altoT + hueco)
            readonly property real altoLista: Math.min(totalV, height - raiz.u(34))
            property int activa: 0                     // la tarjeta que se arma o renderiza (lo dice ella)
            property real corre: Math.max(0, Math.min(totalV - altoLista, activa * (altoT + hueco) - (altoLista - altoT) / 2))
            Behavior on corre { enabled: raiz.vivo; NumberAnimation { duration: 500; easing.type: Easing.InOutCubic } }
            readonly property real feedRotulo: raiz.u(34) + n * (altoT + hueco) + raiz.u(n ? 16 : 0)
            readonly property real feedY: feedRotulo + raiz.u(26)
            readonly property int filasFeed: Math.max(0, Math.min(6, Math.floor((height - feedY) / raiz.u(52))))
            Text { y: raiz.u(10); text: qsTr("VIDEOS"); visible: lado.n > 0
                color: raiz.gris; font.family: raiz.familia; font.pixelSize: raiz.u(12); font.letterSpacing: raiz.u(3) }
            Item {
                x: -raiz.u(30); y: raiz.u(28); width: lado.width + raiz.u(60); height: lado.altoLista + raiz.u(6)
                clip: lado.totalV > lado.altoLista + 1
                Repeater {
                    model: mVers
                    TarjetaVersion {
                        x: raiz.u(30); y: raiz.u(6) + index * (lado.altoT + lado.hueco) - lado.corre
                        width: lado.width; alto: lado.altoT
                        orden: index
                        dato: model
                        onCorriendoChanged: if (corriendo) lado.activa = index
                    }
                }
            }
            Text { y: lado.feedRotulo; text: qsTr("LO QUE HACE AHORA"); visible: mFeed.count > 0 && lado.filasFeed > 0
                color: raiz.gris; font.family: raiz.familia; font.pixelSize: raiz.u(12); font.letterSpacing: raiz.u(3) }
            Repeater {
                model: mFeed
                Item {
                    id: hecho
                    visible: index < lado.filasFeed
                    y: lado.feedY + index * raiz.u(52)
                    Behavior on y { enabled: raiz.vivo; NumberAnimation { duration: 320; easing.type: Easing.OutCubic } }
                    width: lado.width
                    property real llega: 1
                    Component.onCompleted: if (index === 0 && raiz.vivo) entraH.start()
                    NumberAnimation { id: entraH; target: hecho; property: "llega"; from: 0; to: 1; duration: 450; easing.type: Easing.OutCubic }
                    opacity: llega * Math.max(0.25, 1 - index * 0.14)
                    transform: Translate { x: raiz.u(40) * (1 - hecho.llega) }
                    Rectangle { y: raiz.u(7); width: raiz.u(8); height: width; radius: width / 2; color: index === 0 ? raiz.oro : "#3A4246" }
                    Text { x: raiz.u(20); width: parent.width - raiz.u(20); text: model.texto
                        wrapMode: Text.WordWrap; maximumLineCount: 2; elide: Text.ElideRight
                        color: index === 0 ? raiz.blanco : raiz.gris; font.family: raiz.familia; font.pixelSize: raiz.u(14) }
                }
            }
        }
    }

    // ================================================================== ABAJO: los pasos con su tiempo
    Item {
        id: abajo
        x: raiz.u(40); width: parent.width - raiz.u(80); height: raiz.u(76)
        y: parent.height - height - raiz.u(16)
        Rectangle { anchors.fill: parent; radius: raiz.u(20); color: "#D90B0D0E"; border.color: "#1E2326" }
        Repeater {
            model: mPasos
            Item {
                id: paso
                readonly property string e: model.estado
                readonly property real ancho: (abajo.width - raiz.u(60)) / Math.max(1, mPasos.count)
                x: raiz.u(30) + index * ancho; y: raiz.u(12); width: ancho - raiz.u(10); height: raiz.u(58)
                opacity: e === "saltado" ? 0.35 : 1
                property real lleno: e === "hecho" ? 1 : e === "activo" ? (model.pct >= 0 ? model.pct : 0.05) : 0
                Behavior on lleno { NumberAnimation { duration: 500; easing.type: Easing.OutCubic } }
                Rectangle { width: parent.width; height: raiz.u(4); radius: height / 2; color: "#1FFFFFFF" }
                Rectangle { width: parent.width * paso.lleno; height: raiz.u(4); radius: height / 2
                    color: paso.e === "hecho" ? raiz.blanco : paso.e === "error" ? raiz.rojo : raiz.oro }
                Item {
                    y: raiz.u(18); width: raiz.u(22); height: width
                    Rectangle { anchors.fill: parent; radius: width / 2; color: paso.e === "hecho" ? raiz.blanco : "transparent"
                        border.width: paso.e === "hecho" ? 0 : raiz.u(2)
                        border.color: paso.e === "activo" ? raiz.oro : paso.e === "error" ? raiz.rojo : "#363E42" }
                    Image { anchors.centerIn: parent; width: raiz.u(13); height: width; visible: paso.e === "hecho"
                        source: "image://icono/check/101214/" + Math.max(8, width); sourceSize: Qt.size(width * 4, height * 4) }
                    Rectangle { anchors.centerIn: parent; width: raiz.u(8); height: width; radius: width / 2; color: raiz.oro; visible: paso.e === "activo" }
                    Arco {
                        anchors.fill: parent; visible: paso.e === "activo"
                        grosor: raiz.u(2); color: "#FFF1CF"; barrido: 70
                        NumberAnimation on inicio { running: paso.e === "activo" && raiz.vivo && raiz.final === "" && !raiz.rindiendo; from: 0; to: 360; duration: 1200; loops: Animation.Infinite }
                    }
                }
                Text { x: raiz.u(32); y: raiz.u(11); width: parent.width - raiz.u(34); elide: Text.ElideRight
                    text: model.nombre
                    color: paso.e === "hecho" ? raiz.blanco : paso.e === "activo" ? raiz.oro : paso.e === "error" ? "#FF8A80" : "#6C767A"
                    font.family: raiz.familia; font.pixelSize: raiz.u(16); font.weight: paso.e === "activo" ? Font.DemiBold : Font.Normal }
                Text { x: raiz.u(32); y: raiz.u(34); width: parent.width - raiz.u(34); elide: Text.ElideRight
                    text: (paso.e !== "activo" ? model.tiempo
                           : model.resta >= 0 ? (model.resta < 60 ? "menos de 1 min" : "~" + Math.round(model.resta / 60) + " min")
                           : model.desde > 0 ? raiz.reloj(raiz.ahoraMs - model.desde) : model.tiempo)
                          + (paso.e === "activo" && model.detalle ? "  ·  " + model.detalle : "")
                    color: paso.e === "activo" ? "#E9D3A2" : paso.e === "hecho" ? raiz.gris : "#4E575B"
                    font.family: raiz.familia; font.pixelSize: raiz.u(14) }
            }
        }
    }

    // ================================================================== PIEZAS
    // chispas de oro que saltan desde su sitio (caen con gravedad y se apagan)
    component Chispas: Item {
        id: ch
        property int n: 12
        property real alcance: 60
        property int dura: 800
        property real f: 1
        property int semilla: 0
        width: 1; height: 1; z: 50
        visible: f < 1
        function saltar() { if (!raiz.vivo) return; semilla++; salta.restart() }
        NumberAnimation { id: salta; target: ch; property: "f"; from: 0; to: 1; duration: ch.dura }
        Repeater {
            model: ch.visible ? ch.n : 0
            Rectangle {
                readonly property real ang: index * 2 * Math.PI / ch.n + raiz.ruido(index + ch.semilla * 7) * 0.8
                readonly property real d: ch.alcance * (0.6 + 0.6 * raiz.ruido(index * 5 + ch.semilla)) * raiz.oc(ch.f)
                width: 3 + 2 * raiz.ruido(index); height: width; radius: width / 2
                color: index % 3 === 0 ? "#FFFFFF" : (index % 2 ? "#E2B04F" : "#FFF1CF")
                x: Math.cos(ang) * d - width / 2
                y: Math.sin(ang) * d * 0.8 + 50 * ch.f * ch.f - width / 2
                opacity: 1 - ch.f
            }
        }
    }

    // un dato medido, en su pastilla
    component Chip: Rectangle {
        property string texto: ""
        property color tono: "#F4F5F5"
        visible: texto !== ""
        height: 30; width: chipT.implicitWidth + 24; radius: 15
        color: "#14FFFFFF"; border.width: 1; border.color: Qt.rgba(tono.r, tono.g, tono.b, 0.6)
        Text { id: chipT; anchors.centerIn: parent; text: parent.texto; color: parent.tono
            font.family: raiz.familia; font.pixelSize: 14 }
    }

    // (5-dic) una fila del «por qué» del veredicto: el motivo, lo medido y su barra a escala
    component FilaPor: Item {
        id: fp
        property string nombre: ""
        property string valor: ""
        property real parte: 0          // 0-1 de la barra
        property color tono: raiz.rojo
        property real ve: 1
        width: parent ? parent.width : 0; height: 30; opacity: ve
        transform: Translate { x: 26 * (1 - fp.ve) }
        Rectangle { y: 5; width: 9; height: 9; radius: 4.5; color: fp.tono }
        Text { x: 19; width: parent.width - 19 - valT.implicitWidth - 8; elide: Text.ElideRight; text: fp.nombre
            color: raiz.claro; font.family: raiz.familia; font.pixelSize: 15 }
        Text { id: valT; anchors.right: parent.right; text: fp.valor
            color: raiz.blanco; font.family: raiz.familia; font.pixelSize: 15; font.weight: Font.Bold }
        Rectangle { y: 24; width: parent.width; height: 3; radius: 1.5; color: "#1A1E20" }
        Rectangle { y: 24; width: parent.width * Math.max(0.015, Math.min(1, fp.parte)) * fp.ve; height: 3; radius: 1.5; color: fp.tono }
    }

    // los botones del final (en el lienzo de la escena): blanco el principal, de vidrio el otro
    component BotonFinal: Item {
        id: bf
        property string texto: ""
        property bool lleno: false
        signal clic()
        width: bfT.implicitWidth + 48; height: 44
        scale: bfZ.pressed ? 0.96 : bfZ.containsMouse ? 1.03 : 1
        Behavior on scale { NumberAnimation { duration: bfZ.pressed ? 90 : 300; easing.type: bfZ.pressed || raiz.quieto_ ? Easing.OutQuad : Easing.OutBack; easing.overshoot: 2.2 } }
        Rectangle { anchors.fill: parent; radius: height / 2; visible: bf.lleno; color: Qt.rgba(244 / 255, 245 / 255, 245 / 255, bfZ.containsMouse ? 1 : 0.96) }
        Vidrio { anchors.fill: parent; radio: height / 2; tinteA: 0.07; visible: !bf.lleno
            encima: bfZ.containsMouse; apretado: bfZ.pressed }
        Text { id: bfT; anchors.centerIn: parent; text: bf.texto
            color: bf.lleno ? "#101214" : "#F4F5F5"; font.family: raiz.familia; font.pixelSize: 16; font.weight: Font.DemiBold }
        MouseArea { id: bfZ; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: bf.clic() }
    }

    // un video en su tarjeta, como en el ejemplo: su miniatura, el nombre con que sale, el estado, la barra y cuándo
    // sale. Al quedar LISTO lo celebra una vez (borde de oro, onda y chispas) y desde ahí se abre con doble clic;
    // también el ya armado («armada»)
    component TarjetaVersion: Item {
        id: tv
        property var dato: ({})
        property int orden: 0
        property real alto: raiz.u(104)
        property bool abriendo: false
        readonly property string e: dato.estado || "cola"
        readonly property bool listo: e === "listo"
        readonly property bool corriendo: e === "render" || e === "armando"
        readonly property bool seAbre: listo || e === "armada"
        readonly property bool amplia: alto >= raiz.u(96)
        readonly property real meta: seAbre ? 1.0 : corriendo ? (dato.pct || 0) : 0
        property real visto: meta
        Behavior on visto { NumberAnimation { duration: 900; easing.type: Easing.OutCubic } }
        property string _antes: ""
        property string salio: ""               // la hora a la que quedó listo (la de verdad)
        property real cel: 1                    // 0-1: la celebración
        readonly property bool encima: zonaT.containsMouse && seAbre
        onEChanged: {
            if (e === "listo" && _antes !== "" && _antes !== "listo" && Date.now() - raiz.entradaMs > 1200) {
                salio = Qt.formatTime(new Date(), "HH:mm")
                celebrar(0)
                raiz.anunciarListo(dato.etq || "")
            }
            if (e !== "listo") salio = ""
            _antes = e
        }
        function celebrar(espera) {
            if (raiz.quieto_ || !raiz.visible) return
            fiesta.stop()
            cel = 0
            esperaF.duration = espera
            fiesta.start()
        }
        Connections {                           // el final: todas las listas se encienden en cascada
            target: raiz
            function onFinalChanged() {
                if ((raiz.final === "ok" || raiz.final === "aviso") && tv.listo) tv.celebrar(450 + 150 * tv.orden)
            }
        }
        SequentialAnimation {
            id: fiesta
            PauseAnimation { id: esperaF; duration: 0 }
            NumberAnimation { target: tv; property: "cel"; from: 0; to: 1; duration: 1300 }
        }
        height: alto
        scale: (1 + 0.05 * Math.sin(Math.PI * Math.min(1, cel * 2.5))) * (zonaT.pressed && seAbre ? 0.985 : 1)
        opacity: 0
        Component.onCompleted: { _antes = e; entraT.start() }
        SequentialAnimation { id: entraT
            PauseAnimation { duration: raiz.quieto_ ? 0 : 60 * tv.orden }
            NumberAnimation { target: tv; property: "opacity"; to: 1; duration: 260; easing.type: Easing.OutCubic } }

        Rectangle {
            anchors.fill: parent; radius: raiz.u(14)
            color: tv.encima ? "#1B2023" : tv.e === "render" ? "#15130D" : "#101315"
            border.width: 1
            border.color: tv.encima ? "#FFFFFF" : tv.listo ? "#5C4C26" : tv.corriendo ? "#4A3D1E" : tv.e === "error" ? "#7A2E28" : "#252A2D"
            Behavior on border.color { ColorAnimation { duration: 220 } }
        }
        Rectangle { anchors.fill: parent; anchors.margins: -raiz.u(3); radius: raiz.u(17); color: "transparent"
            border.width: raiz.u(2); border.color: raiz.oro; opacity: (1 - tv.cel) * 0.9; visible: tv.cel < 1 }
        Rectangle {                              // la onda al quedar listo
            anchors.centerIn: parent
            width: tv.width * (1 + 0.22 * raiz.oc(tv.cel)); height: tv.height * (1 + 0.5 * raiz.oc(tv.cel)); radius: raiz.u(18)
            color: "transparent"; border.width: raiz.u(2); border.color: raiz.oro
            opacity: (1 - tv.cel) * 0.8; visible: tv.cel > 0 && tv.cel < 1
        }
        Item {
            id: mini
            x: tv.amplia ? raiz.u(12) : raiz.u(8); y: x
            height: tv.amplia ? raiz.u(68) : tv.alto - 2 * y; width: Math.round(height * 120 / 68)
            clip: true
            Rectangle { anchors.fill: parent; color: "#0B0D0E" }
            Image { anchors.fill: parent; source: raiz.portadaDe(tv.dato.etq, tv.orden * 5)
                fillMode: Image.PreserveAspectCrop; asynchronous: true; sourceSize: Qt.size(240, 136)
                opacity: tv.seAbre ? 1 : tv.corriendo ? 0.8 : 0.4
                Behavior on opacity { NumberAnimation { duration: 300 } } }
            Rectangle { visible: tv.e === "render"; y: parent.height - height; height: raiz.u(4); width: parent.width * tv.visto; color: raiz.oro }
            Rectangle { anchors.fill: parent; color: "transparent"; border.color: "#30FFFFFF"; radius: 2 }
            Rectangle { visible: tv.seAbre; anchors.centerIn: parent; width: Math.min(raiz.u(30), parent.height * 0.6); height: width; radius: width / 2; color: "#E6F4F5F5"
                scale: tv.encima ? 1.15 : 1
                Behavior on scale { NumberAnimation { duration: 200; easing.type: Easing.OutBack } }
                Image { anchors.centerIn: parent; anchors.horizontalCenterOffset: raiz.u(1); width: parent.width * 0.5; height: width
                    source: "image://icono/play/101214/" + Math.max(8, Math.round(width)); sourceSize: Qt.size(width * 4, height * 4) } }
        }
        Repeater {                               // chispas de la celebración
            model: tv.cel > 0 && tv.cel < 1 ? 14 : 0
            Rectangle {
                readonly property real a: index * Math.PI * 2 / 14 + 0.3
                readonly property real d: raiz.u(16 + (index % 2 ? 70 : 115) * raiz.oc(tv.cel))
                width: raiz.u(index % 3 ? 4 : 6); height: width; radius: width / 2; color: index % 2 ? raiz.oro : "#FFF1CF"
                x: mini.x + mini.width / 2 + Math.cos(a) * d * 1.3; y: tv.height / 2 + Math.sin(a) * d * 0.8
                opacity: 1 - tv.cel
            }
        }
        readonly property real tx: mini.x + mini.width + raiz.u(12)
        readonly property real tw: width - tx - raiz.u(12)
        Text {
            x: tv.tx; y: tv.amplia ? raiz.u(10) : raiz.u(7)
            width: tv.tw; elide: Text.ElideRight
            wrapMode: Text.WordWrap; maximumLineCount: tv.amplia ? 2 : 1; lineHeight: 0.95
            text: tv.dato.nombre || raiz.nombreVersion(tv.dato.etq).toUpperCase()
            color: raiz.blanco; font.family: raiz.familia; font.pixelSize: raiz.u(12); font.weight: Font.DemiBold; font.letterSpacing: raiz.u(0.5)
        }
        Image {
            visible: tv.seAbre && !tv.abriendo
            x: tv.tx; y: linea.y + raiz.u(3); width: raiz.u(12); height: width
            source: "image://icono/check/F4F5F5/" + Math.max(8, Math.round(width)); sourceSize: Qt.size(width * 4, height * 4)
        }
        Text {
            id: linea
            x: tv.tx + (tv.seAbre && !tv.abriendo ? raiz.u(18) : 0); y: tv.amplia ? raiz.u(46) : raiz.u(24)
            width: tv.tw - (tv.seAbre && !tv.abriendo ? raiz.u(18) : 0); elide: Text.ElideRight
            textFormat: Text.StyledText
            readonly property string colorEstado: tv.seAbre ? "#F4F5F5" : tv.e === "error" ? "#FF8A80"
                                                  : tv.corriendo ? "#E2B04F" : tv.e === "cola" ? "#6C767A" : "#C9D2D5"
            function contar(s) { return (s || "").replace(/(\d+)(\s*%)/, function (m, n, sp) { return Math.round(tv.visto * 100) + sp }) }
            text: tv.abriendo ? "<font color='#FFFFFF'><b>Abriendo…</b></font>"
                  : "<font color='" + colorEstado + "'>" + (tv.e === "render" || tv.seAbre ? "<b>" + contar(tv.dato.texto) + "</b>" : (tv.dato.texto || "")) + "</font>"
            font.family: raiz.familia; font.pixelSize: tv.amplia ? raiz.u(14) : raiz.u(13)
        }
        Rectangle {
            x: tv.tx; y: tv.amplia ? raiz.u(68) : tv.alto - raiz.u(9)
            width: tv.tw; height: raiz.u(3); radius: height / 2; color: "#1FFFFFFF"
            Rectangle { height: parent.height; radius: height / 2; width: parent.width * tv.visto
                color: tv.seAbre ? raiz.blanco : tv.corriendo ? raiz.oro : raiz.gris }
        }
        Text {
            visible: tv.amplia
            x: tv.tx; y: raiz.u(78); width: tv.tw; elide: Text.ElideRight
            readonly property string cuando: /^sali/.test(tv.dato.hora || "") ? tv.dato.hora : tv.salio !== "" ? "salió " + tv.salio : ""
            text: tv.seAbre ? (cuando !== "" ? cuando + "  ·  " : "") + "doble clic"
                  : tv.e === "render" && tv.dato.detalle ? tv.dato.detalle : (tv.dato.hora || "")
            color: tv.encima ? raiz.blanco : raiz.gris; font.family: raiz.familia; font.pixelSize: raiz.u(12)
        }
        MouseArea {
            id: zonaT
            anchors.fill: parent
            hoverEnabled: true
            cursorShape: tv.seAbre ? Qt.PointingHandCursor : Qt.ArrowCursor
            onDoubleClicked: {
                if (!tv.seAbre) return
                tv.abriendo = true
                quitaAbriendo.restart()
                tv.celebrar(0)
                raiz.abrirVideo(tv.dato.etq || "")
            }
        }
        Timer { id: quitaAbriendo; interval: 1600; onTriggered: tv.abriendo = false }
    }
}
