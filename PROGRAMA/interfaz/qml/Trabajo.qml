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
    // ---- (22-dic, la persona: «mejorar las animaciones de los análisis y armando y de ia y oído y de todos los pasos que
    // sean animaciones más impactantes y con datos reales») LAS ESCENAS NUEVAS: una por paso y cada una en su archivo,
    // Analisis*.qml (Analizar, IA y oído) y Armado*.qml (Armar, Revisar, Renderizar, Masterizar y el final). Leen lo suyo de
    // datosAnalisis / datosArmado (datos_analisis.py, datos_armado.py → barra_qml.Buzon). Cada una dice `ocupa` (tiene
    // datos: tapa la escena de siempre) y `luz` (la foto que ilumina el fondo y sale en la tarjeta del video). Si no existe,
    // falla, está apagada o no tiene datos, se ve la de siempre
    property var datosAnalisis: ({})
    property var datosArmado: ({})
    property var datosAnalisisParte: null      // solo las claves que cambian (Buzon, parte=True)
    property var datosArmadoParte: null
    // un objeto NUEVO con lo de antes y lo que cambió: con el mismo, QML no avisa a nadie
    function _mezclar(base, parte) {
        var d = {}, c
        for (c in base) d[c] = base[c]
        for (c in parte) d[c] = parte[c]
        return d
    }
    // (la parte se suelta al usarla: así una igual que llegue después también avisa)
    onDatosAnalisisParteChanged: if (datosAnalisisParte) { var a = datosAnalisisParte; datosAnalisisParte = null; datosAnalisis = _mezclar(datosAnalisis, a) }
    onDatosArmadoParteChanged: if (datosArmadoParte) { var b = datosArmadoParte; datosArmadoParte = null; datosArmado = _juntar(datosArmado, b) }
    // (22-dic, MEDIDO) lo de datos_armado llega como texto y se convierte UNA vez: lo que no cambió sigue siendo EL MISMO
    // objeto (el dict de Python se envuelve otra vez en cada lectura: todo parecía nuevo y la línea entera se rehacía, 20-25 ms
    // por entrega). «fotos/<línea>» cambia solo esa línea; «_nuevo» es otro trabajo: lo de antes se suelta
    function _juntar(base, parte) {
        var d = {}, c, k, v, i
        if (parte._nuevo === undefined) for (c in base) d[c] = base[c]
        for (c in parte) {
            v = parte[c]
            if (typeof v === "string") v = JSON.parse(v)
            i = c.indexOf("/")
            if (i < 0) { d[c] = v; continue }
            var de = c.slice(0, i), m = {}
            for (k in d[de]) m[k] = d[de][k]
            m[c.slice(i + 1)] = v
            d[de] = m
        }
        return d
    }
    // (23-dic, mejora 2825; VISTO en la boda 62) el juez mira ANTES de armar, con el paso todavía en «IA y oído»: su escena va
    // en la de Armar, y durante 68 minutos la página repetía lo del análisis
    readonly property bool juezAntes: p2620 && escena === "ia" && !!datosArmado && datosArmado.adelanto === true
    readonly property bool p2620: typeof pulido !== "undefined" && !!pulido.m2620   // las escenas de Armar al final
    // la que tapa a la de siempre (o null): mientras tapa, lo de debajo no se anima (un Behavior escondido también pide
    // cuadros) y el muro solo se llena
    readonly property var nueva: escAnalisis.cubre ? escAnalisis.item : escArmar.cubre ? escArmar.item : escRevisar.cubre ? escRevisar.item
                                 : escRender.cubre ? escRender.item : escMaster.cubre ? escMaster.item : escFinal.cubre ? escFinal.item : null
    readonly property bool tapado: nueva !== null || relevo.running
    property bool _cubria: false
    onNuevaChanged: { var c = nueva !== null; if (c) relevo.stop(); else if (_cubria && final === "") relevo.restart(); _cubria = c }
    Timer { id: relevo; interval: 700 }       // de una escena nueva a la siguiente: la de siempre no asoma en medio
    readonly property string luzNueva: nueva && nueva.luz ? String(nueva.luz) : ""
    // (23-dic) cancelado o detenido, el muro se queda quieto detrás del mensaje (empezaba a pasar las tomas que quedaban en fila)
    onTapadoChanged: if (tapado) _soltarTurno(); else if (_hay && final === "") _despierta()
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
    // (15-dic, mejora 1139) el final terminó sin que nadie lo viera (ventana minimizada o en otro programa): al
    // volver, Python sube repetirN y el destello, la luz del cuadro y las tarjetas en cascada se repiten UNA vez
    property int repetirN: 0
    signal repetirFinal()
    readonly property bool p1165: typeof pulido !== "undefined" && !!pulido.m1165   // un clic en la miniatura abre
    readonly property bool p1157: typeof pulido !== "undefined" && !!pulido.m1157   // el que no salió lleva «×»
    readonly property bool p2342: typeof pulido !== "undefined" && !!pulido.m2342   // (17-dic) velo de la ficha, tarjeta con aire
    readonly property bool p2343: typeof pulido !== "undefined" && !!pulido.m2343   // (17-dic) «Tu día» y la cámara lenta
    readonly property bool p2344: typeof pulido !== "undefined" && !!pulido.m2344   // (17-dic) «La música» sobre los capítulos
    readonly property bool p2821: typeof pulido !== "undefined" && !!pulido.m2821   // (23-dic) la barra de abajo, a escala del tiempo
    readonly property bool p2885: typeof pulido !== "undefined" && !!pulido.m2885   // (23-dic) los avisos, enteros y sin tapar nada
    readonly property bool p2345: typeof pulido !== "undefined" && !!pulido.m2345   // (17-dic) la revisión: el video una vez
    onRepetirNChanged: if (repetirN > 0 && typeof pulido !== "undefined" && !!pulido.m1139 && (final === "ok" || final === "aviso")) repetirFinal()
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
    // (9-dic, la persona: «mejora la adaptabilidad en mi pantalla y para múltiples tamaños») la página se reparte según
    // la FORMA de la ventana. «ancha» (ultraancha, 21:9 o más): el título, el % y «Cancelar» pasan a una columna a la
    // izquierda y la escena ocupa todo el alto (antes quedaba chica entre dos franjas negras). «alta» (angosta: media
    // pantalla, monitor de pie): los videos bajan a una fila bajo la escena, que usa todo el ancho
    readonly property real razon: width / Math.max(1, height)
    readonly property bool ancha: razon > 2.2
    readonly property bool alta: razon < 1.45
    readonly property real k: Math.max(0.5, Math.min(width / (alta ? 1200 : 1600), height / 900))
    function u(v) { return Math.round(v * k) }
    readonly property color oro: "#E2B04F"
    readonly property color blanco: "#F4F5F5"
    readonly property color claro: "#C9D2D5"
    readonly property color gris: "#A4AEB2"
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
    function nitDe(f) { var m = /(?:n[ií]tida|calidad) (\d+) %/.exec(f || ""); return m ? parseInt(m[1]) : -1 }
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
    // (8-dic) lo que la IA grande vio de la toma de principio a fin (trailer_xv._evento_trabajo, «IA fin»):
    // {c: [{t, e}] cuadros, d: lo que dura, a-b: de dónde a dónde sirve, e: emoción 1-5, v: veredicto, p, k, f}
    property var mFin: null
    readonly property var estadoCuadro: ({ "bien": "bien", "borrosa": "borrosa", "barrida": "barrida", "tapada": "tapada",
        "piso": "al piso", "techo": "al techo", "espaldas": "de espaldas", "sin_sujeto": "sin nadie", "oscura": "oscura",
        "delante": "algo delante", "sin_ver": "sin ver" })     // (mejora 2343) los de la cámara lenta
    property int _carasId: 0
    readonly property var nombreMotivo: ({ "P": "al piso o sin gente", "L": "ladeada", "O": "oscura", "Q": "luces reventadas",
                                           "M": "movida", "S": "grabada sin querer", "D": "desenfocada", "A": "acomodando la cámara",
                                           "E": "ojos cerrados", "F": "cara fuera de foco", "R": "repetida", "C": "muy corta",
                                           "G": "de espaldas o sin cabeza", "N": "no se ve ninguna cara",
                                           "T": "algo delante", "J": "no le gustó al juez", "I": "mala de principio a fin" })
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
        if (/algo delante/.test(t)) return "T"                // (23-dic) los del armado: sin su letra, la fila
        if (/el juez/.test(t)) return "J"                     // de su motivo salía sin nombre (la «I», en 35 de 78 tomas fuera)
        if (/principio a fin/.test(t)) return "I"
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
    property var capRitmo: null       // (17-dic, mejora 2344) su canción (ritmo.py: golpes, compases, partes, bpm)
    property int capK: -1
    property real capF: 0
    property bool capPuestos: false
    property var _tomasDe: ({})       // {clave del video: [archivos de sus capítulos]}: el cuadro del render los pasa

    // ---- (9-dic, propuestas 19-23, 25 y 26) el muro
    property string iaNombre: ""      // la toma que la IA mira AHORA: el marco oro viaja hasta su tesela
    property bool liviano: false      // Python (rendimiento.liviano): el muro entra en cascada, sin giro 3D
    property var renombres: ({})      // Python: {nombre de antes: nombre nuevo} cuando el análisis renombra el material
    property bool _renombrando: false
    property bool barajando: false    // las teselas viajan a su sitio nuevo (una sola vez, al ordenarse el día)
    property int sobreTesela: -1      // la tesela bajo el ratón
    ListModel { id: mHuecos }         // {hid, slot, motivo}: el hueco que deja la descartada, con su motivo
    property int _huecoId: 0
    Timer { id: finBaraja; interval: 760; onTriggered: raiz.barajando = false }
    function momentoDe(nombre) { var m = /\(([^)]+)\)\.[A-Za-z0-9]+$/.exec(nombre || ""); return m ? m[1] : "" }
    function _claveOrden(nombre) {
        if (!nombre) return "~"
        var o = ["MAQUILLAJE", "IGLESIA", "FIESTA"].indexOf(momentoDe(nombre)), n = /(\d+)/.exec(nombre)
        return (o < 0 ? 8 : o) + ("00000" + (n ? n[1] : "")).slice(-6) + nombre
    }
    function _hueco(i, motivo) { if (vivo && motivo !== "" && mHuecos.count < 8) mHuecos.append({ "hid": ++_huecoId, "slot": i, "motivo": motivo }) }
    function _quitaHueco(hid) { for (var i = 0; i < mHuecos.count; i++) if (mHuecos.get(i).hid === hid) { mHuecos.remove(i); return } }
    onRenombresChanged: {
        var r = renombres || {}, i, hay = false
        for (var k in r) { hay = true; break }
        if (!hay || mMuro.count === 0) return
        _renombrando = true
        for (i = 0; i < mMuro.count; i++) { var nn = r[mMuro.get(i).nombre]; if (nn) mMuro.setProperty(i, "nombre", nn) }
        _renombrando = false
        var pasa = function (lista, campo) {
            return lista.map(function (x) {
                if (!r[x[campo]]) return x
                var o = {}; for (var q in x) o[q] = x[q]
                o[campo] = r[x[campo]]; return o })
        }
        _cola = pasa(_cola, "archivo"); _colaA = pasa(_colaA, "nombre")
        if (r[mNombre]) mNombre = r[mNombre]
        if (r[iaNombre]) iaNombre = r[iaNombre]
        // el día ya tiene su orden: las teselas quedan por momento y por número (ordenación por selección, con move)
        barajando = vivo && fase === "muro"
        for (var t = 0; t < mMuro.count - 1; t++) {
            var menor = t, km = _claveOrden(mMuro.get(t).nombre)
            for (i = t + 1; i < mMuro.count; i++) { var ki = _claveOrden(mMuro.get(i).nombre); if (ki < km) { km = ki; menor = i } }
            if (menor !== t) mMuro.move(menor, t, 1)
        }
        if (barajando) finBaraja.restart()
    }
    function _slotDe(nombre) { for (var i = 0; i < mMuro.count; i++) if (mMuro.get(i).nombre === nombre) return i; return -1 }
    function ponerEnMuro(nombre) {
        var i = _slotDe(nombre)
        if (i >= 0) return i
        var nuevo = { "nombre": nombre, "nit": -1, "marca": 0, "juicio": "", "ia": false, "motivo": "", "tira": "", "dice": "", "prota": false }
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
    function _vaciar(i) { if (i >= 0 && i < mMuro.count) mMuro.set(i, { "nombre": "", "nit": -1, "marca": 0, "juicio": "", "ia": false, "motivo": "", "tira": "", "dice": "", "prota": false }) }
    function _llenarMuro() {
        if (_ultimoJuicio > 0) return                    // ya hay veredictos: los huecos son de las que cayeron
        for (var i = 0; i < fotosNombres.length && mMuro.count < nMuro; i++)
            if (fotosNombres[i] && _slotDe(fotosNombres[i]) < 0)
                mMuro.append({ "nombre": fotosNombres[i], "nit": -1, "marca": 0, "juicio": "", "ia": false, "motivo": "", "tira": "", "dice": "", "prota": false })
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
        mFin = (j && j.fin) || null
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
    readonly property real nitidoL: lienzo.nitido      // (22-dic) a qué tamaño pintar una capa de las escenas Armado*.qml
    readonly property bool oyendo: vivo && !tapado && fase === "muro" && (escena === "ia" || ((mModo === "ia" || mModo === "caras") && (turno !== "muro" || _hay)))
    property real eqT: 0
    NumberAnimation on eqT { from: 0; to: 600; duration: 600000; loops: Animation.Infinite; running: raiz.oyendo }
    readonly property real golpeMuro: oyendo ? Math.exp(-(eqT % 0.577) * 7) * (1 - microVis) : 0
    Behavior on microVis { NumberAnimation { duration: 240; easing.type: Easing.OutCubic } }
    property int _enTurno: 0
    property int _ocioso: 0           // latidos sin nada nuevo con la ficha a la vista (se deja leer antes de la ola)
    property int olaSerie: 0          // sube cada vez que la ola cruza: las teselas revelan lo nuevo
    // (9-dic, propuesta 89) la toma que se arma o renderiza AHORA (la miniatura de su tarjeta cruza a ella)
    readonly property string tomaAhora: luzNueva !== "" ? luzNueva : fase === "caps" ? fotoDe(capas.pqNombre) : fase === "cuadro" ? marco.srcB : ""
    property string sigue: ""         // Python (propuesta 90): el evento que sigue en la cola, o ""
    // (propuesta 99) al entrar con pasos ya hechos (un armado que continúa) se marcan en cascada rápida
    property bool pasosVistos: true
    property bool recienEntra: false
    Timer { id: vePasos; interval: 380; onTriggered: raiz.pasosVistos = true }
    Timer { id: finEntra; interval: 1900; onTriggered: raiz.recienEntra = false }
    // (propuesta 95) las tomas distintas que entraron en los videos
    readonly property int tomasUsadas: {
        var v = {}, n = 0
        for (var c in _tomasDe) { var l = _tomasDe[c] || []; for (var i = 0; i < l.length; i++) if (!v[l[i]]) { v[l[i]] = 1; n++ } }
        return n
    }
    // (propuesta 87) el primer número de un hecho, contado hasta f (0-1); las horas no se tocan
    function contarHasta(s, f) {
        return String(s || "").replace(/(^|[^\d:.,])(\d{2,6})(?![\d:.,])/, function (m, antes, n) { return antes + Math.round(parseInt(n) * f) })
    }
    property int saltadas: 0          // (9-dic, propuesta 54) las tomas limpias que la cola con prisa mandó directo al muro
    property int saltadasId: 0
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
    function _despierta() {
        if (tapado) {                            // (22-dic) lo enseña la escena nueva: aquí solo se llena el muro
            var q = _cola
            _cola = []; if (_colaA.length) _colaA = []
            for (var i = 0; i < q.length; i++) _alMuro(q[i])
            return
        }
        if (!latido.running && turno !== "ola" && fase === "muro") { _tic(); latido.restart() }
    }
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
        if (!j || !j.archivo) return            // (17-dic) un veredicto sin archivo dejaba una tesela con nombre undefined
        var i = ponerEnMuro(j.archivo)
        mMuro.set(i, { "juicio": j.veredicto || "", "motivo": j.veredicto === "fuera" ? (j.texto || "") : "", "tira": j.mapa || "",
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
            // (9-dic) la que aún no tiene su miniatura deja pasar a otra del mismo pase que sí (como en el juicio):
            // lo que la IA dice se enseña SOBRE la imagen, nunca sobre un cuadro vacío
            if (fotoDe(p.nombre) === "")
                for (var qa = 0; qa < Math.min(ca.length, 6); qa++)
                    if (ca[qa].modo === p.modo && fotoDe(ca[qa].nombre) !== "") { var oa = ca[qa]; ca[qa] = p; p = oa; break }
            _colaA = ca
            var fueraA = p.modo === "analiza" ? _fueraDe(p.ficha) : ""
            if (fueraA !== "") {                    // la que queda fuera: la ola la tira del muro
                var sa = ponerEnMuro(p.nombre)
                mMuro.set(sa, { "juicio": "fuera", "motivo": fueraA, "marca": mMuro.get(sa).marca + 1 })
            }
            _mostrar(p.modo, p.nombre, p.ficha, fueraA !== "" ? fueraA : p.texto, fueraA !== "" ? "fuera" : "", p.j)
            // (7-dic) lo que dijo la IA se tiene que poder leer: en el repaso llegan juntas y pasaban en menos de 1 s
            latido.interval = fueraA !== "" || p.modo === "caras" ? 2600 : p.modo === "ia" ? (p.j && p.j.fin ? (_colaA.length > 3 ? 2300 : 3600) : _colaA.length > 3 ? 1500 : 2400)
                            : /→/.test(p.ficha) ? 2000 : _colaA.length > 3 ? 420 : 780
        } else if (_cola.length) {
            var c = _cola.slice(), j = c.shift()       // una lista NUEVA: con la misma, QML no avisa del cambio
            // con mucha cola, las tomas limpias solo se anotan en el muro (la ola las enseña): el tiempo es para las
            // que tienen algo que contar
            for (var salto = 0; c.length > 10 && salto < 12 && j.veredicto === "sirve" && !_conMalo(j.mapa); salto++) { _alMuro(j); j = c.shift() }
            if (salto > 0) { saltadas = salto; saltadasId++ }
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
        if (ev.analiza) _vistosN = Math.max(_vistosN, ev.analiza.total); else if (!ev.feed) _vistosN = 0
        // «lo que hace ahora»
        var f = ev.feed || []
        if (!f.length) { if (mFeed.count) mFeed.clear(); _ultimoFeed = 0 }
        else {
            var estan = {}, tope = _ultimoFeed, k, lugar
            for (i = 0; i < mFeed.count; i++) estan[mFeed.get(i).fid] = true
            for (i = f.length - 1; i >= 0; i--) {
                if (f[i].id <= _ultimoFeed) continue
                for (k = 0, lugar = 0; k < i; k++) if (estan[f[k].id]) lugar++
                mFeed.insert(lugar, { "fid": f[i].id, "icono": f[i].icono, "texto": f[i].texto, "hora": f[i].hora })
                estan[f[i].id] = true
                tope = Math.max(tope, f[i].id)
            }
            _ultimoFeed = tope
            estan = {}
            for (i = 0; i < f.length; i++) estan[f[i].id] = true
            for (k = mFeed.count - 1; k >= 0; k--) if (k > 6 || !estan[mFeed.get(k).fid]) mFeed.remove(k)      // (lo que ya acabó)
            // (23-dic, mejora 2850) lo que avanza («El juez repasó 45 cuadros») cambia en su renglón, sin entrar otra vez
            for (i = 0; i < f.length; i++) for (k = 0; k < mFeed.count; k++)
                if (mFeed.get(k).fid === f[i].id && mFeed.get(k).texto !== f[i].texto) { mFeed.setProperty(k, "texto", f[i].texto); mFeed.setProperty(k, "icono", f[i].icono) }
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
                iaNombre = ev.ia.archivo
                mMuro.set(s, { "ia": true, "marca": mMuro.get(s).marca + 1, "dice": ev.ia.texto || "",
                               "prota": mMuro.get(s).prota || /festejad/i.test(ev.ia.texto || "") })
                // (8-dic) al empezar el pase de principio a fin, lo que quedaba en fila de los pases de antes (más
                // pobres: solo una frase) se suelta: se ve lo que la IA mira AHORA
                if (ev.ia.fin) _colaA = _colaA.filter(function (x) { return !(x.modo === "ia" && !(x.j && x.j.fin)) })
                _pedir("ia", ev.ia.archivo, "", ev.ia.texto, ev.ia.fin ? { "fin": ev.ia.fin } : null)
            }
        } else { _iaClave = ""; iaNombre = "" }
        // (7-dic) una foto con sus caras y la festejada en oro (caras.repaso)
        if (ev.caras) {
            if (ev.caras.id !== _carasId) {
                _carasId = ev.caras.id
                var sc = ponerEnMuro(ev.caras.archivo)
                if (ev.caras.p && ev.caras.p.length) mMuro.setProperty(sc, "prota", true)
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
        if (!cp) { if (capId !== -1) { capId = -1; caps = []; capVersion = ""; capK = -1; capF = 0; capPuestos = false; capRitmo = null } }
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
            var rt = cp.ritmo || null      // (mejora 2344) solo si cambia: la banda vuelve a entrar con otra canción
            if ((rt ? rt.n + "|" + rt.ng + "|" + rt.d : "") !== (capRitmo ? capRitmo.n + "|" + capRitmo.ng + "|" + capRitmo.d : "")) capRitmo = rt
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
                                           "tiempo": "", "pct": -1.0, "desde": 0.0, "resta": -1.0,
                                           "est": -1.0, "ancho": 0.0, "tramos": "" })
    onVersionesChanged: _sync(mVers, versiones, { "etq": "", "estado": "cola", "texto": "", "pct": 0.0, "detalle": "",
                                                  "hora": "", "ruta": false, "nombre": "", "corto": "" })

    // el paso que corre y su detalle («37 de 90», «62 %»)
    readonly property var pasoActivo: {
        for (var i = 0; i < pasos.length; i++) if (pasos[i].estado === "activo") return pasos[i]
        return null
    }
    // (23-dic, mejora 2820) «Analizar» lleva dentro la IA y el oído: la escena sigue a lo que hace (fase), no al paso
    readonly property string escena: final !== "" ? "final" : (pasoActivo ? pasoActivo.fase || pasoActivo.clave : "analizar")
    property string _pasoDicho: ""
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
        if (final !== "" || !pasoActivo || p2821) return ""  // (23-dic) lo de cada paso va en su barra, abajo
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
        for (var i = 0; i < versiones.length; i++) if (versiones[i].etq === etq && versiones[i].corto) return versiones[i].corto      // (23-dic, 2854)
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
        // (21-dic, VISTO en el registro: «Unable to assign [undefined] to QUrl») la fila que se va tiene index -1
        return fotos.length ? (fotos[((orden % fotos.length) + fotos.length) % fotos.length] || "") : ""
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
        mModo = ""; mNombre = ""; mFicha = ""; mTexto = ""; mVeredicto = ""; mMapa = ""; mCara = ""; mGemela = ""; mValor = -1; mFin = null; mId++
        marco.srcA = ""; marco.srcB = ""
        capId = -1; caps = []; capVersion = ""; capK = -1; capF = 0; capPuestos = false; capRitmo = null; _tomasDe = ({}); _etqCuadro = ""
        _verVista = ""; _logro = ""; _escenaVista = escena; _pasoDicho = pasoActivo ? pasoActivo.clave : ""
        pasosVistos = false; recienEntra = true; vePasos.restart(); finEntra.restart()
        fase = faseCalc
        _llenarMuro()
        raiz.opacity = 0; baja.y = quieto_ ? 0 : u(18)
        cabeza.opacity = 0; centro.opacity = 0; abajo.opacity = 0
        entra.restart()
        if (!quieto_) { if (!liviano) entra3d.restart(); primerGolpe.restart() }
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
    // (9-dic, propuesta 48) lo que logró el paso que acaba: va debajo del titular del paso nuevo
    property string _escenaVista: ""
    property string _logro: ""
    function logroDe(esc) {
        // (23-dic; VISTO en la boda 62: «17 tomas miradas por la IA», que eran las capturas de la intro, y «7 planos puestos»,
        // los del último de sus siete videos)
        if ((esc === "analizar" || esc === "ia") && _vistosN > 0) return _vistosN + (_vistosN === 1 ? " archivo visto" : " archivos vistos")
        if (esc === "armar") {
            var L = datosArmado && datosArmado.lineas ? datosArmado.lineas : {}, n = 0, v = 0
            for (var c in L) if (L[c] && L[c].clips) { n += L[c].clips.length; v++ }
            if (v > 1) return n + " planos en " + v + " videos"
            if (n > 0 || capas.planosTodos > 0) return (n || capas.planosTodos) + " planos puestos"
        }
        return ""
    }
    property int _vistosN: 0
    // ¿la escena de Armar va por ESE video? Mientras se hace el plan de uno, en ella sigue el de antes, ya armado (VISTO: la
    // tarjeta del vertical con las tomas del de 30 min)
    function esDe(etq) { var a = datosArmado && datosArmado.fase === "linea" ? String(datosArmado.actual || "") : ""; return a === "" || escena !== "armar" || a === etq }
    // (9-dic, propuesta 51) al empezar OTRO video la escena hace un rebobinado corto
    property real rebo: 1
    property string _verVista: ""
    NumberAnimation { id: reboA; target: raiz; property: "rebo"; from: 0; to: 1; duration: 400; easing.type: Easing.InOutSine }
    onCapVersionChanged: {
        if (vivo && !rindiendo && !liviano && _verVista !== "" && capVersion !== "" && capVersion !== _verVista) reboA.restart()
        if (capVersion !== "") _verVista = capVersion
    }
    NumberAnimation { id: patadaA; target: raiz; property: "patada"; from: 0.035; to: 0; duration: 620; easing.type: Easing.OutCubic }
    Timer { id: primerGolpe; interval: 520; onTriggered: raiz.golpe() }
    function golpe() {
        if (!vivo) return
        patadaA.restart()
        var n = function (x) { return (x < 10 ? "0" : "") + x }
        if (final === "ok" || final === "aviso") titular.decir("TERMINADO", "Listo")
        else if (final === "" && pasoActivo) titular.decir(numeroPaso > 0 ? n(numeroPaso) + "  /  " + n(cuantosPasos) : "", pasoActivo.nombre || "", _logro)
        _logro = ""
    }
    onEscenaChanged: {
        _logro = logroDe(_escenaVista); _escenaVista = escena
        if (turno === "micro" && !(mModo === "juicio" && escena === "armar")) _olear()
        var otro = final !== "" ? "final" : pasoActivo ? pasoActivo.clave : ""      // de los videos a la IA es el MISMO paso
        if (otro === _pasoDicho) return
        _pasoDicho = otro
        if (entradaMs > 0 && Date.now() - entradaMs > 900) Qt.callLater(golpe)
    }
    onVecesListoChanged: if (vivo && recienListo !== "" && final === "") titular.decir(escena === "render" ? "YA SALIÓ" : "LISTO", nombreVersion(recienListo))

    // ================================================================== ARRIBA: el paso, el % de todo y «Cancelar»
    Item {
        id: cabeza
        width: raiz.ancha ? raiz.u(440) : parent.width
        height: raiz.ancha ? abajo.y : raiz.u(150)

        Cruce {      // (9-dic, propuesta 3) cruza y el interletrado se abre un instante
            x: raiz.u(60); y: raiz.u(28); width: raiz.ancha ? parent.width - raiz.u(76) : parent.width / 2 - raiz.u(300)
            texto: (raiz.evento !== "" ? raiz.evento.toUpperCase() + "  ·  " : "") + (raiz.final === "error" ? "SE DETUVO" : raiz.final !== "" ? "TERMINADO" : "ARMANDO")
            tinta: raiz.gris; tam: raiz.u(15); espacio: raiz.u(3); abre: true; viaje: raiz.u(5)
        }
        Cruce {      // (9-dic, propuestas 1 y 12) el viejo SALE antes de que entre el nuevo; el rojo llega con fundido
            id: tituloPaso
            x: raiz.u(58); y: raiz.u(48)
            width: raiz.ancha ? parent.width - raiz.u(76) : parent.width / 2 - raiz.u(300)
            texto: raiz.tituloAhora
            ajusta: true; minimo: raiz.u(24); viaje: raiz.u(10); dura: 380
            tinta: raiz.final === "error" ? "#FF8A80" : raiz.blanco
            Behavior on tinta { enabled: raiz.vivo; ColorAnimation { duration: 300 } }
            tam: raiz.u(40); peso: Font.Bold
        }
        Cruce {      // (9-dic, propuesta 2) la frase vieja se apaga mientras entra la nueva
            id: lineaAhora
            x: raiz.u(60); y: raiz.u(104)
            width: raiz.ancha ? parent.width - raiz.u(76) : parent.width / 2 - raiz.u(300)
            texto: raiz.final === "error" ? "" : raiz.final !== "" ? raiz.finalTexto : raiz.ahora
            tinta: raiz.claro; tam: raiz.u(19); viaje: raiz.u(6); dura: 360; deGolpe: raiz.rindiendo
            ajusta: true; minimo: raiz.u(13)     // (23-dic) la frase larga se encoge: con «…» se perdía la cuenta
        }

        // ---- el % de todo, al centro
        property real visto: raiz.progreso
        // (22-dic, regla 23) mientras DaVinci renderiza el % cambia cada segundo: la barra, la frase y las cifras SALTAN
        // (animadas pedían 40 c/s y 17 % de procesador todo el render; una pintada por aviso basta)
        Behavior on visto { enabled: !raiz.rindiendo; NumberAnimation { duration: 700; easing.type: Easing.OutCubic } }
        Odo {        // (9-dic, propuesta 7) cada cifra sube en su columna
            x: raiz.ancha ? raiz.u(56) : Math.round((parent.width - width) / 2); y: raiz.u(raiz.ancha ? 150 : 14)
            texto: Math.round((raiz.final === "ok" || raiz.final === "aviso" ? 1 : cabeza.visto) * 100) + "%"
            tinta: raiz.blanco; tam: raiz.u(68); peso: Font.Bold
        }
        // (9-dic, propuestas 4-6) «Listo a las 21:05 · faltan 8 min · este paso ~3 min» por piezas: de la hora solo
        // giran las cifras que cambian y se tiñe 600 ms (oro si se adelanta, ámbar si se atrasa); «faltan N min» late
        // al bajar. Lo que no trae hora («Terminando…») va en una sola línea, como antes
        Item {
            id: lineaEta
            y: raiz.u(raiz.ancha ? 270 : 102); height: raiz.u(24)
            readonly property bool fin: raiz.final !== ""
            readonly property var hm: fin ? null : /<b>(\d{1,2}:\d{2})<\/b>/.exec(raiz.eta)
            readonly property var fm: fin ? null : /<span[^>]*>([^<]*)<\/span>/.exec(raiz.eta)
            readonly property bool piezas: hm !== null
            readonly property string hora: hm ? hm[1] : ""
            readonly property string falta: fm ? fm[1] : ""
            readonly property real ancho: piezas ? etaA.implicitWidth + etaH.width + etaB.implicitWidth : etaUna.width
            x: raiz.ancha ? raiz.u(60) : Math.round((parent.width - Math.min(ancho, raiz.u(600))) / 2); width: ancho
            property color tinteHora: raiz.blanco
            property string _horaAntes: ""
            function _min(h) { var p = h.split(":"); return parseInt(p[0]) * 60 + parseInt(p[1]) }
            onHoraChanged: {
                if (raiz.vivo && !raiz.rindiendo && hora !== "" && _horaAntes !== "") {
                    var d = _min(hora) - _min(_horaAntes)
                    if (d < -720) d += 1440; else if (d > 720) d -= 1440
                    if (d !== 0) { tinteHora = d < 0 ? raiz.oro : "#E8935A"; vuelveHora.restart() }
                }
                if (hora !== "") _horaAntes = hora
            }
            SequentialAnimation { id: vuelveHora
                PauseAnimation { duration: 260 }
                ColorAnimation { target: lineaEta; property: "tinteHora"; to: raiz.blanco; duration: 600 } }
            onFaltaChanged: if (raiz.vivo && !raiz.rindiendo && falta !== "") lateFalta.restart()
            property real late: 0
            SequentialAnimation { id: lateFalta
                NumberAnimation { target: lineaEta; property: "late"; to: 1; duration: 110; easing.type: Easing.OutCubic }
                NumberAnimation { target: lineaEta; property: "late"; to: 0; duration: 420; easing.type: Easing.OutCubic } }
            Text { id: etaUna; visible: !lineaEta.piezas
                width: Math.min(implicitWidth, raiz.u(raiz.ancha ? 372 : 560)); elide: Text.ElideRight
                // (23-dic: la hora y lo que tardó ya venían de Python y no se enseñaban: tres veces «terminado» en la misma esquina)
                text: raiz.final === "ok" || raiz.final === "aviso" ? (/^Terminado a las/.test(raiz.eta) ? raiz.eta : "Terminado") : raiz.final === "error" ? ""
                      : raiz.eta + (raiz.eta && raiz.faltaPaso ? "  ·  " : "") + raiz.faltaPaso
                textFormat: Text.RichText
                color: raiz.claro; font.family: raiz.familia; font.pixelSize: raiz.u(16) }
            Text { id: etaA; visible: lineaEta.piezas; text: "Listo a las "
                color: raiz.claro; font.family: raiz.familia; font.pixelSize: raiz.u(16) }
            Odo { id: etaH; visible: lineaEta.piezas; x: etaA.implicitWidth; y: Math.round((etaA.implicitHeight - height) / 2)
                texto: lineaEta.hora; tinta: lineaEta.tinteHora; tam: raiz.u(16); peso: Font.Bold; dura: 420 }
            Text { id: etaB; visible: lineaEta.piezas; x: etaA.implicitWidth + etaH.width
                // (23-dic) los espacios del principio se los come el texto con formato: salía «11:48· falta 1 h»
                text: "&nbsp;&nbsp;·&nbsp;&nbsp;<font color='" + raiz.tenue + "'>" + lineaEta.falta + "</font>" + (raiz.faltaPaso ? "  ·  " + raiz.faltaPaso : "")
                textFormat: Text.StyledText
                scale: 1 + 0.035 * lineaEta.late; transformOrigin: Item.Left
                color: raiz.claro; font.family: raiz.familia; font.pixelSize: raiz.u(16) }
        }
        Rectangle {
            id: carril
            x: raiz.ancha ? raiz.u(60) : Math.round((parent.width - width) / 2)
            y: raiz.u(raiz.ancha ? 250 : 132) - (height - raiz.u(3)) / 2
            // (9-dic, propuesta 8) al cruzar 25, 50 y 75 % el carril engorda un instante
            property real gordo: 0
            readonly property int cuarto: Math.floor(Math.min(0.999, cabeza.visto) * 4)
            onCuartoChanged: if (raiz.vivo && cuarto > 0 && raiz.final === "") pulsoCarril.restart()
            SequentialAnimation { id: pulsoCarril
                NumberAnimation { target: carril; property: "gordo"; to: 1; duration: 110; easing.type: Easing.OutCubic }
                NumberAnimation { target: carril; property: "gordo"; to: 0; duration: 260; easing.type: Easing.OutCubic } }
            // (9-dic, propuesta 10) más de 20 s sin avance: respira con el reloj de un segundo (se ve vivo sin fingir avance)
            property double ultimoAvance: Date.now()
            readonly property bool parado: raiz.final === "" && raiz.vivo && !raiz.rindiendo && raiz.ahoraMs - ultimoAvance > 20000
            width: raiz.u(320); height: raiz.u(3) + raiz.u(2) * gordo; radius: height / 2; color: "#1FFFFFFF"
            RectangularShadow { width: carrilLleno.width; height: parent.height; radius: height / 2; blur: raiz.u(10)
                color: raiz.fase === "cuadro" ? Qt.rgba(226 / 255, 176 / 255, 79 / 255, 0.6) : Qt.rgba(1, 1, 1, 0.45) }
            Rectangle {
                id: carrilLleno
                height: parent.height; radius: height / 2
                width: parent.width * (raiz.final === "ok" || raiz.final === "aviso" ? 1 : cabeza.visto)
                color: raiz.fase === "cuadro" ? raiz.oro : raiz.blanco
                Behavior on color { ColorAnimation { duration: 400 } }
                opacity: carril.parado ? (Math.floor(raiz.ahoraMs / 1000) % 2 ? 0.62 : 1) : 1
                Behavior on opacity { enabled: raiz.vivo; NumberAnimation { duration: 1000 } }
            }
            // (9-dic, propuesta 9) la punta brilla solo cuando el avance se acaba de mover
            Rectangle {
                id: puntaCarril
                property real brilla: 0
                x: carrilLleno.width - width / 2; y: (parent.height - height) / 2
                width: raiz.u(9); height: width; radius: width / 2; color: "#FFFFFF"
                opacity: brilla; visible: brilla > 0.01 && raiz.final === ""
                scale: 0.6 + 0.6 * brilla
                NumberAnimation { id: apagaPunta; target: puntaCarril; property: "brilla"; from: 1; to: 0; duration: 1100; easing.type: Easing.OutCubic }
            }
            Connections { target: raiz
                function onProgresoChanged() { carril.ultimoAvance = Date.now(); if (raiz.vivo && !raiz.rindiendo) apagaPunta.restart() } }
        }

        // ---- «Cancelar» (al terminar se va: abajo del cuadro quedan «Abrir carpeta» y «Volver al inicio»)
        Item {
            id: botonCancelar
            x: raiz.ancha ? raiz.u(58) : parent.width - width - raiz.u(56)
            y: raiz.u(raiz.ancha ? 322 : 40)
            width: textoCancelar.implicitWidth + raiz.u(48); height: raiz.u(44)
            visible: opacity > 0.01
            opacity: raiz.final !== "" ? 0 : raiz.cancelarActivo ? 1 : 0.55
            Behavior on opacity { NumberAnimation { duration: 220 } }
            scale: zonaC.pressed ? 0.96 : zonaC.containsMouse && raiz.cancelarActivo ? 1.03 : 1
            Behavior on scale { NumberAnimation { duration: zonaC.pressed ? 90 : 300; easing.type: zonaC.pressed || raiz.quieto_ ? Easing.OutQuad : Easing.OutBack; easing.overshoot: 2.2 } }
            Vidrio { anchors.fill: parent; radio: height / 2; tinteA: 0.07
                encima: zonaC.containsMouse && raiz.cancelarActivo; apretado: zonaC.pressed }
            // (9-dic, propuesta 11) al apretar, la pastilla se llena de rojo de izquierda a derecha y avisa a Python;
            // el rojo se va solo (Python pregunta antes de cancelar de verdad)
            Rectangle {
                id: llenaCancelar
                property real f: 0
                height: parent.height; radius: height / 2; color: raiz.rojo
                width: height + (parent.width - height) * f; opacity: 0.85 * Math.min(1, f * 4); visible: f > 0.01
                SequentialAnimation { id: confirmaCancelar
                    NumberAnimation { target: llenaCancelar; property: "f"; from: 0; to: 1; duration: 260; easing.type: Easing.OutCubic }
                    ScriptAction { script: raiz.cancelarClic() }
                    PauseAnimation { duration: 500 }
                    NumberAnimation { target: llenaCancelar; property: "f"; to: 0; duration: 380; easing.type: Easing.InCubic } }
            }
            Text { id: textoCancelar; anchors.centerIn: parent
                text: raiz.cancelarTexto
                color: "#F4F5F5"; font.family: raiz.familia; font.pixelSize: raiz.u(16); font.weight: Font.DemiBold }
            MouseArea { id: zonaC; anchors.fill: parent; hoverEnabled: true
                enabled: raiz.cancelarActivo && raiz.final === ""; cursorShape: Qt.PointingHandCursor
                onClicked: { if (!raiz.vivo) raiz.cancelarClic(); else if (!confirmaCancelar.running) confirmaCancelar.restart() } }
        }
    }

    // ================================================================== CENTRO: la escena y, a la derecha, los videos
    Item {
        id: centro
        x: raiz.ancha ? cabeza.width + raiz.u(4) : raiz.u(60); y: raiz.ancha ? raiz.u(18) : cabeza.height
        width: parent.width - x - raiz.u(56)
        height: abajo.y - y - raiz.u(8)

        // la luz de la toma que se mira: su miniatura muy chica, desenfocada UNA vez (solo se rehace al cambiar de
        // toma). La foto va metida hacia dentro y el desenfoque la deshace hacia los bordes: un resplandor sin
        // rectángulo ni costuras
        Item {
            id: ambi
            x: -raiz.u(30); y: -raiz.u(16); width: escenario.width + raiz.u(60); height: escenario.height + raiz.u(32)
            readonly property string url: raiz.luzNueva !== "" ? raiz.luzNueva : raiz.fase === "muro" ? (raiz.mNombre !== "" ? raiz.fotoDe(raiz.mNombre) : (raiz.fotos.length ? raiz.fotos[0] : ""))
                : raiz.fase === "caps" ? (raiz.caps.length ? raiz.fotoDe(raiz.caps[Math.max(0, Math.min(raiz.caps.length - 1, raiz.capK))].portada || "") : "")
                : marco.srcB
            property bool lado: false
            property string puesta: ""
            // (22-dic, regla 23) mientras DaVinci renderiza la toma cambia cada segundo: la luz se queda como estaba (cada
            // cruce de 700 ms eran 42 cuadros con dos capas desenfocadas) y vuelve a seguirla al salir de ese paso
            readonly property bool fija: raiz.rindiendo && puesta !== ""
            onFijaChanged: if (!fija) ambi.poner()
            onUrlChanged: ambi.poner()
            function poner() {                      // (5-dic) con su nombre: suelto daba «not an lvalue» al abrir
                if (ambi.url === "" || ambi.fija || ambi.url === ambi.puesta) return
                ambi.puesta = ambi.url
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

        // (9-dic, propuesta 50) la luz de fondo cambia de tono con la fase: fría al analizar, cálida al armar y
        // ninguna al renderizar (quieta: solo se mueve los 900 ms del cambio)
        RectangularShadow {
            x: raiz.u(170); y: raiz.u(130)
            width: Math.max(1, escenario.width - raiz.u(340)); height: Math.max(1, escenario.height - raiz.u(260))
            radius: raiz.u(140); blur: raiz.u(240); spread: 0
            color: raiz.final !== "" ? "#00000000" : raiz.escena === "analizar" || raiz.escena === "ia" ? "#1A4A86C8"
                 : raiz.escena === "armar" || raiz.escena === "revisar" ? "#1AE2B04F" : "#00000000"
            Behavior on color { enabled: raiz.vivo; ColorAnimation { duration: 900 } }
            visible: color.a > 0.004
        }

        Item {
            id: escenario
            width: raiz.alta ? parent.width : parent.width - raiz.u(334)
            height: raiz.alta ? parent.height - lado.altoFila : parent.height
            clip: true
            // (8-dic, mejora 88) si el trabajo se detiene con error, la escena tiembla una vez (6 px, 420 ms) antes
            // de la cruz; con «menos movimiento», nada
            transform: Translate { id: sacudeEscena; x: 0 }
            SequentialAnimation {
                id: temblor
                NumberAnimation { target: sacudeEscena; property: "x"; to: raiz.u(6); duration: 50; easing.type: Easing.OutQuad }
                NumberAnimation { target: sacudeEscena; property: "x"; to: -raiz.u(6); duration: 90; easing.type: Easing.InOutQuad }
                NumberAnimation { target: sacudeEscena; property: "x"; to: raiz.u(4); duration: 80; easing.type: Easing.InOutQuad }
                NumberAnimation { target: sacudeEscena; property: "x"; to: -raiz.u(2); duration: 80; easing.type: Easing.InOutQuad }
                NumberAnimation { target: sacudeEscena; property: "x"; to: 0; duration: 120; easing.type: Easing.OutCubic }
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
                    opacity: 1 - 0.32 * Math.sin(Math.PI * raiz.rebo)
                    transform: Translate { x: -46 * Math.sin(Math.PI * raiz.rebo) }

                    // ============================================ EL MURO y el microanálisis
                    Item {
                        id: capaMuro
                        anchors.fill: parent
                        readonly property bool vivo: raiz.vivo && !raiz.tapado      // (22-dic) debajo de una escena nueva, quieto
                        property real vis: raiz.fase === "muro" ? 1 : 0
                        Behavior on vis { NumberAnimation { duration: 680 } }       // (propuesta 43) lo que tarda el mazo
                        opacity: raiz.tapado ? 0 : 1
                        Behavior on opacity { NumberAnimation { duration: 420; easing.type: Easing.InOutCubic } }
                        visible: vis > 0 && opacity > 0.01

                        // ---- el muro: 8 x 4 teselas con las tomas reales (entra girando en 3D)
                        Item {
                            id: muro
                            anchors.fill: parent
                            opacity: 1 - 0.82 * raiz.microVis        // (7-dic) tenue detrás de la ficha, como en el ejemplo
                            readonly property int casillas: Math.min(32, mMuro.count + (raiz.eventos.analiza && raiz.eventos.analiza.total > mMuro.count ? 1 : 0))
                            property real y0: 137 + (4 - Math.max(1, Math.ceil(casillas / 8))) * 48
                            Behavior on y0 { enabled: capaMuro.vivo; NumberAnimation { duration: 700; easing.type: Easing.InOutCubic } }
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
                                // (9-dic, propuesta 14) la toma nueva nace donde estaba «+N» y la casilla se corre
                                Behavior on x { enabled: capaMuro.vivo; NumberAnimation { duration: 300; easing.type: Easing.OutCubic } }
                                color: "#121618"; border.color: "#2A3034"
                                opacity: raiz.fase === "muro" ? 1 : 0
                                Behavior on opacity { NumberAnimation { duration: 300 } }
                                Odo { anchors.centerIn: parent; texto: "+" + parent.resto; tinta: raiz.gris; tam: 26; peso: Font.DemiBold }
                            }
                            // (9-dic, propuesta 23) el hueco de la descartada: su motivo queda un momento donde estaba
                            Repeater {
                                model: mHuecos
                                Item {
                                    id: huecoT
                                    x: 17 + (model.slot % 8) * 140; y: muro.y0 + Math.floor(model.slot / 8) * 96; width: 132; height: 88
                                    opacity: 0
                                    readonly property int hid: model.hid
                                    Rectangle { anchors.fill: parent; radius: 6.5; color: "#14E0523F"; border.width: 1.5; border.color: "#66E0523F" }
                                    Text { anchors.centerIn: parent; width: parent.width - 14; horizontalAlignment: Text.AlignHCenter
                                        wrapMode: Text.WordWrap; maximumLineCount: 2; elide: Text.ElideRight
                                        text: model.motivo; color: "#FF8A7A"; font.family: raiz.familia; font.pixelSize: 12; font.weight: Font.DemiBold }
                                    SequentialAnimation {
                                        running: true
                                        NumberAnimation { target: huecoT; property: "opacity"; to: 1; duration: 180; easing.type: Easing.OutCubic }
                                        PauseAnimation { duration: 1000 }
                                        NumberAnimation { target: huecoT; property: "opacity"; to: 0; duration: 340; easing.type: Easing.InCubic }
                                        ScriptAction { script: raiz._quitaHueco(huecoT.hid) }
                                    }
                                }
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
                                        if (tiraV.length && capaMuro.vivo) llenaTira.restart()
                                    }
                                    // (9-dic, propuestas 16-22 y 26)
                                    property real tiraF: 1            // 17: la tira se llena de izquierda a derecha
                                    NumberAnimation { id: llenaTira; target: tes; property: "tiraF"; from: 0; to: 1; duration: 420; easing.type: Easing.OutCubic }
                                    property real selloIA: 1          // 16: la marca «IA» cae como sello en el momento
                                    onIaChanged: if (ia && !iaV && capaMuro.vivo && nombre !== "") { iaV = true; caeSello.restart() }
                                    NumberAnimation { id: caeSello; target: tes; property: "selloIA"; from: 1.5; to: 1; duration: 160; easing.type: Easing.OutCubic }
                                    readonly property bool prota: model.prota      // 22: sale la festejada
                                    property real puntoP: 1
                                    onProtaChanged: if (prota && capaMuro.vivo) saleP.restart()
                                    NumberAnimation { id: saleP; target: tes; property: "puntoP"; from: 0; to: 1; duration: 320; easing.type: Easing.OutBack; easing.overshoot: 2.4 }
                                    readonly property string mom: raiz.momentoDe(nombre)       // 20: su momento del día
                                    readonly property bool mirada: nombre !== "" && nombre === raiz.iaNombre     // 19
                                    function _avisaMarco() { if (mirada) { marcoIA.px = gx; marcoIA.py = gy; marcoIA.hay = true } }
                                    onMiradaChanged: _avisaMarco()
                                    onGxChanged: _avisaMarco()
                                    onGyChanged: _avisaMarco()
                                    readonly property bool encima: raiz.sobreTesela === i       // 26: bajo el ratón
                                    property real alza: encima ? 1 : 0
                                    Behavior on alza { enabled: capaMuro.vivo; NumberAnimation { duration: 180; easing.type: Easing.OutCubic } }
                                    onEncimaChanged: if (encima) { pista.px = gx; pista.py = gy; pista.t1 = nombre || ""; pista.t2 = model.dice || ""
                                                                   pista.t3 = motivoV !== "" ? "fuera: " + motivoV : nitV >= 0 ? "nitidez " + nitV + " %" : "" }
                                    property real giro: 0
                                    property real destello: 0
                                    property real pastilla: 1
                                    property real cae: 0
                                    property real entro: raiz.quieto_ ? 1 : 0
                                    Component.onCompleted: { url = urlViva; _avisaMarco(); if (!raiz.quieto_) nace.start() }
                                    SequentialAnimation { id: nace
                                        PauseAnimation { duration: Math.max(0, 50 * ((tes.i % 8) + Math.floor(tes.i / 8))) }
                                        NumberAnimation { target: tes; property: "entro"; to: 1; duration: 500; easing.type: Easing.OutCubic } }
                                    onNombreChanged: {
                                        // (9-dic) solo cambió de nombre (el análisis renombró el archivo): es la misma toma
                                        if (raiz._renombrando) { var un = raiz.fotoDe(nombre); if (un !== "") url = un; return }
                                        revela.stop(); caida.stop(); cae = 0
                                        nitV = -1; juicioV = ""; iaV = false; marcaVista = 0; motivoV = ""; tiraV = []
                                        url = raiz.fotoDe(nombre)
                                        if (nombre !== "" && capaMuro.vivo) vuelta.restart()
                                    }
                                    NumberAnimation { id: vuelta; target: tes; property: "giro"; from: 90; to: 0; duration: 380; easing.type: Easing.OutBack }
                                    Connections {
                                        target: raiz
                                        function onOlaSerieChanged() {
                                            if (tes.marca === tes.marcaVista || tes.nombre === "") return
                                            if (!capaMuro.vivo) { tes.revelar(); if (tes.juicioV === "fuera") raiz._vaciar(tes.i); return }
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
                                        ScriptAction { script: raiz._hueco(tes.i, tes.motivoV) }
                                        NumberAnimation { target: tes; property: "cae"; from: 0; to: 1; duration: raiz.quieto_ ? 1 : 720; easing.type: Easing.InQuad }
                                        ScriptAction { script: raiz._vaciar(tes.i) } }
                                    // del muro al mazo cuando llegan los capítulos
                                    property real alMazo: raiz.fase === "muro" ? 0 : 1
                                    Behavior on alMazo { SequentialAnimation {
                                        PauseAnimation { duration: Math.max(0, 7 * tes.i) }
                                        NumberAnimation { duration: 380; easing.type: Easing.InOutCubic } } }
                                    readonly property real gx: 17 + (i % 8) * 140
                                    readonly property real gy: muro.y0 + Math.floor(i / 8) * 96
                                    // (9-dic, propuesta 21) al ordenarse el día viajan a su sitio nuevo; el resto del tiempo, directo
                                    property real gxA: gx
                                    property real gyA: gy
                                    Behavior on gxA { enabled: raiz.barajando; NumberAnimation { duration: 620; easing.type: Easing.InOutCubic } }
                                    Behavior on gyA { enabled: raiz.barajando; NumberAnimation { duration: 620; easing.type: Easing.InOutCubic } }
                                    x: raiz.mix(gxA, 575 - 44 + (i - 15) * 12, alMazo)
                                    y: raiz.mix(gyA, 582 - (i % 3) * 5, alMazo) + 760 * cae * cae - 3 * alza
                                    width: raiz.mix(132, 88, alMazo); height: raiz.mix(88, 59, alMazo)
                                    rotation: (raiz.ruido(i) > 0.5 ? 55 : -55) * cae + (raiz.ruido(i + 40) - 0.5) * 22 * alMazo
                                    opacity: entro * (1 - cae) * (1 - raiz.seg(alMazo, 0.7, 1))
                                    visible: nombre !== "" && opacity > 0.01
                                    z: cae > 0 ? 40 : pop > 0.01 || encima ? 20 : 1
                                    scale: (0.82 + 0.18 * entro) + 0.07 * pop + 0.05 * raiz.golpeMuro * (0.5 + 0.5 * Math.sin((i % 8) * 0.9 + Math.floor(i / 8) * 0.5 + raiz.eqT * 3))
                                    transform: Rotation { origin.x: tes.width / 2; origin.y: tes.height / 2; axis { x: 0; y: 1; z: 0 } angle: tes.giro }
                                    // (5-dic) esquinas curvas SIN máscara: la imagen va 2 px adentro y el marco opaco, de
                                    // 2,5 px y radio 6,5, tapa sus cuatro esquinas (vale mientras radio de adentro <= 2,4 x marco)
                                    Rectangle { anchors.fill: parent; anchors.margins: -5; radius: 11; color: "#000000"; opacity: 0.4 }
                                    Rectangle { anchors.fill: parent; radius: 6.5; color: "#121618" }
                                    Text { anchors.centerIn: parent; width: parent.width - 12; horizontalAlignment: Text.AlignHCenter; elide: Text.ElideMiddle
                                        visible: imgT.status !== Image.Ready
                                        text: tes.nombre; color: raiz.gris; font.family: raiz.familia; font.pixelSize: 11 }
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
                                        border.color: tes.juicioV === "fuera" ? raiz.rojo : tes.actual ? "#FFFFFF" : tes.juicioV === "sirve" ? "#A98743" : "#262C30"
                                        Behavior on border.color { enabled: capaMuro.vivo; ColorAnimation { duration: 200 } } }
                                    // (9-dic, propuesta 20) el filete de su momento del día (maquillaje, iglesia, fiesta)
                                    Rectangle {
                                        readonly property var tono: raiz.coloresMomento[tes.mom]
                                        x: 2; y: 2; width: 4; height: parent.height - 4; color: tono || "transparent"
                                        opacity: tono ? 1 - tes.alMazo : 0; visible: opacity > 0.01
                                        Behavior on opacity { enabled: capaMuro.vivo; NumberAnimation { duration: 420 } }
                                    }
                                    // (9-dic, propuesta 22) sale la festejada: su punto oro
                                    Rectangle {
                                        visible: tes.prota && tes.juicioV !== "fuera"; opacity: 1 - tes.alMazo
                                        x: 9; y: 8; width: 12; height: 12; radius: 6; color: raiz.oro; border.width: 2; border.color: "#101214"
                                        scale: tes.puntoP
                                    }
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
                                        Text { anchors.centerIn: parent; visible: tes.nitV >= 0; text: Math.round(tes.nitV * Math.min(1, tes.pastilla))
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
                                                x: parent.width * t.a; height: 3
                                                width: Math.min(Math.max(1.5, parent.width * t.n - 0.5), Math.max(0, parent.width * (tes.tiraF - t.a)))
                                                visible: width > 0.4
                                                color: t.c === "b" ? raiz.oro : raiz.rojo
                                            }
                                        }
                                    }
                                    // la IA ya la miró
                                    Rectangle {
                                        visible: tes.iaV && tes.juicioV !== "fuera"; opacity: 1 - tes.alMazo
                                        x: 8; y: parent.height - 26; width: 26; height: 18; radius: 9; color: "#E6F4F5F5"
                                        scale: tes.selloIA
                                        Text { anchors.centerIn: parent; text: qsTr("IA"); color: "#101214"; font.family: raiz.familia; font.pixelSize: 10; font.weight: Font.Bold }
                                    }
                                    MouseArea {
                                        anchors.fill: parent; hoverEnabled: true; acceptedButtons: Qt.NoButton
                                        enabled: raiz.fase === "muro" && raiz.microVis < 0.05 && tes.cae === 0 && tes.alMazo === 0
                                        onContainsMouseChanged: {
                                            if (containsMouse) raiz.sobreTesela = tes.i
                                            else if (raiz.sobreTesela === tes.i) raiz.sobreTesela = -1
                                        }
                                    }
                                }
                            }
                            // (9-dic, propuesta 19) la toma que la IA mira AHORA: un marco oro que viaja de tesela en tesela
                            Rectangle {
                                id: marcoIA
                                property real px: 17
                                property real py: muro.y0
                                property bool hay: false
                                readonly property bool ve: hay && raiz.iaNombre !== "" && raiz.escena === "ia" && raiz.fase === "muro"
                                onVeChanged: if (!ve && raiz.iaNombre === "") hay = false
                                Behavior on px { enabled: capaMuro.vivo && marcoIA.opacity > 0.05; NumberAnimation { duration: 280; easing.type: Easing.OutCubic } }
                                Behavior on py { enabled: capaMuro.vivo && marcoIA.opacity > 0.05; NumberAnimation { duration: 280; easing.type: Easing.OutCubic } }
                                x: px - 4; y: py - 4; width: 140; height: 96; radius: 10; z: 30
                                color: "transparent"; border.width: 2.5; border.color: raiz.oro
                                opacity: ve ? 0.6 + 0.4 * raiz.golpeMuro : 0
                                Behavior on opacity { enabled: capaMuro.vivo && !raiz.oyendo; NumberAnimation { duration: 220 } }
                                visible: opacity > 0.01
                            }
                            // (9-dic, propuesta 26) con el ratón encima: el archivo, lo que vio la IA y su medida
                            Rectangle {
                                id: pista
                                property real px: 0
                                property real py: 0
                                property string t1: ""
                                property string t2: ""
                                property string t3: ""
                                readonly property bool ve: raiz.sobreTesela >= 0 && raiz.fase === "muro" && raiz.microVis < 0.05
                                width: Math.min(330, Math.max(pistaA.implicitWidth, pistaB.implicitWidth, pistaC.implicitWidth) + 24)
                                height: 16 + pistaA.implicitHeight + (t2 !== "" ? pistaB.height + 3 : 0) + (t3 !== "" ? pistaC.implicitHeight + 3 : 0)
                                x: Math.max(8, Math.min(1150 - width - 8, px + 66 - width / 2))
                                y: py > muro.y0 + 40 ? py - height - 8 : py + 96
                                z: 60; radius: 9; color: "#F21A1E21"; border.width: 1; border.color: "#33FFFFFF"
                                opacity: ve ? 1 : 0
                                Behavior on opacity { enabled: capaMuro.vivo; NumberAnimation { duration: 150; easing.type: Easing.OutCubic } }
                                visible: opacity > 0.01
                                transform: Translate { y: 5 * (1 - pista.opacity) }
                                Text { id: pistaA; x: 12; y: 8; width: Math.min(implicitWidth, 306); elide: Text.ElideMiddle; text: pista.t1
                                    color: raiz.blanco; font.family: raiz.familia; font.pixelSize: 13; font.weight: Font.DemiBold }
                                Text { id: pistaB; x: 12; y: pistaA.y + pistaA.implicitHeight + 3; width: Math.min(implicitWidth, 306); visible: pista.t2 !== ""
                                    wrapMode: Text.WordWrap; maximumLineCount: 2; elide: Text.ElideRight; text: pista.t2
                                    color: raiz.claro; font.family: raiz.familia; font.pixelSize: 12 }
                                Text { id: pistaC; x: 12; y: parent.height - 8 - implicitHeight; visible: pista.t3 !== ""; text: pista.t3
                                    color: /^fuera/.test(pista.t3) ? "#FF8A7A" : raiz.oro; font.family: raiz.familia; font.pixelSize: 12 }
                            }
                        }

                        // ---- (17-dic, mejora 2343, la persona: «agrega más micro animaciones por procesos y análisis»)
                        //      TU DÍA: al ordenar el material por momentos (analizar_material._resumen_log), arriba del
                        //      muro nace la línea del día: cada momento con su hora, su barra (a lo ancho, según cuántos
                        //      archivos tiene) que crece uno tras otro y sus fotos y videos contando. Antes estos datos
                        //      llegaban a la página (eventos.momentos) y no se dibujaban
                        Item {
                            id: dia
                            x: 85; y: 16; width: 980; height: 80; z: 30
                            readonly property var mo: raiz.eventos.momentos || null
                            readonly property var lista: {
                                var r = [], orden = ["MAQUILLAJE", "IGLESIA", "FIESTA"], tot = 0, i, m
                                if (!mo) return r
                                for (i = 0; i < orden.length; i++) {
                                    m = mo[orden[i]]
                                    if (m && (m.fotos + m.videos) > 0) { r.push({ "n": orden[i], "m": m }); tot += m.fotos + m.videos }
                                }
                                // el ancho de cada uno según sus archivos, sin bajar de 18 % (el nombre y la hora caben)
                                var resto = 1 - 0.18 * r.length, x = 0
                                for (i = 0; i < r.length; i++) {
                                    r[i].w = 0.18 + resto * (r[i].m.fotos + r[i].m.videos) / Math.max(1, tot)
                                    r[i].x = x; x += r[i].w
                                }
                                return r
                            }
                            readonly property string clave: mo ? JSON.stringify(mo) : ""
                            property real e: 0
                            onClaveChanged: {
                                if (clave === "") { creceD.stop(); e = 0 }
                                else if (capaMuro.vivo && !raiz.quieto_) creceD.restart()
                                else e = 1
                            }
                            NumberAnimation { id: creceD; target: dia; property: "e"; from: 0; to: 1; duration: 1600 }
                            visible: raiz.p2343 && lista.length > 0 && e > 0
                            opacity: raiz.oc(raiz.seg(e, 0, 0.2)) * (1 - 0.55 * raiz.microVis)
                            Text { text: "TU DÍA"; color: raiz.oro; font.family: raiz.familia; font.pixelSize: 12
                                font.weight: Font.DemiBold; font.letterSpacing: 3 }
                            Repeater {
                                model: dia.lista.length
                                Item {
                                    readonly property var it: dia.lista[index]
                                    readonly property real k: raiz.oc(raiz.seg(dia.e, 0.12 + 0.2 * index, 0.5 + 0.2 * index))
                                    readonly property color tinta: raiz.coloresMomento[it.n] || raiz.coloresCap[(index + 1) % 4]
                                    x: dia.width * it.x + (index > 0 ? 6 : 0); y: 22
                                    width: dia.width * it.w - (index > 0 ? 6 : 0); height: 56
                                    opacity: Math.min(1, k * 1.6)
                                    Text { width: parent.width; elide: Text.ElideRight
                                        text: it.n.charAt(0) + it.n.slice(1).toLowerCase() + (it.m.desde ? "   " + it.m.desde : "")
                                        color: raiz.blanco; font.family: raiz.familia; font.pixelSize: 14; font.weight: Font.DemiBold
                                        transform: Translate { y: 6 * (1 - k) } }
                                    Rectangle { y: 22; width: parent.width; height: 6; radius: 3; color: "#1A1E20" }
                                    Rectangle { y: 22; width: parent.width * k; height: 6; radius: 3; color: tinta }
                                    // el punto que corre por la barra mientras crece
                                    Rectangle { x: parent.width * k - 5; y: 20; width: 10; height: 10; radius: 5; color: raiz.blanco
                                        opacity: Math.sin(Math.PI * k) * 0.9; visible: opacity > 0.02 }
                                    Text { y: 34; width: parent.width; elide: Text.ElideRight
                                        text: {                     // solo lo que hay: sin fotos no dice «0 fotos»
                                            var q = []
                                            if (it.m.fotos > 0) q.push(Math.round(it.m.fotos * k) + (it.m.fotos === 1 ? " foto" : " fotos"))
                                            if (it.m.videos > 0) q.push(Math.round(it.m.videos * k) + (it.m.videos === 1 ? " video" : " videos"))
                                            if (it.m.hasta && it.m.hasta !== it.m.desde) q.push("hasta " + it.m.hasta)
                                            return q.join("  ·  ")
                                        }
                                        color: raiz.gris; font.family: raiz.familia; font.pixelSize: 12 }
                                }
                            }
                        }
                        // ---- MICROANÁLISIS: la toma de ahora en grande, con lo que se MIDIÓ de ella (980 x 420)
                        Item {
                            id: micro
                            x: 85; y: 110; width: 980; height: 420
                            opacity: raiz.microVis
                            visible: opacity > 0.01
                            // (9-dic, propuestas 52 y 53) nace de SU tesela del muro y al cerrarse se encoge hasta ella
                            transform: Scale {
                                origin.x: micro.casilla >= 0 ? 17 + (micro.casilla % 8) * 140 + 66 - micro.x : 490
                                origin.y: micro.casilla >= 0 ? muro.y0 + Math.floor(micro.casilla / 8) * 96 + 44 - micro.y : 210
                                xScale: raiz.mix(micro.casilla >= 0 ? 0.16 : 0.92, 1, raiz.oc(raiz.microVis)); yScale: xScale }
                            // (7-dic) también en el análisis: el repaso dice «fuera: motivo» con las reglas de las fotos
                            readonly property bool fuera: raiz.mVeredicto === "fuera" && (raiz.mModo === "juicio" || raiz.mModo === "analiza")
                            readonly property string url: raiz.fotoDe(raiz.mNombre)
                            readonly property var partes: raiz.mFicha !== "" ? raiz.mFicha.split(" · ") : []
                            // (7-dic) como en el ejemplo, tres renglones: tamaño (cuadros, duración) y cámara · la
                            // exposición de la foto · la hora y su momento
                            readonly property var datos: partes.filter(function (p) { return !/^n[ií]tida |^m[ií]n \d|^firme$|^tiembla |oscuros$|^no se pudo|^luz \d|^hora |^fuera: |^sirve: |^f\/|^1\/\d+$|^ISO |^\d+ mm$|^\d+(,\d+)? s$|^calidad \d|^(H\.26[45]|ProRes|AV1|VP9|MPEG-4|DNxHR)( \d+ bits)?$|^\d+ bits$|^\d+ Mbps$|^HLG$|^PQ$|^cámara lenta$|^grabada a \d+p$|^sin audio$/.test(p) })
                            readonly property string linea1: datos.map(function (p) { return p.replace(/^(\d+)x(\d+)$/, "$1 × $2") }).join("  ·  ")
                            readonly property string linea2: partes.filter(function (p) { return /^f\/|^1\/\d+$|^ISO |^\d+ mm$|^\d+(,\d+)? s$|^(H\.26[45]|ProRes|AV1|VP9|MPEG-4|DNxHR)( \d+ bits)?$|^\d+ bits$|^\d+ Mbps$|^HLG$|^PQ$|^cámara lenta$|^grabada a \d+p$|^sin audio$/.test(p) }).join("  ·  ")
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
                            // (8-dic) de principio a fin: 0-1, primero se leen los cuadros (hasta 0,55), después sale
                            // de dónde a dónde sirve, cómo es la toma, cuánto emociona y el veredicto
                            readonly property var fin: raiz.mModo === "ia" ? raiz.mFin : null
                            property real lee: 1
                            property real zoomC: 0            // (7-dic) caras: se acerca a la festejada
                            property real lento: 0            // (9-dic, propuesta 42) acercamiento muy lento mientras se lee
                            property string urlAntes: ""      // (propuesta 28) la toma de antes: sale por la izquierda
                            property string _urlVista: ""
                            property int casilla: -1          // (propuestas 52 y 53) la tesela de la toma que se mira
                            property real masF: 1             // (propuesta 54) «+N tomas limpias, directo al muro»
                            property int masN: 0
                            // (propuesta 32) «Ve: festejada, vestido, velo» sale en pastillas, una a una
                            readonly property var pastillas: raiz.mModo === "ia" && /^Ve: /.test(raiz.mTexto)
                                ? raiz.mTexto.substring(4).split(/,\s*/).filter(function (x) { return x.trim() !== "" }).slice(0, fin ? 6 : 12) : []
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
                                if (!capaMuro.vivo) { fx = bajo !== "" ? 1 : 0; return }
                                fxA.stop(); fxA.to = bajo !== "" ? 1 : 0; fxA.start()
                            }
                            NumberAnimation { id: fxA; target: micro; property: "fx"; duration: 150; easing.type: Easing.OutCubic }
                            function tipea(txt, a, b) { return txt.substring(0, Math.round(txt.length * raiz.seg(mide, a, b))) }
                            Connections { target: raiz; function onMIdChanged() { micro.cambiar() } }
                            function cambiar() {
                                var s = raiz._slotDe(raiz.mNombre)
                                casilla = s
                                urlAntes = (rompe > 0 || sello > 0 || raiz.microVis < 0.5) ? "" : _urlVista
                                _urlVista = url
                                nit = raiz.mFicha !== "" ? raiz.nitDe(raiz.mFicha) : (s >= 0 ? mMuro.get(s).nit : -1)
                                juicioA.stop(); relojA.stop(); fxA.stop(); rotura.stop(); analizaA.stop(); rompe = 0; sello = 0; fx = 0; fxLetra = ""
                                finA.stop(); lee = 1
                                var ts = juicio ? raiz.tramosDe(raiz.mMapa, raiz.mDur) : [], suma = {}, b = 0, ms = []
                                for (var k = 0; k < ts.length; k++) {
                                    if (ts[k].c === "b") b += ts[k].s
                                    else suma[ts[k].c] = (suma[ts[k].c] || 0) + ts[k].s
                                }
                                for (var q in suma) ms.push({ "c": q, "s": suma[q] })
                                ms.sort(function (x, y) { return y.s - x.s })
                                tramos = ts; motivos = ms; buenos = b
                                letra = fuera ? raiz.letraDe(raiz.mTexto) : ""
                                carasA.stop(); zoomC = 0; lentoA.stop(); lento = 0
                                if (!capaMuro.vivo) { llegada.stop(); micro.entra = 1; barrido = 1; mide = 1; aguja = 1; corte = 1; sello = fuera ? 1 : 0; zoomC = caras ? 1 : 0; return }
                                llegada.restart(); if (!raiz.liviano) lentoA.restart()
                                if (fin) { lee = 0; finA.restart() }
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
                            NumberAnimation { id: lentoA; target: micro; property: "lento"; from: 0; to: 1; duration: 5200; easing.type: Easing.OutSine }
                            NumberAnimation { id: masA; target: micro; property: "masF"; from: 0; to: 1; duration: 1200 }
                            Connections {
                                target: raiz
                                function onVivoChanged() { if (!capaMuro.vivo) { lentoA.stop(); masA.stop(); micro.masF = 1 } }
                                function onSaltadasIdChanged() { micro.masN = raiz.saltadas; if (capaMuro.vivo && raiz.turno === "micro") masA.restart() }
                            }
                            SequentialAnimation {
                                id: finA
                                PauseAnimation { duration: 320 }
                                NumberAnimation { target: micro; property: "lee"; from: 0; to: 1
                                    duration: raiz._colaA.length > 3 ? 1500 : 2300; easing.type: Easing.InOutSine }
                            }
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
                            // (9-dic, propuesta 28) entre toma y toma: la de antes sale por la izquierda (240 ms)
                            Item {
                                width: 600; height: 400; clip: true
                                visible: micro.entra < 1 && micro.urlAntes !== "" && micro.urlAntes !== micro.url
                                opacity: 0.8 * (1 - raiz.oc(micro.entra))
                                x: -74 * raiz.oc(micro.entra); scale: 1 - 0.05 * micro.entra
                                Image { anchors.fill: parent; source: parent.visible ? micro.urlAntes : ""; fillMode: Image.PreserveAspectCrop
                                    sourceSize: Qt.size(960, 640) }
                            }
                            // ================= la foto (600 x 400)
                            Item {
                                id: fotoM
                                width: 600; height: 400
                                // entra de frente: sube un poco, crece y aparece (antes giraba en 3D en cada toma)
                                opacity: 0.2 + 0.8 * micro.entra
                                scale: 0.955 + 0.045 * micro.entra
                                transform: Translate { x: micro.urlAntes !== "" ? 56 * (1 - micro.entra) : 0
                                                       y: micro.urlAntes !== "" ? 0 : 14 * (1 - micro.entra) }
                                RectangularShadow { anchors.fill: parent; anchors.margins: -10; radius: 24; blur: 46; spread: 0
                                    color: "#C8000000"; visible: micro.rompe === 0 }
                                Rectangle { anchors.fill: parent; radius: 14; color: "#101315"; visible: micro.rompe === 0 }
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
                                        // (9-dic, propuesta 41) vertical: se ve ENTERA en su marco (nunca sin cabeza); el
                                        // recorte de siempre queda detrás, apagado
                                        readonly property bool esVert: imgM.status === Image.Ready && imgM.implicitHeight > imgM.implicitWidth * 1.15
                                                                       && !micro.caras && !cara.hay && !micro.fuera
                                        property real vert: esVert ? 1 : 0
                                        Behavior on vert { enabled: capaMuro.vivo; NumberAnimation { duration: 400; easing.type: Easing.InOutCubic } }
                                        x: tiembla * k * 12 * Math.sin(micro.reloj * 330)
                                        y: tiembla * k * 8 * Math.sin(micro.reloj * 437 + 1) + (l === "P" ? 150 * k : l === "G" ? -70 * k : 0)
                                        rotation: l === "L" ? 13 * k : l === "P" ? -6 * k : 0
                                        scale: 1 + (l === "L" ? 0.24 * k : l === "G" ? 0.6 * k : l === "A" ? 0.05 * k * Math.sin(micro.reloj * 70) : tiembla * k * 0.06)
                                        transform: Scale { origin.x: cara.rx + cara.rw / 2; origin.y: cara.ry + cara.rh / 2; xScale: 1 + cara.acerca; yScale: 1 + cara.acerca }
                                        Image { id: imgM; anchors.fill: parent; source: micro.url; fillMode: Image.PreserveAspectCrop
                                            asynchronous: true; sourceSize: Qt.size(960, 640)
                                            // (9-dic, propuestas 27 y 42) se REVELA al cargar y se acerca muy despacio mientras se lee
                                            opacity: status === Image.Ready ? 1 : 0
                                            Behavior on opacity { enabled: capaMuro.vivo; NumberAnimation { duration: 180; easing.type: Easing.OutCubic } }
                                            scale: 1.0 + 0.03 * micro.mide + 0.02 * micro.lento }
                                        Rectangle { anchors.fill: parent; color: "#07090A"; opacity: 0.72 * vista.vert; visible: opacity > 0.01 }
                                        Image { anchors.fill: parent; source: vista.vert > 0 ? micro.url : ""; fillMode: Image.PreserveAspectFit
                                            asynchronous: true; sourceSize: Qt.size(640, 960); opacity: vista.vert; visible: opacity > 0.01
                                            scale: 1.0 + 0.02 * micro.lento }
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
                                    // (9-dic, propuesta 34) la rejilla se dibuja desde el centro en 200 ms
                                    Repeater { model: raiz.mModo === "analiza" ? 5 : 0
                                        Rectangle { x: (index + 1) * 100; width: 1; height: 400; color: "#22FFFFFF"
                                            scale: raiz.oc(raiz.seg(micro.mide, 0, 0.34)) } }
                                    Repeater { model: raiz.mModo === "analiza" ? 3 : 0
                                        Rectangle { y: (index + 1) * 100; height: 1; width: 600; color: "#22FFFFFF"
                                            scale: raiz.oc(raiz.seg(micro.mide, 0, 0.34)) } }
                                    // (9-dic, propuesta 35) cuatro escuadras de visor se cierran sobre la foto al empezar a mirarla
                                    Repeater {
                                        model: (raiz.mModo === "analiza" || raiz.mModo === "ia") && !micro.fuera ? 4 : 0
                                        Item {
                                            readonly property bool der: index % 2 === 1
                                            readonly property bool inf: index >= 2
                                            readonly property real k: raiz.oc(raiz.seg(micro.barrido, 0, 0.75))
                                            x: (der ? 580 : 20) + (der ? 1 : -1) * 28 * (1 - k)
                                            y: (inf ? 380 : 20) + (inf ? 1 : -1) * 28 * (1 - k)
                                            opacity: 0.7 * k
                                            Rectangle { x: parent.der ? -22 : 0; y: parent.inf ? -2 : 0; width: 22; height: 2; color: "#FFFFFF" }
                                            Rectangle { x: parent.der ? -2 : 0; y: parent.inf ? -22 : 0; width: 2; height: 22; color: "#FFFFFF" }
                                        }
                                    }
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
                                // (9-dic, la persona: «problemas visuales»: un cuadro negro sin nada) mientras llega la
                                // imagen de la toma: tres puntos que laten y su nombre (solo mientras se ve)
                                Item {
                                    id: esperaM
                                    anchors.fill: parent
                                    readonly property bool falta: imgM.status !== Image.Ready && micro.rompe === 0
                                    opacity: falta ? 1 : 0
                                    Behavior on opacity { enabled: capaMuro.vivo; NumberAnimation { duration: 200; easing.type: Easing.OutCubic } }
                                    visible: opacity > 0.01
                                    property real t: 0
                                    NumberAnimation on t { from: 0; to: 1; duration: 1200; loops: Animation.Infinite
                                        running: esperaM.visible && capaMuro.vivo && micro.visible }
                                    Repeater {
                                        model: 3
                                        Rectangle {
                                            readonly property real f: (esperaM.t + 1 - index * 0.16) % 1
                                            x: 300 - 26 + index * 22; y: 178; width: 8; height: 8; radius: 4; color: raiz.oro
                                            opacity: 0.25 + 0.75 * Math.max(0, 1 - Math.abs(f - 0.3) * 3.2)
                                        }
                                    }
                                    Text { x: 30; y: 206; width: 540; horizontalAlignment: Text.AlignHCenter; elide: Text.ElideMiddle
                                        text: raiz.mNombre; color: raiz.gris; font.family: raiz.familia; font.pixelSize: 17 }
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

                            // (9-dic, propuesta 54) con prisa, las tomas limpias van directo al muro: aquí se dice cuántas
                            Text {
                                x: 0; y: 416 - 8 * raiz.oc(raiz.seg(micro.masF, 0, 0.25)); width: 600; horizontalAlignment: Text.AlignRight
                                visible: micro.masF < 1 && micro.masN > 0
                                opacity: raiz.seg(micro.masF, 0, 0.15) * (1 - raiz.seg(micro.masF, 0.72, 1))
                                text: "+" + micro.masN + (micro.masN === 1 ? " toma limpia, directo al muro" : " tomas limpias, directo al muro")
                                color: raiz.oro; font.family: raiz.familia; font.pixelSize: 13; font.weight: Font.DemiBold
                            }
                            // (17-dic, mejora 2342, «sigue puliendo la interfaz») VISTO en las capturas: el muro tenue
                            // (18 %) quedaba justo detrás de las letras de la ficha y sus cifras («94») chocaban con la
                            // nitidez «94 %». Un velo redondo y suave solo detrás de la ficha (sin bordes: se funde con el
                            // muro de alrededor y no tapa la foto). Se pinta UNA vez; entra y sale con el microanálisis
                            Canvas {
                                visible: raiz.p2342
                                x: 596; y: -64; width: 540; height: 548
                                onPaint: {
                                    var c = getContext("2d"); c.reset(); c.save()
                                    c.translate(width / 2, height / 2); c.scale(1, height / width)
                                    var g = c.createRadialGradient(0, 0, 0, 0, 0, width / 2)
                                    g.addColorStop(0, "rgba(10,11,12,0.9)"); g.addColorStop(0.68, "rgba(10,11,12,0.8)")
                                    g.addColorStop(1, "rgba(10,11,12,0)")
                                    c.fillStyle = g; c.beginPath(); c.arc(0, 0, width / 2, 0, 2 * Math.PI); c.fill(); c.restore()
                                }
                            }
                            // ================= la ficha: lo que se midió
                            Item {
                                x: 634; width: 346; height: 400
                                opacity: micro.rompe > 0 ? 1 - micro.rompe : 1
                                // (9-dic, propuestas 29 y 30) el título cruza al cambiar de modo y el nombre, de toma a toma
                                Cruce {
                                    width: parent.width; dura: 240; viaje: 5
                                    texto: micro.fin && micro.fin.lento ? "LA IA REVISA  ·  CÁMARA LENTA" : micro.fin ? "LA IA MIRA  ·  DE PRINCIPIO A FIN" : raiz.mModo === "ia" ? "LA IA MIRA ESTA TOMA" : micro.caras ? "CARAS  ·  IA" : micro.fuera ? "MICROANÁLISIS  ·  DESCARTE"
                                          : micro.juicio && micro.cuenta ? "MICROANÁLISIS  ·  SE RECORTA" : "MICROANÁLISIS"
                                    tinta: micro.fuera ? raiz.rojo : raiz.oro
                                    tam: 13; espacio: 3; peso: Font.DemiBold
                                }
                                // el nombre ENTERO a la vista («…015 (CEREMONIA)»): la letra baja hasta que quepa
                                Cruce {
                                    y: 22; width: parent.width; dura: 170; viaje: 6
                                    texto: raiz.mNombre; tam: 24; peso: Font.Bold; ajusta: true; minimo: 15; corta: Text.ElideMiddle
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
                                    // (9-dic, propuesta 36) la barra llega con un rebote corto; el número no baila
                                    readonly property real vb: Math.min(100, Math.max(0, micro.nit) * raiz.ob(raiz.seg(micro.mide, 0.2, 1)))
                                    readonly property bool bajo: micro.fuera || (micro.minimo >= 0 && micro.nit >= 0 && micro.nit < micro.minimo)
                                    // (17-dic, mejora 2335) en un video lo medido es la calidad (nitidez, luz y firmeza), no solo la nitidez
                                    Text { text: /(?:^| · )calidad \d+ %/.test(raiz.mFicha) ? qsTr("Calidad") : qsTr("Nitidez"); color: raiz.gris; font.family: raiz.familia; font.pixelSize: 14 }
                                    Text { anchors.right: parent.right; text: Math.round(medidor.v) + " %"
                                        color: medidor.bajo ? raiz.rojo : raiz.blanco; font.family: raiz.familia; font.pixelSize: 20; font.weight: Font.Bold }
                                    Rectangle { y: 30; width: parent.width; height: 10; radius: 5; color: "#1A1E20" }
                                    RectangularShadow { x: 0; y: 30; width: lleno.width; height: 10; radius: 5; blur: 14; spread: 1
                                        color: medidor.bajo ? Qt.rgba(224 / 255, 82 / 255, 63 / 255, 0.55) : Qt.rgba(226 / 255, 176 / 255, 79 / 255, 0.55) }
                                    Rectangle { id: lleno; y: 30; width: parent.width * medidor.vb / 100; height: 10; radius: 5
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
                                    readonly property real vb: Math.min(100, Math.max(0, micro.luz) * raiz.ob(raiz.seg(micro.mide, 0.32, 1)))
                                    Text { text: qsTr("Luz"); color: raiz.gris; font.family: raiz.familia; font.pixelSize: 14 }
                                    Text { anchors.right: parent.right; text: Math.round(luzM.v) + " %"
                                        color: raiz.blanco; font.family: raiz.familia; font.pixelSize: 20; font.weight: Font.Bold }
                                    Rectangle { y: 30; width: parent.width; height: 10; radius: 5; color: "#1A1E20" }
                                    RectangularShadow { x: 0; y: 30; width: luzLleno.width; height: 10; radius: 5; blur: 14; spread: 1
                                        color: Qt.rgba(1, 1, 1, 0.30) }
                                    Rectangle { id: luzLleno; y: 30; width: parent.width * luzM.vb / 100; height: 10; radius: 5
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
                                // (9-dic, propuesta 32) «Ve: festejada, vestido, velo»: una pastilla por cosa, una a una, y la
                                // festejada (o los novios) en oro. Solo cambian escala y opacidad: el Flow no se re-acomoda
                                Flow {
                                    visible: micro.pastillas.length > 0; y: 66; width: parent.width; spacing: 8
                                    Repeater {
                                        model: micro.pastillas
                                        Rectangle {
                                            readonly property bool prota: /festejad|quincea|novi[ao]|bautizad|graduad|cumplea/i.test(modelData)
                                            readonly property real ve: raiz.ob(raiz.seg(micro.mide, 0.08 + 0.07 * index, 0.3 + 0.07 * index))
                                            height: micro.fin ? 30 : 34; radius: height / 2; width: pastT.implicitWidth + 26
                                            color: prota ? "#30E2B04F" : "#14FFFFFF"
                                            border.width: prota ? 1.5 : 1; border.color: prota ? raiz.oro : "#40FFFFFF"
                                            scale: ve; opacity: Math.min(1, ve)
                                            Text { id: pastT; anchors.centerIn: parent; text: modelData
                                                color: parent.prota ? raiz.oro : raiz.blanco
                                                font.family: raiz.familia; font.pixelSize: micro.fin ? 15 : 17; font.weight: Font.DemiBold }
                                        }
                                    }
                                }
                                // lo que la IA dice de la toma
                                Text {
                                    visible: raiz.mModo === "ia" && micro.pastillas.length === 0; y: 66; width: parent.width
                                    wrapMode: Text.WordWrap; maximumLineCount: micro.fin ? 4 : 9; elide: Text.ElideRight; lineHeight: 1.18
                                    text: micro.tipea(raiz.mTexto, 0.05, 1)
                                    color: raiz.blanco; font.family: raiz.familia; font.pixelSize: micro.fin ? 19 : 21; font.weight: Font.DemiBold
                                }
                                // ---- (8-dic) DE PRINCIPIO A FIN: lo que la IA grande vio cuadro por cuadro, de dónde a
                                //      dónde sirve la toma, cómo es (fase · plano · cámara), cuánto emociona y su veredicto.
                                //      Nada se re-acomoda mientras anima: posiciones fijas, solo escala y opacidad
                                Item {
                                    id: finV
                                    visible: micro.fin !== null
                                    y: 172; width: parent.width; height: 204
                                    readonly property var f: micro.fin || ({ "c": [], "d": 0, "a": 0, "b": 0, "e": 0, "v": "", "p": "", "k": "", "f": "" })
                                    readonly property int n: f.c.length
                                    readonly property real dur: Math.max(0.1, f.d, n > 0 ? f.c[n - 1].t : 0)
                                    readonly property real lectura: raiz.seg(micro.lee, 0, 0.55)
                                    readonly property int bajo: n > 0 ? Math.min(n - 1, Math.floor(lectura * n)) : -1
                                    // (17-dic, mejora 2343) la revisión de la cámara lenta usa esta misma tira: los puntos rojos
                                    // son lo sucio (de espaldas, algo delante, borrosa), el oro el tramo limpio más largo
                                    readonly property bool lento: !!f.lento
                                    readonly property bool mala: f.v === "mala" || (lento && (f.l || 0) < 2)
                                    readonly property bool recorta: !mala && f.b > f.a && (f.v === "recortar" || f.a > 0.3 || f.b < dur - 0.3)
                                    readonly property string como: [f.f, f.p, f.k !== "" ? "cámara " + f.k : ""].filter(function (x) { return x !== "" }).join("  ·  ")
                                    // la tira de la toma: lo que sirve en oro y un punto por cada cuadro que la IA miró
                                    Rectangle { y: 15; width: parent.width; height: 4; radius: 2; color: "#1A1E20" }
                                    Rectangle { y: 14; height: 6; radius: 3; color: raiz.oro; opacity: 0.55
                                        visible: finV.f.b > finV.f.a && !finV.mala
                                        x: parent.width * Math.min(1, finV.f.a / finV.dur)
                                        width: parent.width * Math.min(1, (finV.f.b - finV.f.a) / finV.dur)
                                        transform: Scale { xScale: raiz.oc(raiz.seg(micro.lee, 0.55, 0.85)) } }
                                    // (9-dic, propuesta 39) dos corchetes se cierran sobre el tramo que sirve
                                    Repeater {
                                        model: finV.f.b > finV.f.a && !finV.mala ? 2 : 0
                                        Item {
                                            readonly property real k: raiz.oc(raiz.seg(micro.lee, 0.58, 0.88))
                                            x: finV.width * Math.min(1, (index === 0 ? finV.f.a : finV.f.b) / finV.dur) + (index === 0 ? -1 : 1) * 16 * (1 - k)
                                            y: 7; opacity: k
                                            Rectangle { x: index === 0 ? -2 : 0; width: 2; height: 20; color: raiz.oro }
                                            Rectangle { x: index === 0 ? -2 : -5; width: 7; height: 2; color: raiz.oro }
                                            Rectangle { x: index === 0 ? -2 : -5; y: 18; width: 7; height: 2; color: raiz.oro }
                                        }
                                    }
                                    Repeater {
                                        model: finV.n
                                        Rectangle {
                                            readonly property var c: finV.f.c[index] || ({ "t": 0, "e": "bien" })
                                            readonly property real ve: raiz.ob(raiz.seg(finV.lectura, index / finV.n, index / finV.n + 0.16))
                                            x: (finV.width - 12) * Math.min(1, c.t / finV.dur); y: 11; width: 12; height: 12; radius: 6
                                            color: c.e === "bien" ? raiz.oro : raiz.rojo
                                            border.width: 2; border.color: "#0F1113"
                                            scale: ve; opacity: Math.min(1, ve)
                                        }
                                    }
                                    // la cabeza que lee
                                    Rectangle { width: 2; height: 30; y: 2; color: raiz.blanco
                                        opacity: 1 - raiz.seg(micro.lee, 0.55, 0.68)
                                        transform: Translate { x: (finV.width - 2) * finV.lectura } }
                                    // lo que ve en ese cuadro; al terminar, de dónde a dónde sirve
                                    Text { y: 38; width: parent.width; elide: Text.ElideRight
                                        readonly property var c: finV.bajo >= 0 ? finV.f.c[finV.bajo] : null
                                        readonly property bool leyendo: micro.lee < 0.6
                                        text: leyendo ? (c ? "cuadro " + (finV.bajo + 1) + " de " + finV.n + "  ·  " + (raiz.estadoCuadro[c.e] || c.e) : "")
                                              : finV.lento ? (finV.mala ? "muy poco limpio para ir en lento"
                                                              : "lo más largo limpio: de " + raiz.seg1(finV.f.a) + " a " + raiz.seg1(finV.f.b))
                                              : finV.mala ? "ningún pedazo sirve"
                                              : finV.f.b > finV.f.a ? "sirve de " + raiz.seg1(finV.f.a) + " a " + raiz.seg1(finV.f.b) : ""
                                        color: (leyendo && c && c.e !== "bien") || (!leyendo && finV.mala) ? raiz.rojo : raiz.claro
                                        font.family: raiz.familia; font.pixelSize: 15 }
                                    // cómo es la toma
                                    // (mejora 2343) en la cámara lenta: los segundos limpios cuentan hasta su cifra
                                    Text { y: 72; width: parent.width; elide: Text.ElideRight
                                        readonly property real k: raiz.oc(raiz.seg(micro.lee, 0.62, 0.9))
                                        text: !finV.lento ? finV.como : raiz.seg1((finV.f.l || 0) * k) + " limpios de " + raiz.seg1(finV.dur)
                                            + ((finV.f.m || 0) > 0 ? "  ·  " + Math.round(finV.f.m * k) + (finV.f.m === 1 ? " cuadro sucio" : " cuadros sucios") : "")
                                        readonly property real ve: raiz.oc(raiz.seg(micro.lee, 0.62, 0.78))
                                        opacity: ve; transform: Translate { x: 22 * (1 - raiz.oc(raiz.seg(micro.lee, 0.62, 0.78))) }
                                        color: raiz.blanco; font.family: raiz.familia; font.pixelSize: 15; font.weight: Font.DemiBold }
                                    // cuánto emociona (1-5)
                                    Item { y: 106; width: parent.width; height: 20; visible: finV.f.e > 0
                                        opacity: raiz.oc(raiz.seg(micro.lee, 0.68, 0.8))
                                        Text { text: "emoción"; color: raiz.gris; font.family: raiz.familia; font.pixelSize: 13
                                            anchors.verticalCenter: parent.verticalCenter }
                                        Repeater {
                                            model: 5
                                            Rectangle {
                                                readonly property bool lleno: index < finV.f.e
                                                x: 70 + index * 18; y: 5; width: 10; height: 10; radius: 5
                                                color: lleno ? raiz.oro : "#2A3034"
                                                scale: lleno ? raiz.ob(raiz.seg(micro.lee, 0.7 + 0.035 * index, 0.82 + 0.035 * index)) : 1
                                            }
                                        }
                                        Text { x: 70 + 5 * 18 + 6; text: finV.f.e + " de 5"; color: raiz.claro
                                            font.family: raiz.familia; font.pixelSize: 13; anchors.verticalCenter: parent.verticalCenter }
                                    }
                                    // el veredicto de la IA
                                    Rectangle {
                                        y: 158; height: 44; radius: 22; width: Math.min(parent.width, finT.implicitWidth + 60)
                                        visible: finV.f.v !== "" || finV.lento
                                        color: finV.mala ? "#331A0A08" : "#14FFFFFF"
                                        border.width: 1.5; border.color: finV.mala ? raiz.rojo : finV.recorta ? raiz.oro : raiz.blanco
                                        opacity: raiz.seg(micro.lee, 0.82, 0.88)
                                        scale: raiz.ob(raiz.seg(micro.lee, 0.82, 1)); transformOrigin: Item.Left
                                        Image { x: 15; anchors.verticalCenter: parent.verticalCenter; width: 18; height: 18
                                            visible: finV.mala; source: "image://icono/x/E0523F/36" }
                                        Palomita { x: 15; anchors.verticalCenter: parent.verticalCenter; width: 18; height: 18
                                            visible: !finV.mala; t: raiz.seg(micro.lee, 0.86, 0.99) }
                                        Text { id: finT; x: 43; anchors.verticalCenter: parent.verticalCenter
                                            width: Math.min(implicitWidth, 346 - 60); elide: Text.ElideRight
                                            text: finV.lento ? (finV.mala ? "no va en cámara lenta" : "va en cámara lenta  ·  " + raiz.seg1(finV.f.l || 0))
                                                  : finV.mala ? "mala  ·  no se usa"
                                                  : finV.recorta ? "se recorta  ·  " + raiz.seg1(finV.f.a).replace(" s", "") + " a " + raiz.seg1(finV.f.b)
                                                  : "buena  ·  entra entera"
                                            color: finV.mala ? raiz.rojo : raiz.blanco
                                            font.family: raiz.familia; font.pixelSize: 17; font.weight: Font.DemiBold }
                                    }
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
                                        visible: micro.fuera; source: "image://icono/x/E0523F/36" }
                                    // (9-dic, propuesta 37) «sirve» DIBUJA su check
                                    Palomita { x: 15; anchors.verticalCenter: parent.verticalCenter; width: 18; height: 18
                                        visible: !micro.fuera; t: raiz.seg(micro.mide, 0.45, 0.97) }
                                    Text { id: verT; x: 43; anchors.verticalCenter: parent.verticalCenter
                                        width: Math.min(implicitWidth, 346 - 60); elide: Text.ElideRight
                                        // con la tira a la vista, el detalle va en sus filas: aquí solo el veredicto
                                        text: raiz.mModo === "analiza" ? (micro.fuera ? "fuera  ·  " + raiz.mTexto : "sirve  ·  " + micro.sirveA)
                                              : (micro.fuera ? "fuera  ·  " : "sirve  ·  ") + (micro.tramos.length > 0 ? raiz.mTexto.replace(/\s*\(fuera:.*\)$/, "") : raiz.mTexto)
                                        color: micro.fuera ? raiz.rojo : raiz.blanco
                                        font.family: raiz.familia; font.pixelSize: 17; font.weight: Font.DemiBold }
                                }
                                // por cuál va, de cuántas (la cuenta real del paso)
                                Item {
                                    id: cuentaM
                                    y: 384; width: parent.width; height: 18
                                    readonly property var a: raiz.eventos.analiza || null
                                    readonly property var q: raiz.eventos.ia || null
                                    readonly property var j: raiz.eventos.juicio || null
                                    // (9-dic, propuesta 31) «toma n de N»: solo gira la cifra que cambia
                                    readonly property var c: raiz.mModo === "analiza" && a ? a : raiz.mModo === "ia" && q ? q : null
                                    Text { id: cuentaPre; visible: cuentaM.c !== null; text: raiz.mModo === "analiza" ? "archivo " : "toma "
                                        color: raiz.gris; font.family: raiz.familia; font.pixelSize: 13 }
                                    Odo { id: cuentaN; visible: cuentaM.c !== null; x: cuentaPre.implicitWidth
                                        texto: cuentaM.c ? String(cuentaM.c.n) : ""; tinta: raiz.claro; tam: 13 }
                                    Text { visible: cuentaM.c !== null; x: cuentaPre.implicitWidth + cuentaN.width
                                        text: cuentaM.c ? " de " + cuentaM.c.total : ""
                                        color: raiz.gris; font.family: raiz.familia; font.pixelSize: 13 }
                                    Text { visible: cuentaM.c === null; width: parent.width; elide: Text.ElideRight
                                        text: raiz.mModo === "juicio" && cuentaM.j ? (micro.esFoto && cuentaM.j.fotos ? "fotos:  " + cuentaM.j.fotos.sirven + " sirven  ·  " + cuentaM.j.fotos.fuera + " fuera"
                                                                              : "tomas:  " + cuentaM.j.sirve + " sirven  ·  " + cuentaM.j.fuera + " fuera") : ""
                                        color: raiz.gris; font.family: raiz.familia; font.pixelSize: 13 }
                                }
                            }
                        }
                    }

                    // ============================================ LOS CAPÍTULOS del video que se arma
                    Item {
                        id: capas
                        anchors.fill: parent
                        readonly property bool vivo: raiz.vivo && !raiz.tapado      // (22-dic) debajo de una escena nueva, quieto
                        opacity: raiz.fase === "muro" || raiz.tapado ? 0 : 1
                        Behavior on opacity { NumberAnimation { duration: 300; easing.type: Easing.InOutCubic } }
                        property real vis: raiz.fase === "caps" ? 1 : 0
                        Behavior on vis { NumberAnimation { duration: 600 } }
                        visible: vis > 0 && raiz.caps.length > 0 && opacity > 0.01
                        readonly property int nc: raiz.caps.length
                        readonly property real paso: 122          // de fila a fila, como en el ejemplo
                        readonly property real tilesX: 206
                        readonly property bool revisa: raiz.escena === "revisar"
                        // la fila que trabaja: la que DaVinci llena o la que se revisa. Caben 4: las demás se corren solas
                        readonly property int foco: nc === 0 ? 0
                            : revisa && raiz.pctActivo >= 0 ? Math.min(nc - 1, Math.floor(raiz.pctActivo * nc))
                            : raiz.capPuestos ? nc - 1 : Math.max(0, raiz.capK)
                        property real corre: Math.max(0, Math.min(nc - 4, foco - 2)) * paso
                        Behavior on corre { enabled: capas.vivo; NumberAnimation { duration: 700; easing.type: Easing.InOutCubic } }
                        function verY(y) { return (musica.hay ? raiz.seg(y, -6, 46) : raiz.seg(y, -50, 16)) * (1 - raiz.seg(y, 424, 474)) }
                        property real fund: raiz.fase === "cuadro" ? 1 : 0       // al renderizar todo se funde en el cuadro
                        Behavior on fund { NumberAnimation { duration: 600; easing.type: Easing.InOutCubic } }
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
                        function cayo(nombre, k) { pqNombre = nombre; pqCap = k; if (capas.vivo) pqA.restart() }
                        // (9-dic, propuestas 58 y 63) dónde cayó: sus vecinas se asientan y una línea la une a su tarjeta
                        property int caeFila: -1
                        property int caeJ: -1
                        property int caeId: 0
                        function cae(k, j) { caeFila = k; caeJ = j; caeId++ }
                        Connections { target: raiz; function onCapIdChanged() { capas.pqNombre = ""; capas.pqCap = -1; capas.filasListas = 0; capas.caeFila = -1; capas.caeJ = -1 } }
                        // (8-dic) las tomas de cada fila se crean de a una fila por cuadro: crear las de TODOS los capítulos en
                        // el mismo cuadro (hasta 54 teselas con su foto) era un tirón de ~160 ms al llegar la historia (MEDIDO
                        // con una plantilla de 6 capítulos); así el mazo «se reparte» en una décima de segundo
                        property int filasListas: 0
                        Timer { interval: 16; repeat: true; running: capas.visible && capas.filasListas < capas.nc
                            onTriggered: capas.filasListas++ }

                        Repeater {
                            model: raiz.tapado ? [] : raiz.caps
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
                                Behavior on nace { enabled: capas.vivo; NumberAnimation { duration: 620; easing.type: Easing.OutCubic } }
                                // un haz revisa la fila (Revisar): con el avance real del paso
                                readonly property bool revisada: capas.revisa && raiz.pctActivo >= (index + 1) / capas.nc - 0.001
                                property real haz: 1
                                property real visto: 0
                                onRevisadaChanged: {
                                    if (!revisada) { repaso.stop(); haz = 1; visto = 0; return }
                                    if (!capas.vivo) { haz = 1; visto = 1; return }
                                    repaso.restart()
                                }
                                // (9-dic, propuesta 57) capítulo completo: su check se dibuja y la fila se asienta 4 px
                                property real hechoF: est === "hecho" ? 1 : 0
                                Behavior on hechoF { enabled: capas.vivo; NumberAnimation { duration: 420; easing.type: Easing.OutCubic } }
                                SequentialAnimation { id: repaso
                                    NumberAnimation { target: fila; property: "haz"; from: 0; to: 1; duration: 550; easing.type: Easing.InOutCubic }
                                    ScriptAction { script: capas.chispa(38, fila.ys + 33) }
                                    NumberAnimation { target: fila; property: "visto"; from: 0; to: 1; duration: 350; easing.type: Easing.OutBack } }

                                Item {
                                    width: parent.width; height: parent.height
                                    opacity: fila.nace * fila.ver * (1 - capas.fund)
                                    visible: opacity > 0.01
                                    transform: Translate { y: 4 * Math.sin(Math.PI * fila.hechoF) }
                                    Rectangle { x: 36; y: 4; width: 4; height: 58; radius: 2; color: fila.tinte }
                                    Palomita { x: 8; y: 24; width: 17; height: 17; tinta: fila.tinte
                                        visible: fila.hechoF > 0.01 && fila.visto < 0.01; t: raiz.seg(fila.hechoF, 0.25, 1) }
                                    // (9-dic, propuesta 56) el título pasa de claro a blanco, con fundido, al completarse
                                    Text { x: 62; y: 6; width: capas.tilesX - 70 - (fila.c.vivo ? 18 : 0); elide: Text.ElideRight
                                        text: fila.c.t || ""
                                        color: fila.est === "hecho" ? raiz.blanco : raiz.claro
                                        Behavior on color { enabled: capas.vivo; ColorAnimation { duration: 420 } }
                                        font.family: raiz.familia; font.pixelSize: 16; font.weight: Font.DemiBold
                                        font.letterSpacing: 10 * (1 - fila.nace) }
                                    // (9-dic, propuesta 61) momento en vivo: un micrófono chico que late UNA vez al entrar
                                    Item {
                                        visible: !!fila.c.vivo; x: capas.tilesX - 22; y: 8; width: 12; height: 16
                                        scale: 1 + 0.5 * Math.sin(Math.PI * raiz.seg(fila.nace, 0.35, 1))
                                        Rectangle { x: 3; width: 6; height: 10; radius: 3; color: raiz.oro }
                                        Rectangle { x: 5.25; y: 11; width: 1.5; height: 3; color: raiz.oro }
                                        Rectangle { x: 2; y: 14; width: 8; height: 1.5; radius: 0.75; color: raiz.oro }
                                    }
                                    Text { x: 62; y: 30; width: capas.tilesX - 70; elide: Text.ElideRight
                                        text: (fila.c.h ? fila.c.h + "  ·  " : "") + (fila.c.a || "")
                                        color: fila.c.vivo ? raiz.oro : raiz.gris; font.family: raiz.familia; font.pixelSize: 13 }
                                    // (8-dic) lo que dice la historia de ese capítulo («aquí sube la canción», «3 que emocionan»)
                                    Text { x: 62; y: 47; width: capas.tilesX - 70; elide: Text.ElideRight
                                        visible: !!fila.c.ia && !!fila.c.b
                                        text: fila.c.b || ""
                                        color: raiz.oro; opacity: 0.85; font.family: raiz.familia; font.pixelSize: 11 }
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
                                // (9-dic, propuesta 66) Revisar ya no pasa un haz de luz por la fila (iba contra la regla de «nada
                                // de luces que cruzan»): cada plano recibe su check, uno tras otro, con el mismo avance real
                                // el visto
                                Rectangle {
                                    visible: fila.visto > 0.01; z: 31
                                    x: 25; y: 20; width: 26; height: 26; radius: 13; color: raiz.blanco
                                    scale: fila.visto; opacity: (1 - capas.fund) * fila.ver
                                    Image { anchors.centerIn: parent; width: 16; height: 16; source: "image://icono/check/101214/32" }
                                }

                                // las tomas reales del capítulo: del mazo a su sitio, en curva, girando, con estela y chispas
                                Repeater {
                                    model: fila.i < capas.filasListas ? fila.imgs : []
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
                                            if (!capas.vivo) { v = 1; return }
                                            va.restart()
                                        }
                                        SequentialAnimation { id: va
                                            ScriptAction { script: fila.vuelan++ }
                                            PauseAnimation { duration: 110 * tc.j }
                                            NumberAnimation { target: tc; property: "v"; from: 0; to: 1; duration: 720; easing.type: Easing.InOutCubic }
                                            ScriptAction { script: { fila.vuelan--; capas.chispa(tc.sx + 49, fila.ys + 32); capas.cayo(tc.nombre, fila.i); capas.cae(fila.i, tc.j) } } }
                                        // (9-dic, propuesta 58) la que aterriza al lado la empuja un poco: se asienta en 120 ms
                                        property real emp: 0
                                        NumberAnimation { id: empA; target: tc; property: "emp"; to: 0; duration: 120; easing.type: Easing.OutCubic }
                                        Connections {
                                            target: capas
                                            function onCaeIdChanged() {
                                                if (capas.caeFila !== fila.i || Math.abs(capas.caeJ - tc.j) !== 1 || tc.v < 1 || !capas.vivo) return
                                                empA.stop(); tc.emp = tc.j > capas.caeJ ? 5 : -5; empA.restart()
                                            }
                                        }
                                        function bx(f) { var q = 1 - f; return q * q * px0 + 2 * q * f * ((px0 + sx) / 2 + 170) + f * f * sx }
                                        function by(f) { var q = 1 - f; return q * q * py0 + 2 * q * f * (Math.min(py0, 0) - 200) }
                                        readonly property bool volando: v > 0 && v < 1
                                        width: raiz.mix(88, 98, v); height: raiz.mix(59, 65, v)
                                        x: raiz.mix(bx(v), 575 - width / 2, capas.fund) + emp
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
                                            text: tc.nombre; color: raiz.gris; font.family: raiz.familia; font.pixelSize: 10 }
                                        Image { id: imgC; anchors.fill: parent; anchors.margins: 1.5; source: tc.url; fillMode: Image.PreserveAspectCrop; asynchronous: true; sourceSize: Qt.size(196, 130) }
                                        Rectangle { anchors.fill: parent; radius: 5; color: "transparent"; border.width: 2
                                            border.color: tc.v >= 1 ? fila.tinte : "#4A5459" }
                                        // (8-dic) la IA grande le dio 4 o 5 de emoción: su marca, al caer en su sitio
                                        Rectangle {
                                            readonly property int emo: fila.c.em && fila.c.em[tc.nombre] ? Number(fila.c.em[tc.nombre]) : 0
                                            visible: emo >= 4 && tc.v > 0.85
                                            x: parent.width - 15; y: 5; width: 10; height: 10; radius: 5
                                            color: raiz.oro; border.width: 1.5; border.color: "#101214"
                                            scale: raiz.ob(raiz.seg(tc.v, 0.85, 1))
                                        }
                                        // (9-dic, propuesta 66) revisado: el check de ESTE plano, en cascada por la fila
                                        Rectangle {
                                            readonly property real k: raiz.seg(fila.haz, tc.j / Math.max(1, fila.imgs.length), tc.j / Math.max(1, fila.imgs.length) + 0.3)
                                            visible: fila.revisada && capas.fund < 0.01
                                            x: parent.width - 20; y: parent.height - 20; width: 16; height: 16; radius: 8
                                            color: "#E6101214"; border.width: 1; border.color: fila.tinte
                                            scale: raiz.ob(k); opacity: Math.min(1, 2 * k)
                                            Palomita { anchors.centerIn: parent; width: 9; height: 9; t: k }
                                        }
                                    }
                                }
                            }
                        }
                        Chispas { id: chA } Chispas { id: chB } Chispas { id: chC } Chispas { id: chD }

                        // (17-dic, mejora 2344, la persona: «sigue puliendo más») «LA MÚSICA»: la canción del video sobre sus
                        // capítulos, como una pista de audio: sus golpes y compases (la IA del ritmo, ritmo.py), la fuerza de
                        // cada parte, dónde empieza cada capítulo (oro si cae en un compás) y hasta dónde llenó DaVinci, con un
                        // golpe por plano puesto. Entra una vez por canción (1,5 s); nada corre solo
                        Item {
                            id: musica
                            readonly property var r: raiz.p2344 && !raiz.liviano ? raiz.capRitmo : null   // en modo liviano, sin adornos nuevos
                            // (22-dic, MEDIDO) tapada por la escena nueva no tiene nada: sus ~600 rayas se rehacían dos veces al llegar
                            // los capítulos de otro video (29 ms de ventana parada, sin verse)
                            readonly property bool hay: !raiz.tapado && !!r && (Number(r.d) || 0) > 0 && !!r.g && r.g.length > 0 && capas.nc > 0
                            onHayChanged: if (!hay) capa = 0
                            x: 62; y: 0; width: 830; height: 36; z: 35
                            opacity: hay ? 1 : 0
                            Behavior on opacity { NumberAnimation { duration: 300 } }
                            visible: opacity > 0.01
                            readonly property real ancho: 740
                            readonly property var inicios: {
                                var b = [], t = 0
                                for (var i = 0; i < capas.nc; i++) { b.push(t); t += Number(raiz.caps[i].seg) || 0 }
                                b.push(t)
                                return b
                            }
                            readonly property real total: Math.max(1, inicios[inicios.length - 1] || 0, r ? Number(r.d) || 0 : 0)
                            function xDe(t) { return Math.max(0, Math.min(1, t / total)) * ancho }
                            function mmss(t) { var s = Math.max(0, Math.round(t)); return Math.floor(s / 60) + ":" + (s % 60 < 10 ? "0" : "") + s % 60 }
                            // hasta dónde llenó DaVinci: los capítulos puestos y lo que va del que llena
                            readonly property real lleno: raiz.capPuestos ? inicios[capas.nc] || total
                                : raiz.capK < 0 ? 0 : (inicios[raiz.capK] || 0) + raiz.capF * (Number((raiz.caps[raiz.capK] || {}).seg) || 0)
                            // la fuerza de la canción en t (sus partes, 0-1); sin partes, media
                            function fuerza(t) {
                                var p = r && r.p ? r.p : []
                                for (var i = 0; i < p.length; i++) if (t >= p[i][0] && t < p[i][1]) return Math.max(0, Math.min(1, Number(p[i][2]) || 0))
                                return 0.5
                            }
                            function enCompas(t) {
                                var c = r && r.c ? r.c : []
                                for (var i = 0; i < c.length; i++) if (Math.abs(c[i] - t) < 0.15) return true
                                return false
                            }
                            readonly property var golpes: {
                                var g = hay ? r.g : [], o = []
                                for (var i = 0; i < g.length; i++) o.push({ "x": xDe(g[i]), "h": 3 + 8 * fuerza(g[i]) })
                                return o
                            }
                            readonly property var compases: { var c = hay && r.c ? r.c : [], o = []; for (var i = 0; i < c.length; i++) o.push(xDe(c[i])); return o }
                            property real e: 1
                            readonly property string clave: r ? r.n + "|" + r.ng + "|" + r.d : ""
                            onClaveChanged: { capa = 0; if (clave !== "") { if (capas.vivo && !raiz.quieto_) { e = 0; entraM.restart() } else e = 1 } }
                            // los golpes nacen DESPUÉS de las filas y de a una capa por cuadro (MEDIDO con medir_fluidez armado:
                            // ~430 rayas en el mismo cuadro que las filas subían «capítulos llegan» de 18 a 19,5 ms)
                            property int capa: 0
                            Timer { interval: 16; repeat: true; running: musica.hay && musica.capa < 2 && capas.filasListas >= capas.nc
                                onTriggered: musica.capa++ }
                            NumberAnimation { id: entraM; target: musica; property: "e"; from: 0; to: 1; duration: 1500 }
                            property real golpe: 0
                            NumberAnimation { id: golpeM; target: musica; property: "golpe"; from: 1; to: 0; duration: 460; easing.type: Easing.OutCubic }
                            Connections { target: capas; function onPuestosTodosChanged() { if (musica.hay && capas.vivo && !raiz.quieto_) golpeM.restart() } }

                            // la letra: «LA MÚSICA · canción» y, a la derecha, sus golpes por minuto y compases contando
                            Text {
                                id: tituloM
                                text: "LA MÚSICA"; color: raiz.oro; font.family: raiz.familia; font.pixelSize: 10; font.bold: true
                                font.letterSpacing: 2.2; opacity: raiz.oc(raiz.seg(musica.e, 0, 0.25))
                            }
                            Text {
                                x: tituloM.implicitWidth + 10; y: -1; width: musica.ancho - x - 190; elide: Text.ElideRight
                                text: musica.r ? musica.r.n + ((musica.r.k || 1) > 1 ? "  y " + (musica.r.k - 1) + " más" : "") : ""
                                color: raiz.claro; font.family: raiz.familia; font.pixelSize: 11; font.weight: Font.DemiBold
                                opacity: raiz.oc(raiz.seg(musica.e, 0.08, 0.35))
                                transform: Translate { x: -8 * (1 - raiz.oc(raiz.seg(musica.e, 0.08, 0.35))) }
                            }
                            Text {
                                readonly property real k: raiz.oc(raiz.seg(musica.e, 0.15, 0.75))
                                x: musica.ancho - implicitWidth; y: -1
                                text: !musica.r ? "" : ((musica.r.bpm || 0) > 0 ? Math.round(musica.r.bpm * k) + " por minuto  ·  " : "")
                                      + Math.round((musica.r.nc || 0) * k) + " compases"
                                color: raiz.gris; font.family: raiz.familia; font.pixelSize: 11
                                opacity: raiz.oc(raiz.seg(musica.e, 0.15, 0.4))
                            }
                            // la pista: las partes (su fuerza, muy tenue), los golpes en gris y, encima, lo ya lleno en oro
                            Item {
                                id: pistaM
                                y: 15; width: musica.ancho; height: 14
                                // se dibuja de izquierda a derecha al entrar
                                Item {
                                    width: musica.ancho * raiz.oc(raiz.seg(musica.e, 0.1, 0.8)); height: parent.height; clip: true
                                    Repeater {
                                        model: musica.capa >= 1 ? musica.golpes : []
                                        Rectangle { x: modelData.x; width: 1; height: modelData.h; y: (pistaM.height - height) / 2; color: raiz.gris; opacity: 0.38 }
                                    }
                                    Repeater {
                                        model: musica.capa >= 1 ? musica.compases : []
                                        Rectangle { x: modelData; width: 1; height: 14; y: 0; color: raiz.claro; opacity: 0.32 }
                                    }
                                }
                                Item {
                                    width: Math.min(musica.ancho * raiz.oc(raiz.seg(musica.e, 0.1, 0.8)), musica.xDe(musica.lleno)); height: parent.height; clip: true
                                    Behavior on width { enabled: capas.vivo && musica.e >= 1; NumberAnimation { duration: 320; easing.type: Easing.OutCubic } }
                                    Repeater {
                                        model: musica.capa >= 2 ? musica.golpes : []
                                        Rectangle { x: modelData.x; width: 1; height: modelData.h; y: (pistaM.height - height) / 2; color: raiz.oro; opacity: 0.85 }
                                    }
                                    Repeater {
                                        model: musica.capa >= 2 ? musica.compases : []
                                        Rectangle { x: modelData; width: 1; height: 14; y: 0; color: raiz.oro }
                                    }
                                }
                            }
                            // los capítulos sobre la canción: su barra de color crece uno tras otro; el que empieza en un compás
                            // lleva su rombo de oro, que se asienta en su sitio cuando DaVinci llega a él
                            Repeater {
                                model: raiz.tapado ? [] : raiz.caps
                                Item {
                                    readonly property real a: musica.inicios[index] || 0
                                    readonly property real b: musica.inicios[index + 1] || a
                                    readonly property real k: raiz.oc(raiz.seg(musica.e, 0.3 + 0.5 * index / Math.max(1, capas.nc), 0.5 + 0.5 * index / Math.max(1, capas.nc)))
                                    readonly property bool listo: raiz.capPuestos || index < raiz.capK
                                    readonly property bool compas: index > 0 && musica.enCompas(a)
                                    Rectangle {
                                        x: musica.xDe(parent.a) + 1; y: 33; height: 2; radius: 1
                                        width: Math.max(1, (musica.xDe(parent.b) - musica.xDe(parent.a) - 2) * parent.k)
                                        color: raiz.coloresCap[index % 4]
                                        opacity: parent.listo ? 0.9 : index === raiz.capK ? 0.65 : 0.25
                                        Behavior on opacity { NumberAnimation { duration: 300 } }
                                    }
                                    Rectangle {
                                        visible: parent.compas
                                        property real llega: parent.listo || index === raiz.capK ? 1 : 0
                                        Behavior on llega { enabled: capas.vivo; NumberAnimation { duration: 520; easing.type: Easing.OutBack } }
                                        x: musica.xDe(parent.a) - 3 + 7 * (1 - llega); y: 31; width: 6; height: 6
                                        rotation: 45; antialiasing: true
                                        color: raiz.oro
                                        opacity: parent.k * (0.45 + 0.55 * llega)
                                    }
                                }
                            }
                            // hasta dónde va: una raya fina y su punto, que late con cada plano que DaVinci pone
                            Item {
                                x: musica.xDe(musica.lleno); y: 12; width: 1; height: 24
                                Behavior on x { enabled: capas.vivo && musica.e >= 1; NumberAnimation { duration: 320; easing.type: Easing.OutCubic } }
                                opacity: raiz.oc(raiz.seg(musica.e, 0.75, 1)) * (raiz.capK >= 0 || raiz.capPuestos ? 1 : 0)
                                Rectangle { width: 1; height: parent.height; color: raiz.blanco; opacity: 0.7 }
                                Rectangle {
                                    x: -width / 2 + 0.5; y: 10 - height / 2 + 0.5; width: 8 + 14 * (1 - musica.golpe); height: width; radius: width / 2
                                    color: "transparent"; border.width: 1; border.color: raiz.oro; opacity: 0.6 * musica.golpe
                                }
                                Rectangle {
                                    x: -width / 2 + 0.5; y: 10 - height / 2 + 0.5; width: 6; height: 6; radius: 3; color: raiz.blanco
                                    scale: 1 + 0.6 * musica.golpe
                                }
                            }
                            Text {
                                x: musica.ancho + 12; y: 14
                                text: musica.mmss(musica.lleno) + " de " + musica.mmss(musica.total)
                                color: raiz.gris; font.family: raiz.familia; font.pixelSize: 11
                                opacity: raiz.oc(raiz.seg(musica.e, 0.6, 1))
                            }
                        }

                        // (9-dic, propuesta 55) «x de y planos»: gira solo la cifra que cambia, con su barrita fina
                        Item {
                            id: cuentaP
                            x: 912; y: 14; width: 200; height: 24; z: 40
                            opacity: capas.planosTodos > 0 && raiz.fase === "caps" ? 1 : 0
                            Behavior on opacity { NumberAnimation { duration: 300 } }
                            visible: opacity > 0.01
                            Text { id: cuentaPT; anchors.right: parent.right; text: " de " + capas.planosTodos + " planos"
                                color: raiz.gris; font.family: raiz.familia; font.pixelSize: 14 }
                            Odo { x: parent.width - cuentaPT.implicitWidth - width; texto: String(capas.puestosTodos)
                                tinta: raiz.blanco; tam: 14; peso: Font.DemiBold }
                            Rectangle { y: 21; width: parent.width; height: 2; radius: 1; color: "#1A1E20" }
                            Rectangle { y: 21; height: 2; radius: 1; color: raiz.oro
                                width: parent.width * (capas.planosTodos > 0 ? Math.min(1, capas.puestosTodos / capas.planosTodos) : 0)
                                Behavior on width { enabled: capas.vivo; NumberAnimation { duration: 320; easing.type: Easing.OutCubic } } }
                        }
                        // (9-dic, propuesta 63) una línea fina une la tarjeta «por qué va aquí» con SU toma
                        Rectangle {
                            id: hiloP
                            readonly property bool hay: porque.opacity > 0.5 && capas.caeFila === capas.pqCap && capas.caeJ >= 0
                            readonly property real x1: porque.x + 43
                            readonly property real y1: porque.y
                            readonly property real x2: capas.tilesX + capas.caeJ * 104 + 49
                            readonly property real y2: 46 + capas.caeFila * capas.paso - capas.corre + 67
                            visible: hay && y2 < y1 - 8 && y2 > 40; z: 39
                            x: x1; y: y1; height: 1; transformOrigin: Item.Left
                            width: Math.sqrt((x2 - x1) * (x2 - x1) + (y2 - y1) * (y2 - y1)) * raiz.oc(capas.pqCambio)
                            rotation: Math.atan2(y2 - y1, x2 - x1) * 180 / Math.PI
                            color: porque.tinte; opacity: 0.55; antialiasing: true
                        }
                        // ---- «por qué va aquí»: la toma que acaba de caer, su capítulo y la cuenta real de planos
                        Item {
                            id: porque
                            // (mejora 2342) 10 px más abajo: con el capítulo en la 4.ª fila quedaba pegada a sus tomas
                            x: 245; y: raiz.p2342 ? 496 : 486; width: 660; height: 58; z: 40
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
                            // (8-dic) con la IA grande: lo que vio en ESA toma («qué pasa») y cuánto emociona (1-5); las
                            // plantillas lo mandan en «ia» y «em» (pulido_ia.capitulos). Todo en su sitio: solo opacidad y escala
                            readonly property string vio: c && c.ia && c.ia[capas.pqNombre] ? String(c.ia[capas.pqNombre]) : ""
                            readonly property int emo: c && c.em && c.em[capas.pqNombre] ? Number(c.em[capas.pqNombre]) : 0
                            Text { x: 88; y: 8 + 6 * (1 - capas.pqCambio); width: porque.emo > 0 ? 452 : 560; elide: Text.ElideRight
                                opacity: 0.35 + 0.65 * capas.pqCambio
                                // (8-dic) primero el capítulo (los nombres nuevos de las tomas son largos: se corta el archivo, no la historia)
                                text: porque.vio !== ""
                                      ? "Capítulo " + (capas.pqCap + 1) + " · " + (porque.c ? porque.c.t : "")
                                        + (porque.c && porque.c.h ? "  ·  " + porque.c.h : "") + "   ←   " + capas.pqNombre
                                      : capas.pqNombre + (porque.c && porque.c.h ? "  ·  " + porque.c.h : "")
                                        + "  →  Capítulo " + (capas.pqCap + 1) + " · " + (porque.c ? porque.c.t : "")
                                color: raiz.blanco; font.family: raiz.familia; font.pixelSize: 15; font.weight: Font.DemiBold }
                            Row {
                                x: 552; y: 13; spacing: 5; visible: porque.emo > 0
                                Repeater {
                                    model: 5
                                    Rectangle {
                                        width: 9; height: 9; radius: 4.5
                                        readonly property bool on: index < porque.emo
                                        color: on ? raiz.oro : "#2A3034"
                                        scale: on ? raiz.ob(raiz.seg(capas.pqCambio, index * 0.12, index * 0.12 + 0.5)) : 1
                                    }
                                }
                                Text { text: porque.emo + " de 5"; color: raiz.gris; font.family: raiz.familia; font.pixelSize: 11
                                    anchors.verticalCenter: parent.verticalCenter; leftPadding: 3 }
                            }
                            Text { x: 88; y: 31; width: 560; elide: Text.ElideRight
                                opacity: 0.35 + 0.65 * capas.pqCambio
                                text: porque.vio !== ""
                                      ? capas.puestosTodos + " de " + capas.planosTodos + " planos  ·  la IA vio: " + porque.vio
                                      : "capítulo " + (capas.pqCap + 1) + " de " + capas.nc
                                        + (porque.c && porque.c.a ? "  ·  " + porque.c.a : "") + (porque.c && porque.c.b ? "  ·  " + porque.c.b : "")
                                        + "  ·  " + capas.puestosTodos + " de " + capas.planosTodos + " planos"
                                color: porque.vio !== "" ? raiz.claro : raiz.gris; font.family: raiz.familia; font.pixelSize: 13 }
                        }
                    }

                    // ============================================ LAS ESCENAS NUEVAS (22-dic), una por paso
                    EscenaNueva { id: escAnalisis; source: "AnalisisEscena.qml"
                        toca: raiz.enPagina && raiz.fase === "muro" && (raiz.escena === "analizar" || raiz.escena === "ia") && !raiz.juezAntes }
                    EscenaNueva { id: escArmar; source: "ArmadoArmar.qml"; toca: raiz.p2620 && raiz.enPagina && (raiz.escena === "armar" || raiz.juezAntes) }
                    EscenaNueva { id: escRevisar; source: "ArmadoRevisar.qml"; mejora: 2624; pronto: raiz.p2620 && raiz.enPagina && raiz.escena === "armar"; toca: raiz.p2620 && raiz.enPagina && raiz.escena === "revisar" }
                    EscenaNueva { id: escRender; source: "ArmadoRender.qml"; mejora: 2625; pronto: escRevisar.toca; toca: raiz.p2620 && raiz.enPagina && raiz.escena === "render" }
                    EscenaNueva { id: escMaster; source: "ArmadoMaster.qml"; mejora: 2626; pronto: escRender.toca; toca: raiz.p2620 && raiz.enPagina && raiz.escena === "master" }
                    EscenaNueva { id: escFinal; source: "ArmadoFinal.qml"; mejora: 2627; pronto: escMaster.toca
                        toca: raiz.p2620 && raiz.enPagina && (raiz.final === "ok" || raiz.final === "aviso") }

                    // ============================================ EL CUADRO: renderizar, masterizar y el final
                    Item {
                        id: capaCuadro
                        anchors.fill: parent
                        readonly property bool vivo: raiz.vivo && !raiz.tapado      // (22-dic) debajo de una escena nueva, quieto
                        readonly property bool activa: raiz.fase === "cuadro"
                        property real nace: activa ? 1 : 0
                        Behavior on nace { NumberAnimation { duration: 600; easing.type: Easing.OutBack } }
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
                            if (meta < visto || !capaCuadro.vivo) { sube.stop(); visto = meta }
                            else { sube.from = visto; sube.to = meta; sube.restart() }
                        }
                        NumberAnimation { id: sube; target: capaCuadro; property: "visto"; duration: 900; easing.type: Easing.OutCubic }
                        onVistoChanged: if (meta >= 0 && tomas.length) idx = Math.max(0, Math.min(tomas.length - 1, Math.floor(visto * tomas.length)))
                        readonly property string urlAhora: tomas.length ? tomas[Math.min(idx, tomas.length - 1)] : ""
                        onUrlAhoraChanged: marco.pasar(urlAhora)
                        // (9-dic, propuestas 74 y 80) lo que dura el video que se renderiza (por su nombre: «3 min») y si es vertical
                        readonly property string nombreV: raiz.versionRender ? String(raiz.versionRender.nombre || "") + " " + raiz.etqRender : ""
                        readonly property real durVideo: { var m = /(\d+)\s*min/i.exec(nombreV); return m ? parseInt(m[1]) * 60 : 0 }
                        readonly property bool esVertical: (raiz.versionRender !== null && raiz.versionRender.vertical === true) || /vertical|9:16/i.test(nombreV)
                        property real vertF: esVertical && raiz.final === "" ? 1 : 0
                        Behavior on vertF { enabled: capaCuadro.vivo; NumberAnimation { duration: 420; easing.type: Easing.InOutCubic } }
                        property string codigo: "00:00:00"
                        function ponerCodigo() {
                            var s = Math.floor(visto * durVideo), d = function (x) { return (x < 10 ? "0" : "") + x }
                            codigo = d(Math.floor(s / 3600)) + ":" + d(Math.floor(s / 60) % 60) + ":" + d(s % 60)
                        }
                        // (9-dic, propuesta 76) al quedar listo un video, su cuadro se encoge y vuela hacia su tarjeta
                        property real vuela: 1
                        property string vuelaUrl: ""
                        property int vuelaFila: 0
                        NumberAnimation { id: vuelaA; target: capaCuadro; property: "vuela"; from: 0; to: 1; duration: 640; easing.type: Easing.InCubic }
                        Connections {
                            target: raiz
                            function onVecesListoChanged() {
                                var ult = raiz.luzNueva !== "" ? raiz.luzNueva : marco.srcB
                                if (!raiz.vivo || raiz.quieto_ || !capaCuadro.activa || ult === "" || raiz.recienListo === "") return
                                var k = 0
                                for (var i = 0; i < raiz.versiones.length; i++) if (raiz.versiones[i].etq === raiz.recienListo) k = i
                                capaCuadro.vuelaFila = k; capaCuadro.vuelaUrl = ult; vuelaA.restart()
                            }
                        }

                        Item {              // (22-dic) la escena de siempre: se apaga debajo de la nueva
                        anchors.fill: parent
                        opacity: raiz.tapado ? 0 : 1
                        Behavior on opacity { NumberAnimation { duration: 420; easing.type: Easing.InOutCubic } }
                        visible: opacity > 0.01
                        // polvo de oro (solo mientras el cuadro se ve)
                        property real tic: 0
                        NumberAnimation on tic { running: capaCuadro.vivo && capaCuadro.activa && !raiz.rindiendo && (raiz.final === "" || raiz.ahoraMs - raiz.finalDesde < 20000); from: 0; to: 600; duration: 600000; loops: Animation.Infinite }
                        Repeater {
                            model: raiz.quieto_ || raiz.liviano ? 0 : 24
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
                                if (capaCuadro.vivo && srcA !== "") cruza.restart(); else mezcla = 1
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
                                    Image { anchors.fill: parent; source: index === 0 ? marco.srcA : marco.srcB
                                        fillMode: capaCuadro.esVertical ? Image.PreserveAspectFit : Image.PreserveAspectCrop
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
                                        running: capaCuadro.vivo && raiz.versionRender !== null && capaCuadro.activa
                                        onTriggered: { rec.encendido = !rec.encendido; capaCuadro.ponerCodigo() }
                                        onRunningChanged: rec.encendido = true } }
                                Text { id: recT; x: 22; color: raiz.blanco; font.family: raiz.familia; font.pixelSize: 15; font.letterSpacing: 2
                                    style: Text.Outline; styleColor: "#60000000"
                                    text: ((raiz.versionRender && raiz.versionRender.nombre) || raiz.nombreVersion(raiz.etqRender).toUpperCase())
                                          + "  ·  " }
                                // (9-dic, propuesta 69) el % del render: gira solo la cifra que cambia
                                Odo { id: recN; x: 22 + recT.implicitWidth; texto: String(Math.round(100 * capaCuadro.visto)); tam: 15; peso: Font.DemiBold }
                                Text { x: recN.x + recN.width + 2; text: "%"; color: raiz.blanco; font.family: raiz.familia; font.pixelSize: 15
                                    style: Text.Outline; styleColor: "#60000000" }
                                // (9-dic, propuesta 74) el código de tiempo de lo ya renderizado, a saltos con el REC
                                Text { x: 22; y: 22; visible: capaCuadro.durVideo > 0; text: capaCuadro.codigo
                                    color: "#D9FFFFFF"; font.family: "Consolas"; font.pixelSize: 13; font.letterSpacing: 1
                                    style: Text.Outline; styleColor: "#60000000" }
                            }
                            // (9-dic, propuesta 80) video vertical 9:16: dos guías marcan su cuadro y la toma se ve entera
                            Repeater {
                                model: 2
                                Rectangle {
                                    visible: capaCuadro.vertF > 0.01
                                    x: 400 + (index === 0 ? -1 : 1) * raiz.mix(400, 127, raiz.oc(capaCuadro.vertF)) - 1; y: 0; width: 2; height: 450
                                    color: raiz.oro; opacity: 0.55 * capaCuadro.vertF
                                }
                            }
                            // (9-dic, propuesta 75) otro programa entró a la tarjeta de video a mitad del render: el aviso
                            // late tres veces y se queda quieto (nada infinito mientras DaVinci renderiza)
                            Rectangle {
                                id: avisoGpu
                                readonly property var g: raiz.eventos.gpu || null
                                readonly property string clave: g ? String(g.quien || "") + "|" + String(g.n || 0) : ""
                                visible: g !== null && raiz.escena === "render" && raiz.final === ""
                                anchors.right: parent.right; anchors.rightMargin: 16; y: 14
                                height: 30; radius: 15; width: avisoGpuT.implicitWidth + 44
                                color: "#E61A1408"; border.width: 1.5; border.color: raiz.oro
                                property real late: 0
                                scale: 1 + 0.07 * Math.abs(Math.sin(Math.PI * 3 * late)); transformOrigin: Item.Right
                                NumberAnimation { id: lateGpu; target: avisoGpu; property: "late"; from: 0; to: 1; duration: 1500 }
                                onClaveChanged: if (clave !== "" && capaCuadro.vivo) lateGpu.restart()
                                Image { x: 12; anchors.verticalCenter: parent.verticalCenter; width: 16; height: 16; source: "image://icono/aviso/E2B04F/32" }
                                Text { id: avisoGpuT; x: 34; anchors.verticalCenter: parent.verticalCenter
                                    text: avisoGpu.g ? String(avisoGpu.g.quien || "Otro programa") + " usa la tarjeta de video" : ""
                                    color: raiz.blanco; font.family: raiz.familia; font.pixelSize: 13; font.weight: Font.DemiBold }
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
                                    // (9-dic, propuesta 70) lo ya renderizado se enciende con un fundido de 200 ms (antes, en seco)
                                    Image { anchors.fill: parent; source: modelData; fillMode: Image.PreserveAspectCrop; asynchronous: true
                                        sourceSize: Qt.size(60, 40); opacity: parent.hecha ? 1 : 0.4
                                        Behavior on opacity { enabled: capaCuadro.vivo; NumberAnimation { duration: 200 } } }
                                    Rectangle { anchors.fill: parent; color: raiz.oro; opacity: parent.hecha ? 0.25 : 0
                                        Behavior on opacity { enabled: capaCuadro.vivo; NumberAnimation { duration: 200 } } }
                                    Rectangle { anchors.fill: parent; color: "transparent"; border.width: 2
                                        border.color: raiz.versionRender !== null && index === capaCuadro.idx ? raiz.blanco : "transparent" }
                                }
                            }
                        }
                        // (9-dic, propuesta 71) la cabeza de reproducción avanza sobre la tira con el % real del render
                        Rectangle {
                            visible: raiz.versionRender !== null && capaCuadro.tomas.length > 1 && !capaCuadro.alFinal && capaCuadro.nace > 0.9
                            x: 575 - capaCuadro.tomas.length * 16 + capaCuadro.visto * (capaCuadro.tomas.length * 32 - 2) - 1; y: 491
                            width: 2; height: 30; radius: 1; color: raiz.blanco
                        }
                        // (9-dic, propuesta 78) la revisión del video, en pastillas: gris mientras se mira, check al pasar
                        Row {
                            id: revisionP
                            readonly property var lista: (raiz.eventos.revisiones || []).slice(-3)
                            anchors.horizontalCenter: parent.horizontalCenter; y: 586; spacing: 10
                            opacity: lista.length > 0 && raiz.final === "" && raiz.fase === "cuadro" ? 1 : 0
                            Behavior on opacity { NumberAnimation { duration: 300 } }
                            visible: opacity > 0.01
                            Repeater {
                                model: revisionP.lista
                                Rectangle {
                                    id: revP
                                    readonly property bool ok: modelData.ok === true
                                    readonly property string e: ok ? "ok" : "aviso"
                                    property real f: 1
                                    NumberAnimation { id: revA; target: revP; property: "f"; from: 0; to: 1; duration: 420; easing.type: Easing.OutCubic }
                                    Component.onCompleted: if (capaCuadro.vivo && index === revisionP.lista.length - 1) revA.start()
                                    height: 30; radius: 15; width: revT.width + 44
                                    scale: 0.9 + 0.1 * f
                                    color: e === "aviso" ? "#331A1408" : "#14FFFFFF"
                                    border.width: 1; border.color: e === "aviso" ? raiz.oro : ok ? "#80FFFFFF" : "#30FFFFFF"
                                    Image { visible: parent.e === "aviso"; x: 11; anchors.verticalCenter: parent.verticalCenter; width: 14; height: 14
                                        source: "image://icono/aviso/E2B04F/28" }
                                    Palomita { visible: parent.ok; x: 11; anchors.verticalCenter: parent.verticalCenter; width: 14; height: 14; t: parent.f }
                                    // (mejora 2345) la del mismo video que la de antes no repite «3 min ·»
                                    Text { id: revT; x: 32; anchors.verticalCenter: parent.verticalCenter
                                        text: raiz.p2345 && index > 0 && modelData.corto && modelData.v === (revisionP.lista[index - 1] || {}).v
                                              ? modelData.corto : modelData.texto || ""
                                        width: Math.min(implicitWidth, 320); elide: Text.ElideRight
                                        color: parent.ok ? raiz.blanco : parent.e === "aviso" ? raiz.oro : raiz.gris
                                        font.family: raiz.familia; font.pixelSize: 13; font.weight: Font.DemiBold }
                                }
                            }
                        }
                        // el medidor de LEDs con los LUFS que se MIDIERON del video (antes y después)
                        Item {
                            id: led
                            x: 167; y: 540
                            opacity: raiz.escena === "master" ? 1 : 0
                            Behavior on opacity { NumberAnimation { duration: 420; easing.type: Easing.OutCubic } }
                            visible: opacity > 0.01
                            transform: Translate { x: 80 * (1 - led.opacity) }     // (9-dic, propuesta 46) entran por la derecha
                            readonly property var m: raiz.eventos.master || null
                            readonly property string clave: m ? m.archivo + "|" + m.ahora : ""
                            property real v: -40
                            onClaveChanged: {
                                if (!m) { v = -40; return }
                                subeLed.stop()
                                if (!capaCuadro.vivo) { v = m.ahora; return }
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
                        // (9-dic, propuesta 95) el resumen del final cuenta uno tras otro: videos, minutos y tomas usadas
                        Item {
                            id: resumenF
                            anchors.horizontalCenter: parent.horizontalCenter; y: 627; width: 800; height: 20
                            property real f: 1
                            NumberAnimation { id: resumenA; target: resumenF; property: "f"; from: 0; to: 1; duration: 2100 }
                            readonly property int videos: { var n = 0; for (var i = 0; i < raiz.versiones.length; i++) if (raiz.versiones[i].estado === "listo") n++; return n }
                            readonly property int minutos: raiz.inicio > 0 && raiz.finalDesde > raiz.inicio ? Math.max(1, Math.round((raiz.finalDesde - raiz.inicio) / 60000)) : 0
                            readonly property int tomas: raiz.tomasUsadas
                            function cuenta(n, a, b) { return Math.round(n * raiz.oc(raiz.seg(f, a, b))) }
                            opacity: capaCuadro.alFinal ? capaCuadro.crece : 0
                            visible: opacity > 0.01
                            Connections { target: capaCuadro; function onAlFinalChanged() { if (capaCuadro.alFinal && capaCuadro.vivo) resumenA.restart() } }
                            Text { anchors.horizontalCenter: parent.horizontalCenter
                                text: [resumenF.videos > 0 ? resumenF.cuenta(resumenF.videos, 0, 0.3) + (resumenF.videos === 1 ? " video" : " videos") : "",
                                       resumenF.minutos > 0 && resumenF.minutos < 1500 ? "en " + resumenF.cuenta(resumenF.minutos, 0.3, 0.65) + " min" : "",
                                       resumenF.tomas > 0 ? resumenF.cuenta(resumenF.tomas, 0.65, 1) + " tomas usadas" : ""].filter(function (x) { return x !== "" }).join("   ·   ")
                                color: raiz.gris; font.family: raiz.familia; font.pixelSize: 14 }
                        }
                        // (9-dic, propuesta 47) al terminar, de los LED queda una línea: el sonido final con su check
                        Item {
                            anchors.horizontalCenter: parent.horizontalCenter; y: 528; width: lufsT.implicitWidth + 26; height: 24
                            opacity: capaCuadro.alFinal && led.m !== null ? raiz.seg(capaCuadro.crece, 0.5, 1) : 0
                            visible: opacity > 0.01
                            Palomita { y: 4; width: 16; height: 16; tinta: raiz.oro; t: raiz.seg(capaCuadro.crece, 0.62, 1) }
                            Text { id: lufsT; x: 26; anchors.verticalCenter: parent.verticalCenter
                                text: led.m ? "sonido a " + Number(led.m.ahora).toFixed(1).replace(".", ",") + " LUFS" : ""
                                color: raiz.claro; font.family: raiz.familia; font.pixelSize: 14; font.weight: Font.DemiBold }
                        }
                        }
                        // (9-dic, propuesta 76) el cuadro del video recién listo, volando hacia su tarjeta de la derecha
                        Item {
                            visible: capaCuadro.vuela < 1 && capaCuadro.vuelaUrl !== ""
                            readonly property real k: capaCuadro.vuela
                            width: 800; height: 450
                            x: raiz.mix(175, 1150 - 330, k); y: raiz.mix(30, -150 + 92 * capaCuadro.vuelaFila, k)
                            scale: raiz.mix(1, 0.16, raiz.oc(k)); opacity: 1 - raiz.seg(k, 0.75, 1)
                            Image { anchors.fill: parent; source: parent.visible ? capaCuadro.vuelaUrl : ""; fillMode: Image.PreserveAspectCrop
                                sourceSize: Qt.size(800, 450) }
                            Rectangle { anchors.fill: parent; color: "transparent"; border.width: 8; border.color: raiz.oro }
                        }
                        // al final: las hojas REVISAR (si hay avisos), «Abrir carpeta» y «Volver al inicio»
                        Row {
                            id: botonesFinal
                            anchors.horizontalCenter: parent.horizontalCenter; y: 574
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
                                        text: modelData.texto || modelData.n + (modelData.n === 1 ? " cosa para revisar" : " cosas para revisar")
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
                            function onRepetirFinal() { if (raiz.vivo) fiestaFinal.restart() }      // (mejora 1139)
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
                    property string logro: ""
                    readonly property real env: raiz.seg(f, 0, 0.12) * (1 - raiz.seg(f, 0.7, 1))
                    visible: f < 1
                    function decir(a, g, l) {
                        if (!raiz.vivo || !g) return
                        arriba = a; grande = g; logro = l || ""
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
                        Text { anchors.horizontalCenter: parent.horizontalCenter; anchors.verticalCenter: parent.verticalCenter
                            anchors.verticalCenterOffset: 98; visible: titular.logro !== ""
                            text: titular.logro; color: raiz.claro; font.family: raiz.familia; font.pixelSize: 21; font.weight: Font.DemiBold
                            opacity: raiz.seg(titular.f, 0.2, 0.4) }
                    }
                }
                Rectangle { id: destelloFinal; anchors.fill: parent; color: "#FFF6E0"; opacity: 0; visible: opacity > 0.01 }

                // se detuvo: lo que pasó y la salida
                Item {
                    anchors.fill: parent
                    id: errorV
                    opacity: raiz.final === "error" ? 1 : 0
                    Behavior on opacity { NumberAnimation { duration: 320 } }
                    visible: opacity > 0.01
                    // (9-dic, propuesta 97) el icono, el texto y el botón entran uno tras otro (antes, de golpe)
                    property real ef: 1
                    NumberAnimation { id: errorA; target: errorV; property: "ef"; from: 0; to: 1; duration: 760 }
                    Connections { target: raiz; function onFinalChanged() { if (raiz.final === "error" && raiz.vivo) errorA.restart() } }
                    RectangularShadow { anchors.centerIn: parent; width: 900; height: 430; radius: 60; blur: 220; spread: 0; color: "#F2050607" }
                    Image { anchors.horizontalCenter: parent.horizontalCenter; y: 190; width: 64; height: 64; source: "image://icono/aviso/E0523F/128"
                        scale: raiz.ob(raiz.seg(errorV.ef, 0, 0.42)); opacity: Math.min(1, 4 * errorV.ef) }
                    Text { anchors.horizontalCenter: parent.horizontalCenter; y: 274; width: 860; horizontalAlignment: Text.AlignHCenter
                        wrapMode: Text.WordWrap; maximumLineCount: 4; elide: Text.ElideRight
                        text: raiz.finalTexto || "Se detuvo"
                        opacity: raiz.seg(errorV.ef, 0.25, 0.62); transform: Translate { y: 14 * (1 - raiz.oc(raiz.seg(errorV.ef, 0.25, 0.72))) }
                        color: raiz.blanco; font.family: raiz.familia; font.pixelSize: 24; font.weight: Font.DemiBold }
                    BotonFinal { anchors.horizontalCenter: parent.horizontalCenter; y: 420; texto: "Volver al inicio"; lleno: true; onClic: salida.restart()
                        opacity: raiz.seg(errorV.ef, 0.55, 0.92) }
                }
            }
        }

        // ---- a la derecha: los videos y «Lo que hace ahora»
        Item {
            id: lado
            x: raiz.alta ? 0 : escenario.width + raiz.u(26); y: raiz.alta ? escenario.height : 0
            width: raiz.alta ? parent.width : raiz.u(308); height: raiz.alta ? altoFila : parent.height
            readonly property int n: mVers.count
            readonly property real hueco: raiz.u(12)
            // (9-dic) en la ventana «alta» las tarjetas van en FILA bajo la escena (hasta 2 filas; más, corre)
            readonly property int cols: raiz.alta ? Math.max(1, Math.min(Math.max(1, n), Math.floor((width + hueco) / (raiz.u(250) + hueco)))) : 1
            readonly property int filasV: Math.ceil(n / cols)
            readonly property real anchoT: raiz.alta ? Math.floor((width - (cols - 1) * hueco) / cols) : width
            readonly property real altoFila: n === 0 ? 0 : raiz.u(40) + Math.min(2, filasV) * (raiz.u(filasV > 1 ? 80 : 104) + hueco)
            // cada tarjeta como en el ejemplo (104 de alto); con muchos videos se encogen para que quepan todas
            readonly property real libre: height - raiz.u(34) - raiz.u(16 + 26) - raiz.u(2 * 52)
            readonly property real altoT: raiz.alta ? raiz.u(filasV > 1 ? 80 : 104)
                : n === 0 ? raiz.u(104) : Math.max(raiz.u(54), Math.min(raiz.u(104), Math.floor(libre / n) - hueco))
            // (9-dic, propuesta 81) el alto de las tarjetas cambia con animación (antes saltaba al llegar otro video)
            property real altoA: altoT
            Behavior on altoA { enabled: raiz.vivo; NumberAnimation { duration: 320; easing.type: Easing.InOutCubic } }
            readonly property real totalV: filasV * (altoT + hueco)
            readonly property real altoLista: Math.min(totalV, height - raiz.u(34))
            property int activa: 0                     // la tarjeta que se arma o renderiza (lo dice ella)
            property real corre: Math.max(0, Math.min(totalV - altoLista, Math.floor(activa / cols) * (altoT + hueco) - (altoLista - altoT) / 2))
            Behavior on corre { enabled: raiz.vivo; NumberAnimation { duration: 500; easing.type: Easing.InOutCubic } }
            readonly property real feedRotulo: raiz.u(34) + n * (altoA + hueco) + raiz.u(n ? 16 : 0)
            readonly property real feedY: feedRotulo + raiz.u(26)
            readonly property int filasFeed: raiz.alta ? 0 : Math.max(0, Math.min(6, Math.floor((height - (raiz.sigue !== "" ? raiz.u(52) : 0)
                                                                              - (raiz.u(34) + n * (altoT + hueco) + raiz.u(n ? 16 : 0) + raiz.u(26))) / raiz.u(52))))
            Text { y: raiz.u(10); text: qsTr("VIDEOS"); visible: lado.n > 0
                color: raiz.gris; font.family: raiz.familia; font.pixelSize: raiz.u(12); font.letterSpacing: raiz.u(3) }
            Item {
                x: -raiz.u(30); y: raiz.u(28); width: lado.width + raiz.u(60); height: lado.altoLista + raiz.u(6)
                clip: lado.totalV > lado.altoLista + 1
                Repeater {
                    model: mVers
                    TarjetaVersion {
                        x: raiz.u(30) + (index % lado.cols) * (lado.anchoT + lado.hueco)
                        y: raiz.u(6) + Math.floor(index / lado.cols) * (lado.altoA + lado.hueco) - lado.corre
                        width: lado.anchoT; alto: lado.altoA
                        orden: index
                        dato: model
                        onCorriendoChanged: if (corriendo) lado.activa = index
                    }
                }
            }
            Text { y: lado.feedRotulo; text: raiz.final === "" ? qsTr("LO QUE HACE AHORA") : qsTr("LO ÚLTIMO QUE HIZO"); visible: mFeed.count > 0 && lado.filasFeed > 0
                color: raiz.gris; font.family: raiz.familia; font.pixelSize: raiz.u(12); font.letterSpacing: raiz.u(3) }
            // (9-dic, propuesta 85) la marca de oro viaja del hecho anterior al nuevo
            Rectangle {
                id: marcaH
                visible: mFeed.count > 0 && lado.filasFeed > 0
                x: -raiz.u(12); y: lado.feedY + raiz.u(3); width: raiz.u(3); height: raiz.u(16); radius: width / 2; color: raiz.oro
                property real corrida: 0
                transform: Translate { y: raiz.u(52) * marcaH.corrida }
                NumberAnimation { id: marcaA; target: marcaH; property: "corrida"; from: 1; to: 0; duration: 380; easing.type: Easing.OutCubic }
                function viajar() { if (raiz.vivo && mFeed.count > 1) marcaA.restart() }
            }
            Repeater {
                model: mFeed
                Item {
                    id: hecho
                    // (9-dic, propuesta 84) el que ya no cabe se apaga mientras baja (antes desaparecía de golpe)
                    property real dentro: index < lado.filasFeed ? 1 : 0
                    Behavior on dentro { enabled: raiz.vivo; NumberAnimation { duration: 320; easing.type: Easing.OutCubic } }
                    visible: dentro > 0.01
                    y: lado.feedY + index * raiz.u(52)
                    Behavior on y { enabled: raiz.vivo; NumberAnimation { duration: 320; easing.type: Easing.OutCubic } }
                    width: lado.width
                    property real llega: 1
                    Component.onCompleted: if (index < 2 && raiz.vivo) { entraH.start(); if (index === 0) marcaH.viajar() }
                    NumberAnimation { id: entraH; target: hecho; property: "llega"; from: 0; to: 1; duration: 450; easing.type: Easing.OutCubic }
                    opacity: llega * dentro * Math.max(0.25, 1 - index * 0.14)
                    transform: Translate { x: raiz.u(40) * (1 - hecho.llega) }
                    // (9-dic, propuesta 86) cada hecho con SU icono, que hace un gesto al entrar; sin icono, el punto de siempre
                    Rectangle { visible: !model.icono; y: raiz.u(7); width: raiz.u(8); height: width; radius: width / 2; color: index === 0 ? raiz.oro : "#3A4246" }
                    Image { visible: !!model.icono; y: raiz.u(3); width: raiz.u(15); height: width
                        source: model.icono ? "image://icono/" + model.icono + "/" + (index === 0 ? "E2B04F" : "5C676B") + "/" + Math.max(8, width) : ""
                        sourceSize: Qt.size(width * 4, height * 4)
                        scale: 1 + 0.45 * Math.sin(Math.PI * raiz.seg(hecho.llega, 0.2, 1))
                        rotation: -14 * Math.sin(Math.PI * raiz.seg(hecho.llega, 0.2, 1)) }
                    // (9-dic, propuesta 87) el número del hecho («Reconocí 158 caras») cuenta hasta él mientras entra
                    Text { x: raiz.u(24); width: parent.width - raiz.u(24)
                        text: hecho.llega < 1 ? raiz.contarHasta(model.texto, raiz.oc(hecho.llega)) : model.texto
                        wrapMode: Text.WordWrap; maximumLineCount: 2; elide: Text.ElideRight
                        color: index === 0 ? raiz.blanco : raiz.gris; font.family: raiz.familia; font.pixelSize: raiz.u(14) }
                }
            }
            // (9-dic, propuesta 90) con otro evento en la cola: una tarjeta tenue dice cuál sigue
            Rectangle {
                x: raiz.alta ? lado.width - width : 0; y: raiz.alta ? 0 : lado.height - raiz.u(44)
                width: raiz.alta ? Math.min(lado.width * 0.55, raiz.u(380)) : lado.width; height: raiz.u(raiz.alta ? 26 : 40); radius: raiz.u(12)
                color: "#0E1113"; border.width: 1; border.color: "#252A2D"
                opacity: raiz.sigue !== "" ? 0.8 : 0
                Behavior on opacity { NumberAnimation { duration: 320 } }
                visible: opacity > 0.01
                Text { x: raiz.u(14); width: parent.width - raiz.u(28); anchors.verticalCenter: parent.verticalCenter; elide: Text.ElideRight
                    text: "Sigue:  " + raiz.sigue; color: raiz.claro; font.family: raiz.familia; font.pixelSize: raiz.u(13) }
            }
        }
    }

    // ================================================================== ABAJO: los pasos con su tiempo
    Item {
        id: abajo
        x: raiz.u(40); width: parent.width - raiz.u(80); height: raiz.u(76)
        y: parent.height - height - raiz.u(16)
        Rectangle { anchors.fill: parent; radius: raiz.u(20); color: "#D90B0D0E"; border.color: "#1E2326" }
        // (9-dic, propuesta 98) un aviso que no es error: una pastilla ámbar nace del paso que corre y se va sola
        Rectangle {
            id: avisoP
            readonly property var av: raiz.eventos.aviso || null
            readonly property string clave: av ? String(av.n || 0) + "|" + String(av.t || "") : ""
            readonly property int cual: { for (var i = 0; i < mPasos.count; i++) if (mPasos.get(i).estado === "activo") return i; return 0 }
            property real p1: 0
            property real p2: 0
            property bool puesto: false
            SequentialAnimation {
                id: avisoA
                ScriptAction { script: { avisoP.p2 = 0; avisoP.puesto = true } }
                NumberAnimation { target: avisoP; property: "p1"; from: 0; to: 1; duration: 320; easing.type: Easing.OutBack }
                PauseAnimation { duration: 7500 }
                NumberAnimation { target: avisoP; property: "p2"; from: 0; to: 1; duration: 320; easing.type: Easing.InCubic }
                ScriptAction { script: avisoP.puesto = false }
            }
            // (22-dic) con «menos movimiento» sale igual, sin animarse: antes no salía nunca
            onClaveChanged: if (clave !== "" && av && av.t && raiz.final === "" && !raiz.p2885) {
                if (raiz.vivo) avisoA.restart(); else { avisoA.stop(); p1 = 1; p2 = 0; puesto = true; avisoQ.restart() } }
            Timer { id: avisoQ; interval: 8000; onTriggered: if (!avisoA.running) avisoP.puesto = false }
            visible: puesto && av !== null
            x: raiz.p2821 ? Math.max(0, Math.min(abajo.width - width, barraT.xActiva))
               : Math.max(0, Math.min(abajo.width - width, raiz.u(30) + cual * ((abajo.width - raiz.u(60)) / Math.max(1, mPasos.count))))
            y: -height - raiz.u(8) - (raiz.alta ? lado.altoFila : 0)      // en la ventana «alta», sobre la fila de videos
            height: raiz.u(34); radius: height / 2; width: Math.min(raiz.u(680), avisoPT.implicitWidth + raiz.u(52))
            color: "#F01A1408"; border.width: 1; border.color: raiz.oro
            scale: p1; transformOrigin: Item.BottomLeft; opacity: Math.min(1, p1) * (1 - p2)
            Image { x: raiz.u(12); anchors.verticalCenter: parent.verticalCenter; width: raiz.u(16); height: width
                source: "image://icono/aviso/E2B04F/" + Math.max(8, width); sourceSize: Qt.size(width * 4, height * 4) }
            Text { id: avisoPT; x: raiz.u(36); width: parent.width - raiz.u(48); anchors.verticalCenter: parent.verticalCenter; elide: Text.ElideRight
                text: avisoP.av ? String(avisoP.av.t || "") : ""; color: raiz.blanco; font.family: raiz.familia; font.pixelSize: raiz.u(13) }
        }
        BarraTrabajo { id: barraT; anchors.fill: parent; pagina: raiz; filas: mPasos; visible: raiz.p2821 }
        Repeater {
            model: raiz.p2821 ? 0 : mPasos
            Item {
                id: paso
                readonly property string e: model.estado
                readonly property real ancho: (abajo.width - raiz.u(60)) / Math.max(1, mPasos.count)
                x: raiz.u(30) + index * ancho; y: raiz.u(12); width: ancho - raiz.u(10); height: raiz.u(58)
                opacity: e === "saltado" ? 0.35 : 1
                property real lleno: e === "hecho" ? 1 : e === "activo" ? (model.pct >= 0 ? model.pct : 0.05) : 0
                Behavior on lleno { enabled: !raiz.rindiendo; NumberAnimation { duration: 500; easing.type: Easing.OutCubic } }
                // (9-dic, propuestas 91, 94 y 99) el círculo se vuelve un check DIBUJADO, el tiempo hace «clic» al quedar
                // fijo y, al continuar un armado cortado, los pasos ya hechos se marcan en cascada (se ve que no se rehacen)
                property real hechoP: e === "hecho" && raiz.pasosVistos ? 1 : 0
                Behavior on hechoP { enabled: raiz.vivo; SequentialAnimation {
                    PauseAnimation { duration: raiz.recienEntra ? 90 * Math.max(0, index) : 0 }
                    NumberAnimation { duration: 250; easing.type: Easing.OutCubic } } }
                property real toque: 0
                NumberAnimation { id: toqueA; target: paso; property: "toque"; from: 1; to: 0; duration: 240; easing.type: Easing.OutCubic }
                onEChanged: if (e === "hecho" && raiz.vivo && !raiz.recienEntra) toqueA.restart()
                Rectangle { width: parent.width; height: raiz.u(4); radius: height / 2; color: "#1FFFFFFF" }
                Rectangle { width: parent.width * paso.lleno; height: raiz.u(4); radius: height / 2
                    color: paso.e === "hecho" ? raiz.blanco : paso.e === "error" ? raiz.rojo : raiz.oro }
                Item {
                    y: raiz.u(18); width: raiz.u(22); height: width
                    Rectangle { anchors.fill: parent; radius: width / 2; color: Qt.rgba(244 / 255, 245 / 255, 245 / 255, paso.hechoP)
                        border.width: paso.hechoP > 0.5 ? 0 : raiz.u(2)
                        border.color: paso.e === "activo" ? raiz.oro : paso.e === "error" ? raiz.rojo : "#363E42" }
                    Palomita { anchors.centerIn: parent; width: raiz.u(12); height: width; visible: paso.hechoP > 0.01
                        tinta: "#101214"; t: raiz.seg(paso.hechoP, 0.15, 1) }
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
                    Behavior on color { enabled: raiz.vivo; ColorAnimation { duration: 260 } }       // (propuesta 92)
                    font.family: raiz.familia; font.pixelSize: raiz.u(16); font.weight: paso.e === "activo" ? Font.DemiBold : Font.Normal }
                Text { x: raiz.u(32); y: raiz.u(34); width: parent.width - raiz.u(34); elide: Text.ElideRight
                    text: (paso.e !== "activo" ? model.tiempo
                           : model.resta >= 0 ? (model.resta < 60 ? "menos de 1 min" : "~" + Math.round(model.resta / 60) + " min")
                           : model.desde > 0 ? raiz.reloj(raiz.ahoraMs - model.desde) : model.tiempo)
                          + (paso.e === "activo" && model.detalle ? "  ·  " + model.detalle : "")
                    color: paso.e === "activo" ? "#E9D3A2" : paso.e === "hecho" ? raiz.gris : "#4E575B"
                    Behavior on color { enabled: raiz.vivo; ColorAnimation { duration: 260 } }
                    scale: 1 + 0.08 * paso.toque; transformOrigin: Item.Left
                    font.family: raiz.familia; font.pixelSize: raiz.u(14) }
            }
        }
    }

    // (23-dic, mejora 2885; VISTO en la boda 62: cortado con «…», encima de la línea del día y de la lista) un aviso que no es
    // error: entero, en hasta tres renglones, en el hueco que hay entre el % y «Cancelar» (en la ventana «ancha», bajo
    // «Cancelar»; en la «alta», sobre las tarjetas). Si llegan varios, uno tras otro
    Rectangle {
        id: avisoN
        readonly property var todos: raiz.p2885 && raiz.eventos.avisos ? raiz.eventos.avisos : []
        property var cola: []
        property int visto: 0
        property string texto: ""
        property real f: 0
        onTodosChanged: {
            if (!todos.length) { visto = 0; cola = []; leeN.stop(); pasaN.stop(); entraN.stop(); seVaN.stop(); f = 0; return }
            var c = cola.slice()
            for (var i = 0; i < todos.length; i++) if (todos[i].n > visto) { c.push(String(todos[i].t)); visto = todos[i].n }
            cola = c.slice(-4)
            if (cola.length && !leeN.running && !pasaN.running) sigue()
        }
        function sigue() {
            if (!cola.length || raiz.final !== "") { if (raiz.vivo) seVaN.restart(); else f = 0; return }
            if (raiz.vivo && f > 0.01) pasaN.restart(); else pone()
        }
        function pone() { seVaN.stop(); texto = cola[0]; cola = cola.slice(1); if (raiz.vivo) entraN.restart(); else f = 1; leeN.restart() }
        Timer { id: leeN; interval: avisoN.cola.length ? 5500 : 8000; onTriggered: avisoN.sigue() }
        NumberAnimation { id: entraN; target: avisoN; property: "f"; to: 1; duration: 340; easing.type: Easing.OutCubic }
        NumberAnimation { id: seVaN; target: avisoN; property: "f"; to: 0; duration: 300; easing.type: Easing.InCubic }
        SequentialAnimation { id: pasaN
            NumberAnimation { target: avisoN; property: "f"; to: 0; duration: 200; easing.type: Easing.InCubic }
            ScriptAction { script: if (avisoN.cola.length) avisoN.pone() } }
        readonly property real izq: raiz.width / 2 + raiz.u(178)
        readonly property real tope: raiz.alta ? raiz.u(680) : raiz.ancha ? raiz.u(372) : Math.min(raiz.u(470), botonCancelar.x - izq - raiz.u(22))
        width: Math.min(tope, avisoNT.implicitWidth + raiz.u(56)); height: Math.max(raiz.u(38), avisoNT.height + raiz.u(20))
        // («alta»: en el renglón de «VIDEOS», a la derecha: es lo único que queda libre)
        x: raiz.alta ? centro.x + centro.width - width : raiz.ancha ? raiz.u(58) : izq + (tope - width) / 2
        y: raiz.alta ? centro.y + centro.height - lado.altoFila + raiz.u(8) - height / 2 : raiz.ancha ? raiz.u(394) : raiz.u(62) - height / 2
        z: 5; radius: raiz.u(17); color: "#F01A1408"; border.width: 1; border.color: raiz.oro
        visible: f > 0.01 && raiz.final === ""; opacity: Math.min(1, 1.5 * f)
        transform: Translate { y: -raiz.u(14) * (1 - avisoN.f) }
        Image { x: raiz.u(15); anchors.verticalCenter: parent.verticalCenter; width: raiz.u(17); height: width
            source: "image://icono/aviso/E2B04F/" + Math.max(8, width); sourceSize: Qt.size(width * 4, height * 4) }
        Text { id: avisoNT; x: raiz.u(41); width: Math.min(implicitWidth, avisoN.tope - raiz.u(56)); anchors.verticalCenter: parent.verticalCenter
            wrapMode: Text.WordWrap; maximumLineCount: 3; elide: Text.ElideRight; lineHeight: 1.04
            text: avisoN.texto; color: raiz.blanco; font.family: raiz.familia; font.pixelSize: raiz.u(14) }
    }

    // ================================================================== PIEZAS
    // (22-dic) la escena nueva de un paso, en su archivo: se crea cuando le toca y se suelta cuando ya se fue. `cubre` = tiene
    // datos y tapa a la de siempre; con el archivo ausente o con error, nunca cubre
    component EscenaNueva: Loader {
        id: esc
        property bool toca: false
        property bool pronto: false          // el paso de antes ya corre: se crea con tiempo, para que entre sin un tirón
        property bool puesta: false
        property int mejora: 0               // la suya: apagada en Ajustes, se queda la escena de siempre
        readonly property bool puede: mejora === 0 || typeof pulido === "undefined" || pulido["m" + mejora] !== false
        readonly property bool cubre: toca && status === Loader.Ready && item !== null && !!item.ocupa
        anchors.fill: parent
        asynchronous: true
        active: puesta && puede
        // (23-dic; VISTO: «Armar · 138 archivos vistos» encima de las cifras de la escena) mientras pasa el nombre del paso, solo él
        opacity: 1 - 0.9 * titular.env
        onTocaChanged: if (toca) { suelta.stop(); puesta = true } else suelta.restart()
        onProntoChanged: if (pronto) prepara.restart(); else { prepara.stop(); if (!toca) suelta.restart() }
        Timer { id: prepara; interval: 2500; onTriggered: { suelta.stop(); esc.puesta = true } }
        onLoaded: { item.pagina = raiz; item.toca = Qt.binding(function () { return esc.toca }) }
        Timer { id: suelta; interval: 1200; onTriggered: if (!esc.toca && !esc.pronto) esc.puesta = false }
    }
    // chispas de oro que saltan desde su sitio (caen con gravedad y se apagan)
    // (9-dic, propuestas 1-3, 29, 30, 82) un texto que CRUZA: el viejo sube y se apaga, el nuevo entra desde abajo
    component Cruce: Item {
        id: cz
        property string texto: ""
        property color tinta: raiz.blanco
        property real tam: 16
        property int peso: Font.Normal
        property real espacio: 0
        property real viaje: 8
        property bool ajusta: false          // encoge la letra para caber (HorizontalFit)
        property real minimo: 12
        property bool abre: false            // el interletrado se abre un instante al cambiar
        property int alinea: Text.AlignLeft
        property int corta: Text.ElideRight
        property int dura: 320
        property bool deGolpe: false         // sin cruce (mientras DaVinci renderiza)
        property string _actual: ""
        property string _viejo: ""
        property real f: 1
        implicitWidth: nuevoT.implicitWidth; implicitHeight: nuevoT.implicitHeight
        height: implicitHeight
        Component.onCompleted: _actual = texto
        onTextoChanged: {
            if (texto === _actual) return
            if (!raiz.vivo || deGolpe || _actual === "" || !visible) { cruza.stop(); _viejo = ""; _actual = texto; f = 1; return }
            _viejo = _actual; _actual = texto; cruza.restart()
        }
        NumberAnimation { id: cruza; target: cz; property: "f"; from: 0; to: 1; duration: cz.dura; easing.type: Easing.OutCubic }
        Text {
            width: cz.width; text: cz._viejo; visible: cz.f < 0.6 && text !== ""
            opacity: 1 - raiz.seg(cz.f, 0, 0.6); transform: Translate { y: -cz.viaje * raiz.seg(cz.f, 0, 0.6) }
            elide: cz.corta; horizontalAlignment: cz.alinea
            fontSizeMode: cz.ajusta ? Text.HorizontalFit : Text.FixedSize; minimumPixelSize: cz.minimo
            color: cz.tinta; font.family: raiz.familia; font.pixelSize: cz.tam; font.weight: cz.peso; font.letterSpacing: cz.espacio
        }
        Text {
            id: nuevoT
            width: cz.width; text: cz._actual
            opacity: raiz.seg(cz.f, 0.25, 1); transform: Translate { y: cz.viaje * (1 - raiz.oc(raiz.seg(cz.f, 0.2, 1))) }
            elide: cz.corta; horizontalAlignment: cz.alinea
            fontSizeMode: cz.ajusta ? Text.HorizontalFit : Text.FixedSize; minimumPixelSize: cz.minimo
            color: cz.tinta; font.family: raiz.familia; font.pixelSize: cz.tam; font.weight: cz.peso
            font.letterSpacing: cz.espacio * (cz.abre ? 1 + 0.7 * (1 - raiz.oc(cz.f)) : 1)
        }
    }

    // (9-dic, propuestas 4, 7, 13, 31, 55, 69) un número que cuenta como ODÓMETRO: solo gira la cifra que cambia.
    // Cada cifra va en su celda, contada desde la DERECHA (las unidades no se mueven de sitio cuando el número crece)
    component Odo: Item {
        id: od
        property string texto: ""
        property color tinta: raiz.blanco
        property real tam: 16
        property int peso: Font.Normal
        property int dura: 260
        FontMetrics { id: fmO; font.family: raiz.familia; font.pixelSize: od.tam; font.weight: od.peso }
        // (9-dic) advanceWidth() es una llamada: sola no se entera de que la letra cambió de tamaño (al cambiar el
        // tamaño de la ventana las cifras quedaban separadas, «4 1 %»); `medida` la ata a la letra
        readonly property real medida: fmO.font.pixelSize + fmO.font.weight
        width: (medida, fmO.advanceWidth(texto)); height: fmO.height
        implicitWidth: width; implicitHeight: height
        clip: true
        Repeater {
            model: od.texto.length
            Item {
                id: celda
                readonly property int pos: od.texto.length - 1 - index
                readonly property string c: pos >= 0 ? od.texto.charAt(pos) : ""
                property string ahora: ""
                property string antes: ""
                property real f: 1
                x: (od.medida, fmO.advanceWidth(od.texto.substring(0, Math.max(0, pos)))); height: od.height
                Component.onCompleted: ahora = c
                onCChanged: {
                    if (c === ahora) return
                    if (!raiz.vivo || raiz.rindiendo || ahora === "") { gira.stop(); antes = ""; ahora = c; f = 1; return }
                    antes = ahora; ahora = c; gira.restart()
                }
                NumberAnimation { id: gira; target: celda; property: "f"; from: 0; to: 1; duration: od.dura; easing.type: Easing.OutCubic }
                Text { text: celda.antes; visible: celda.f < 1 && text !== ""; y: -od.height * 0.7 * celda.f; opacity: 1 - celda.f
                    color: od.tinta; font.family: raiz.familia; font.pixelSize: od.tam; font.weight: od.peso }
                Text { text: celda.ahora; y: od.height * 0.7 * (1 - celda.f); opacity: celda.f
                    color: od.tinta; font.family: raiz.familia; font.pixelSize: od.tam; font.weight: od.peso }
            }
        }
    }

    // (9-dic, propuestas 37, 57, 66, 78, 91) un check que se DIBUJA: el trazo corto baja y el largo sube (sin Shapes)
    component Palomita: Item {
        id: pl
        property real t: 1
        property color tinta: raiz.blanco
        property real grosor: Math.max(2, width * 0.13)
        Rectangle { x: pl.width * 0.10; y: pl.height * 0.52 - height / 2; height: pl.grosor; radius: height / 2; color: pl.tinta
            width: pl.grosor + pl.width * 0.36 * raiz.seg(pl.t, 0, 0.4); transformOrigin: Item.Left; rotation: 45
            visible: pl.t > 0.01; antialiasing: true }
        Rectangle { x: pl.width * 0.355; y: pl.height * 0.775 - height / 2; height: pl.grosor; radius: height / 2; color: pl.tinta
            width: pl.grosor + pl.width * 0.66 * raiz.seg(pl.t, 0.4, 1); transformOrigin: Item.Left; rotation: -50
            visible: pl.t > 0.4; antialiasing: true }
    }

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
        Behavior on visto { enabled: !raiz.rindiendo; NumberAnimation { duration: 900; easing.type: Easing.OutCubic } }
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
            if (_antes !== "" && _antes !== e && raiz.vivo) { cambioA.restart(); if (e === "listo") salioA.restart() }
            _antes = e
        }
        function celebrar(espera) {
            if (raiz.quieto_ || !raiz.visible) return
            fiesta.stop()
            cel = 0
            esperaF.duration = Math.max(0, espera)
            fiesta.start()
        }
        Connections {                           // el final: todas las listas se encienden en cascada
            target: raiz
            function onFinalChanged() {
                if ((raiz.final === "ok" || raiz.final === "aviso") && tv.listo) tv.celebrar(450 + 150 * tv.orden)
            }
            function onRepetirFinal() { if (tv.listo) tv.celebrar(450 + 150 * tv.orden) }      // (mejora 1139)
        }
        // (9-dic, propuestas 82 y 83) el estado cruza al cambiar y «salió HH:MM» entra deslizando
        property real cambioE: 1
        property real salioF: 1
        NumberAnimation { id: cambioA; target: tv; property: "cambioE"; from: 0; to: 1; duration: 300; easing.type: Easing.OutCubic }
        NumberAnimation { id: salioA; target: tv; property: "salioF"; from: 0; to: 1; duration: 420; easing.type: Easing.OutCubic }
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
            PauseAnimation { duration: raiz.quieto_ ? 0 : 60 * Math.max(0, tv.orden) }   // (21-dic) index -1 al irse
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
            // (9-dic, propuesta 89) mientras se arma, la miniatura cruza a la toma de AHORA (al renderizar cambia cada
            // segundo: se queda con la portada de su video, sin cruces)
            Image { anchors.fill: parent; source: tv.corriendo && !raiz.rindiendo && raiz.esDe(tv.dato.etq) ? raiz.tomaAhora : ""
                fillMode: Image.PreserveAspectCrop; asynchronous: true; sourceSize: Qt.size(240, 136)
                opacity: tv.corriendo && status === Image.Ready ? 0.92 : 0
                Behavior on opacity { enabled: raiz.vivo; NumberAnimation { duration: 300 } } }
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
            text: String(tv.dato.corto || "").toUpperCase() || tv.dato.nombre || raiz.nombreVersion(tv.dato.etq).toUpperCase()
            color: raiz.blanco; font.family: raiz.familia; font.pixelSize: raiz.u(12); font.weight: Font.DemiBold; font.letterSpacing: raiz.u(0.5)
        }
        Image {
            visible: tv.seAbre && !tv.abriendo
            x: tv.tx; y: linea.y + raiz.u(3); width: raiz.u(12); height: width
            source: "image://icono/check/F4F5F5/" + Math.max(8, Math.round(width)); sourceSize: Qt.size(width * 4, height * 4)
        }
        // (15-dic, mejora 1157) no solo color: el que no salió lleva su «×» (como el listo lleva su check)
        readonly property bool errorConX: raiz.p1157 && tv.e === "error" && !tv.abriendo
        Image {
            visible: tv.errorConX
            x: tv.tx; y: linea.y + raiz.u(3); width: raiz.u(12); height: width
            source: "image://icono/x/FF8A80/" + Math.max(8, Math.round(width)); sourceSize: Qt.size(width * 4, height * 4)
        }
        Text {
            id: linea
            x: tv.tx + ((tv.seAbre && !tv.abriendo) || tv.errorConX ? raiz.u(18) : 0); y: tv.amplia ? raiz.u(46) : raiz.u(24)
            opacity: 0.2 + 0.8 * tv.cambioE; transform: Translate { y: raiz.u(6) * (1 - tv.cambioE) }
            width: tv.tw - ((tv.seAbre && !tv.abriendo) || tv.errorConX ? raiz.u(18) : 0); elide: Text.ElideRight
            textFormat: Text.StyledText
            readonly property string colorEstado: tv.seAbre ? "#F4F5F5" : tv.e === "error" ? "#FF8A80"
                                                  : tv.corriendo ? "#E2B04F" : tv.e === "cola" ? "#6C767A" : "#C9D2D5"
            function contar(s) { return (s || "").replace(/(\d+)(\s*%)/, function (m, n, sp) { return Math.round(tv.visto * 100) + sp }) }
            // (23-dic; la persona eligió «hora de salida en cada tarjeta») con seis videos o más no cabe su renglón: aquí mismo
            readonly property string cuando: !tv.amplia && !tv.seAbre && /^sale/.test(tv.dato.hora || "") ? "<font color='#9DB0B6'>&nbsp; ·&nbsp; " + tv.dato.hora + "</font>" : ""
            text: tv.abriendo ? "<font color='#FFFFFF'><b>Abriendo…</b></font>"
                  : "<font color='" + colorEstado + "'>" + (tv.e === "render" || tv.seAbre ? "<b>" + contar(tv.dato.texto) + "</b>" : (tv.dato.texto || "")) + "</font>" + cuando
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
            opacity: 0.15 + 0.85 * tv.salioF; transform: Translate { x: raiz.u(18) * (1 - tv.salioF) }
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
            // (15-dic, mejora 1165) el doble clic con alternativa: la miniatura con su play es un botón y UN clic en ella
            // lo abre (en trackpads el doble clic falla); el doble clic en toda la tarjeta sigue igual
            onClicked: (mouse) => {
                if (!raiz.p1165 || !tv.seAbre || tv.abriendo) return
                if (mouse.x < mini.x || mouse.x > mini.x + mini.width || mouse.y < mini.y || mouse.y > mini.y + mini.height) return
                tv.abrir()
            }
            onDoubleClicked: {
                if (!tv.seAbre || (raiz.p1165 && tv.abriendo)) return
                tv.abrir()
            }
        }
        function abrir() {
            tv.abriendo = true
            quitaAbriendo.restart()
            tv.celebrar(0)
            raiz.abrirVideo(tv.dato.etq || "")
        }
        Timer { id: quitaAbriendo; interval: 1600; onTriggered: tv.abriendo = false }
    }
}
