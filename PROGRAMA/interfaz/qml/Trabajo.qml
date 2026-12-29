// (5-dic, la persona eligió la propuesta 4 de 10 en video: «Mosaico que se ordena»; «elimina la página de armado
// vieja y aplica este»; «todo con datos reales de análisis, nada ficticio») LA PÁGINA DE ARMADO ENTERA:
//   arriba   (24-dic, la persona: «menos texto, motion graphics») el evento, el aro con el % de todo, el paso en una palabra con
//            su icono vivo (PasoVivo.qml), la línea de ahora a la bandera con la hora de fin y la «x» de cancelar; en la ventana
//            «ancha», en una columna a la izquierda
//   centro   la ESCENA (1150 x 650): la nueva de cada paso, en su archivo (Analisis*.qml, Armado*.qml) o, si no tiene datos, la
//            de siempre, que está aquí: el MURO de tomas reales entra girando; cada toma que llega se ve en GRANDE (su foto
//            con rejilla y, encima, los niveles de su nitidez y su luz; la IA: una frase; la descartada lleva el sello de su
//            motivo, se rompe y sale) y después una OLA cruza el muro: cada tesela enseña lo medido y la descartada CAE. Con
//            los capítulos, las tomas se juntan en un mazo y vuelan a la fila de su capítulo mientras DaVinci pone sus planos.
//            Renderizar: todo se funde en un cuadro 16:9 con su tira. Masterizar: LEDs con el volumen medido. Final: el cuadro
//            crece con un destello, «Abrir carpeta» y «Volver al inicio»
//   derecha  los videos: su imagen, su nombre y el aro de cómo va (doble clic en uno listo: se abre); debajo —o en la columna de
//            la izquierda— las insignias de lo que va encontrando (Insignias.qml)
//   abajo    los pasos, a escala del tiempo y sin letras (BarraTrabajo.qml)
// Nada sale al pasar el ratón (la persona, 1-dic): lo que no se entiende por su dibujo lleva una palabra a la vista.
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
    // (24-dic; VISTO: al cancelar, los capítulos de la escena de siempre volaban a su sitio por detrás del mensaje) con el trabajo
    // detenido tampoco asoma: queda el mensaje solo, sobre el cielo
    readonly property bool tapado: nueva !== null || relevo.running || final === "error"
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
    readonly property bool p2343: typeof pulido !== "undefined" && !!pulido.m2343   // (17-dic) «Tu día» y la cámara lenta
    readonly property bool p2344: typeof pulido !== "undefined" && !!pulido.m2344   // (17-dic) «La música» sobre los capítulos
    readonly property bool p3260: (typeof pulido === "undefined" || pulido.m3260 !== false) && !liviano      // (29-dic) más movimiento, en la misma página
    readonly property bool p2821: typeof pulido !== "undefined" && !!pulido.m2821   // (23-dic) la barra de abajo, a escala del tiempo
    readonly property bool p2885: typeof pulido !== "undefined" && !!pulido.m2885   // (23-dic) los avisos, enteros y sin tapar nada
    onRepetirNChanged: if (repetirN > 0 && typeof pulido !== "undefined" && !!pulido.m1139 && (final === "ok" || final === "aviso")) repetirFinal()
    signal abrirArchivo(string ruta)  // la hoja REVISAR: la abre Python con el visor de fotos
    signal abrirVideo(string etq)     // doble clic en la tarjeta de un video listo o armado
    signal volverClic()
    signal abrirCarpeta()
    property var editarEn: []         // (25-dic) armado sin DaVinci: [[id, «Editar en Premiere»]…], a dónde se puede llevar (vacío con DaVinci Studio)
    signal editarClic(string cual)
    property string recienListo: ""   // el último video que acaba de quedar listo
    property int vecesListo: 0
    function anunciarListo(etq) { recienListo = etq; vecesListo++ }
    function px(v) { return Math.round(v * escala) }
    readonly property bool quieto_: typeof quieto !== "undefined" && quieto
    property bool enPagina: false     // (5-dic) Python dice si la página de armado está a la vista (TrabajoQML.pagina)
    readonly property bool vivo: raiz.visible && enPagina && ventanaVista && !quieto_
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

    readonly property color rojo: "#E0523F"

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
    ListModel { id: mMuro }           // el muro: {nombre, nit, marca, juicio, ia, motivo, tira} · hasta 31 tomas reales
    readonly property int nMuro: 31
    property int _turno: 0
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
    // festejada (o los novios) y cómo se le dice (caras.repaso)
    property var mCaras: []
    property var mProta: []
    property string mQuien: ""
    // (8-dic) lo que la IA grande vio de la toma de principio a fin (trailer_xv._evento_trabajo, «IA fin»):
    // {c: [{t, e}] cuadros, d: lo que dura, a-b: de dónde a dónde sirve, e: emoción 1-5, v: veredicto, p, k, f}
    property var mFin: null
    property int _carasId: 0
    // por qué una toma no va, dibujado (24-dic, la persona: «menos texto, motion graphics»): los mismos iconos de las escenas nuevas
    readonly property var iconoMotivo: ({ "P": "al_piso", "S": "al_piso", "L": "refrescar", "O": "luna", "Q": "sol", "M": "movida", "D": "enfoque", "F": "enfoque",
                                          "A": "mover", "E": "sin_ver", "R": "repetida", "C": "corte", "G": "sinpersona", "N": "sinpersona", "T": "tapada",
                                          "J": "mazo", "I": "floja" })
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
        mCaras = (j && j.c) || []; mProta = (j && j.p) || []; mQuien = (j && j.q) || ""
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
    // (propuesta 95) las tomas distintas que entraron en los videos
    readonly property int tomasUsadas: {
        var v = {}, n = 0
        for (var c in _tomasDe) { var l = _tomasDe[c] || []; for (var i = 0; i < l.length; i++) if (!v[l[i]]) { v[l[i]] = 1; n++ } }
        return n
    }
    property int saltadas: 0          // (9-dic, propuesta 54) las tomas limpias que la cola con prisa mandó directo al muro
    property int saltadasId: 0
    readonly property bool _hay: _cola.length > 0 || _colaA.length > 0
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
    readonly property var versionRender: {
        for (var i = 0; i < versiones.length; i++) if (versiones[i].estado === "render") return versiones[i]
        return null
    }
    readonly property string etqRender: versionRender ? (versionRender.etq || "") : ""
    property string _etqCuadro: ""
    onEtqRenderChanged: if (etqRender !== "") _etqCuadro = etqRender
    readonly property string tituloAhora: final === "ok" || final === "aviso" ? qsTr("Listo")
                                          : final === "error" ? (/^Cancelado/.test(finalTexto) ? qsTr("Cancelado") : qsTr("Se detuvo"))    // el detalle va en la escena
                                          // («Plantilla DaVinci» entero, en su titular: aquí, una palabra)
                                          : pasoActivo ? (pasoActivo.clave === "master" ? qsTr("Plantilla") : pasoActivo.nombre || "") : qsTr("Preparando")
    // lo que va encontrando (trailer_xv.INSIGNIAS). Si la escena del análisis cuenta lo mismo («140 personas» en grande), aquí va SU
    // cifra: el mismo dibujo con dos números a la vez no se entendía
    readonly property bool yaConCifras: !!datosAnalisis && ["dia", "mural"].indexOf(datosAnalisis.escena) >= 0      // esas escenas ya traen las suyas en grande: las insignias se apagan
    readonly property var insignias: {
        var l = eventos.insignias || [], r = datosAnalisis && datosAnalisis.resumen ? datosAnalisis.resumen.cifras || [] : [], sale = [], i, j, x
        for (i = 0; i < l.length; i++) {
            x = l[i]
            for (j = 0; j < r.length; j++) if (r[j] && r[j][1] === x.icono && r[j][0] > 0) { x = { "k": x.k, "icono": x.icono, "n": r[j][0], "texto": x.texto, "id": x.id }; break }
            sale.push(x)
        }
        return sale
    }
    // lo que lleva el video que se arma, para el aro de su tarjeta: lo mismo que su tramo en la barra (progreso._tramos_videos)
    readonly property var tramosPaso: { var j = pasoActivo ? pasoActivo.tramos || "" : ""; if (j === "") return []; try { return JSON.parse(j) } catch (x) { return [] } }
    function _sinTilde(t) { return String(t || "").toLowerCase().normalize("NFD").replace(/[\u0300-\u036f]/g, "") }
    function armando(nombre) {
        for (var i = 0; i < tramosPaso.length; i++) if (_sinTilde(tramosPaso[i].n) === _sinTilde(nombre)) return tramosPaso[i].f
        return versiones.length === 1 && pctActivo >= 0 ? pctActivo : -1
    }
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

    // (24-dic, mejora 2930) se vuelve al Inicio con esta página ya en marcha: llega entera, sin empezar su historia otra vez
    function volver() {
        if (quieto_ || entra.running) return
        raiz.opacity = 0; baja.y = u(14); vuelve.restart()
    }
    SequentialAnimation { id: vuelve
        PauseAnimation { duration: 50 }
        ParallelAnimation {
            NumberAnimation { target: raiz; property: "opacity"; to: 1; duration: 200; easing.type: Easing.OutCubic }
            NumberAnimation { target: baja; property: "y"; to: 0; duration: 280; easing.type: Easing.OutQuint } } }

    // al empezar a trabajar todo aparece por partes y el muro entra girando (Python llama entrar())
    property double entradaMs: 0
    function entrar() {
        vuelve.stop()
        entradaMs = Date.now()
        enPagina = true
        recienListo = ""
        mMuro.clear(); _turno = 0; _ultimoVisto = 0; _ultimoJuicio = 0; _iaClave = ""; _cola = []; juzgando = false
        _colaA = []; _soltarTurno()
        mModo = ""; mNombre = ""; mFicha = ""; mTexto = ""; mVeredicto = ""; mMapa = ""; mCara = ""; mGemela = ""; mValor = -1; mFin = null; mId++
        marco.srcA = ""; marco.srcB = ""
        capId = -1; caps = []; capVersion = ""; capK = -1; capF = 0; capPuestos = false; capRitmo = null; _tomasDe = ({}); _etqCuadro = ""
        _verVista = ""; _pasoDicho = pasoActivo ? pasoActivo.clave : ""
        fase = faseCalc
        _llenarMuro()
        raiz.opacity = 0; baja.y = quieto_ ? 0 : u(18)
        cabeza.opacity = 0; centro.opacity = 0; abajo.opacity = 0
        entra.restart()
        if (!quieto_) { if (!liviano) entra3d.restart(); primerGolpe.restart() }
    }
    transform: Translate { id: baja; y: 0 }
    // (24-dic, mejora 2935) detrás del astrolabio que se atraviesa (trailer_xv._por_la_esmeralda): las tres partes llegan en
    // 0,55 s, montadas una en la otra (iban en fila, 0,8 s, con el centro vacío)
    readonly property bool p2935: typeof pulido !== "undefined" && !!pulido.m2935
    property bool porLaEsmeralda: false      // Python: esta entrada viene detrás del astrolabio (_entrar_pagina_trabajo)
    SequentialAnimation {
        id: entra
        // (el astrolabio se deshace entre 40 y 210 ms; sin él —«Continuar» con la página ya puesta— no hay nada que esperar)
        PauseAnimation { duration: raiz.p2935 && raiz.porLaEsmeralda && !raiz.quieto_ ? 160 : 0 }
        ParallelAnimation {
            NumberAnimation { target: raiz; property: "opacity"; to: 1; duration: 200; easing.type: Easing.OutCubic }
            NumberAnimation { target: baja; property: "y"; to: 0; duration: 320; easing.type: Easing.OutQuint }
            NumberAnimation { target: cabeza; property: "opacity"; to: 1; duration: 260; easing.type: Easing.OutCubic }
            SequentialAnimation { PauseAnimation { duration: raiz.p2935 ? 60 : 320 }
                NumberAnimation { target: centro; property: "opacity"; to: 1; duration: 260; easing.type: Easing.OutCubic } }
            SequentialAnimation { PauseAnimation { duration: raiz.p2935 ? 140 : 580 }
                NumberAnimation { target: abajo; property: "opacity"; to: 1; duration: 240; easing.type: Easing.OutCubic } }
        }
    }
    function entraYa() {
        if (!entra.running || quieto_) return
        raiz.opacity = 0; cabeza.opacity = 0; centro.opacity = 0; abajo.opacity = 0; baja.y = u(18)
        entra.restart(); primerGolpe.restart()
    }
    // «Volver al inicio»: la pantalla se funde y baja un poco; después Python vuelve al Inicio
    SequentialAnimation {
        id: salida
        ScriptAction { script: raiz._volvio = false }
        ParallelAnimation {

            // (24-dic, mejora 2935) responde al clic desde el primer cuadro (con InCubic, a los 0,13 s aún no se notaba nada)
            NumberAnimation { target: raiz; property: "opacity"; to: 0; duration: raiz.quieto_ ? 0 : (raiz.p2935 ? 160 : 200)
                easing.type: raiz.p2935 ? Easing.OutCubic : Easing.InCubic }
            NumberAnimation { target: baja; property: "y"; to: raiz.quieto_ ? 0 : raiz.u(14); duration: raiz.quieto_ ? 0 : (raiz.p2935 ? 160 : 220)
                easing.type: raiz.p2935 ? Easing.OutCubic : Easing.InCubic }
            // (la última: con un tirón, el aviso salía antes de que las otras dos pusieran al día la opacidad)
            SequentialAnimation { PauseAnimation { duration: raiz.p2935 && !raiz.quieto_ ? 105 : 0 }
                ScriptAction { script: if (raiz.p2935 && !raiz.quieto_) raiz._vuelveYa() } }
        }
        ScriptAction { script: { raiz._vuelveYa(); restaurar.restart() } }
    }
    // (mejora 2935) el Inicio empieza a llegar cuando esta ya casi no se ve, no después (quedaban 0,25 s de negro). Una sola vez
    property bool _volvio: false
    function _vuelveYa() { if (!_volvio) { _volvio = true; volverClic() } }
    Timer { id: restaurar; interval: 400; onTriggered: { raiz.opacity = 1; baja.y = 0 } }
    function volverAlInicio() { salida.restart() }           // (los botones del final; las pruebas la llaman)

    // cada cambio de paso es un MOMENTO: la escena da una patada, una ola de luz cruza el muro y el paso pasa en grande, con su
    // icono haciendo su gesto (algo más de un segundo)
    property real patada: 0
    // (25-dic, la persona: «menos texto y más motions») al terminar, las tomas se juntan en el video (EscenaAviso «une») y de ahí crece el
    // grande. Con el mosaico del día (ArmadoFinal.conDia) ya nace de sus cuadros: ese se queda como está
    property real estrena: 1                 // 0 = juntándose · 1 = el video ya está
    property bool juntando: false
    readonly property int juntaMs: 1500
    function juntaria() {
        var n = 0
        for (var i = 0; i < versiones.length; i++) if (versiones[i].estado !== "error") n++
        return vivo && n > 0 && !(escFinal.item && escFinal.item.conDia)
    }
    function _junta() {
        if (!juntaria()) { juntando = false; estrena = 1; return false }
        titular.calla(); juntando = true; estrena = 0; juntaA.restart(); return true
    }
    SequentialAnimation { id: juntaA
        PauseAnimation { duration: raiz.juntaMs }
        NumberAnimation { target: raiz; property: "estrena"; from: 0; to: 1; duration: 620; easing.type: Easing.OutBack; easing.overshoot: 0.9 }
        ScriptAction { script: raiz.juntando = false } }
    onRepetirFinal: _junta()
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
    Timer { id: primerGolpe; interval: raiz.p2935 ? 260 : 520; onTriggered: raiz.golpe() }      // cuando el astrolabio ya se deshizo
    function golpe() {
        if (!vivo) return
        patadaA.restart()
        if (final === "ok" || final === "aviso") { if (!_junta()) titular.decir("", qsTr("Listo")) }
        else if (final === "" && pasoActivo) titular.decir(pasoActivo.clave, pasoActivo.nombre || "")
    }
    onEscenaChanged: {
        if (turno === "micro" && !(mModo === "juicio" && escena === "armar")) _olear()
        var otro = final !== "" ? "final" : pasoActivo ? pasoActivo.clave : ""      // de los videos a la IA es el MISMO paso
        if (otro === _pasoDicho) return
        _pasoDicho = otro
        if (entradaMs > 0 && Date.now() - entradaMs > 900) Qt.callLater(golpe)
    }
    onVecesListoChanged: if (vivo && recienListo !== "" && final === "") titular.decir("", nombreVersion(recienListo))

    // ================================================================== ARRIBA: el evento, el paso, el % de todo, el tiempo y «Cancelar»
    // (24-dic, la persona, por tercera vez: «sin tanto texto que abruma; en vez de texto, motion graphics») Cinco cosas y ninguna frase:
    // el aro que se llena con su %, el paso en una palabra con su icono vivo (PasoVivo.qml), la línea que va de ahora a la bandera
    // —encima, lo que falta; al final, la hora— y la «x» que cancela. Lo que hace en ese momento lo enseña la escena. En la ventana
    // «ancha» van en una columna a la izquierda; en las demás, en una franja arriba
    Item {
        id: cabeza
        readonly property bool col: raiz.ancha
        readonly property bool fin: raiz.final === "ok" || raiz.final === "aviso"
        readonly property real xT: raiz.u(col ? 58 : 206)          // donde empiezan las letras
        width: col ? raiz.u(322) : parent.width
        height: col ? abajo.y : raiz.u(146)

        Cruce {      // (9-dic, propuesta 3) cruza y el interletrado se abre un instante
            x: cabeza.xT; y: raiz.u(cabeza.col ? 26 : 30); width: raiz.u(cabeza.col ? 240 : 320)
            texto: raiz.evento.toUpperCase()
            tinta: raiz.gris; tam: raiz.u(15); espacio: raiz.u(3); abre: true; viaje: raiz.u(5); ajusta: true; minimo: raiz.u(11)
        }

        // ---- el aro: el % de todo (el mismo aro de las tarjetas y de la barra; al terminar se cierra con su palomita)
        Item {
            id: dial
            x: raiz.u(56); y: raiz.u(cabeza.col ? 68 : 18); width: raiz.u(cabeza.col ? 212 : 112); height: width
            // (9-dic, propuesta 8) al cruzar 25, 50 y 75 % da un latido
            readonly property int cuarto: Math.floor(Math.min(0.999, raiz.progreso) * 4)
            onCuartoChanged: if (raiz.vivo && !raiz.rindiendo && cuarto > 0 && raiz.final === "") latidoD.restart()
            SequentialAnimation { id: latidoD
                NumberAnimation { target: dial; property: "scale"; to: 1.035; duration: 130; easing.type: Easing.OutCubic }
                NumberAnimation { target: dial; property: "scale"; to: 1; duration: 340; easing.type: Easing.OutBack } }
            // (9-dic, propuesta 10) más de 20 s sin avance: respira con el reloj de un segundo (se ve vivo sin fingir avance)
            property double ultimoAvance: Date.now()
            readonly property bool parado: raiz.final === "" && raiz.vivo && !raiz.rindiendo && raiz.ahoraMs - ultimoAvance > 20000
            Aro {
                id: aroD
                anchors.fill: parent; grosor: Math.max(3, dial.width * 0.045)
                // (22-dic, regla 23) mientras DaVinci renderiza el % cambia cada segundo: salta (animado pedía 40 c/s todo el render)
                vivo: raiz.vivo && !raiz.rindiendo
                estado: raiz.final === "error" ? "mal" : cabeza.fin ? "listo" : "va"; f: raiz.progreso
                bien: raiz.final === "aviso" ? raiz.oro : "#5CD69A"           // salieron, pero no todos: de oro
                opacity: dial.parado ? (Math.floor(raiz.ahoraMs / 1000) % 2 ? 0.66 : 1) : 1
                Behavior on opacity { enabled: raiz.vivo; NumberAnimation { duration: 1000 } }
            }
            // (9-dic, propuesta 9) la punta: brilla cuando el avance se acaba de mover
            Item {
                id: puntaD
                anchors.fill: parent; rotation: 360 * aroD._f
                visible: raiz.final === "" && aroD._f > 0.004
                property real brilla: 0
                NumberAnimation { id: apagaPunta; target: puntaD; property: "brilla"; from: 1; to: 0; duration: 1300; easing.type: Easing.OutCubic }
                Connections { target: raiz
                    function onProgresoChanged() { dial.ultimoAvance = Date.now(); if (raiz.vivo && !raiz.rindiendo) { apagaPunta.restart(); correD.da() } } }
                RectangularShadow { x: (parent.width - width) / 2; y: aroD.grosor / 2 - height / 2; width: aroD.grosor * 1.4; height: width; radius: width / 2
                    blur: aroD.grosor * (1.6 + 1.6 * puntaD.brilla); color: Qt.rgba(1, 0.78, 0.36, 0.4 + 0.5 * puntaD.brilla) }
                Rectangle { x: (parent.width - width) / 2; y: aroD.grosor / 2 - height / 2; width: aroD.grosor * (1.15 + 0.35 * puntaD.brilla); height: width; radius: width / 2; color: "#FFF8E8" }
            }
            Item {                               // (29-dic, 3260) y una luz recorre lo que lleva, del principio a la punta
                id: correD
                property real q: 1
                property double _t: 0
                function da() { var d = Date.now(); if (!raiz.p3260 || d - _t < 4000 || aroD._f < 0.05) return; _t = d; correA.restart() }
                NumberAnimation { id: correA; target: correD; property: "q"; from: 0; to: 1; duration: 1200; easing.type: Easing.InOutQuad }
                readonly property real arcoD: 360 * aroD._f * q
                anchors.fill: parent; rotation: arcoD; visible: q < 1 && raiz.final === "" && raiz.vivo; opacity: Math.sin(Math.PI * Math.min(1, q * 1.08))
                Arco { anchors.fill: parent; grosor: aroD.grosor; color: "#FFF8E8"; barrido: Math.min(46, correD.arcoD); inicio: -90 - barrido }
            }
            Row {
                anchors.centerIn: parent; spacing: dial.width * 0.015
                visible: raiz.final === ""
                ArmadoNumero { id: pctN; valor: Math.round(100 * raiz.progreso); vivo: raiz.vivo && !raiz.rindiendo
                    color: raiz.blanco; font.family: raiz.familia; font.pixelSize: Math.round(dial.width * 0.35); font.weight: Font.Bold }
                Text { y: pctN.font.pixelSize * 0.27; text: "%"; color: raiz.gris; font.family: raiz.familia; font.pixelSize: Math.round(pctN.font.pixelSize * 0.42); font.weight: Font.DemiBold }
            }
        }

        // ---- el paso: su icono, que hace su gesto, y una palabra
        PasoVivo {
            id: iconoPaso
            x: cabeza.xT; y: raiz.u(cabeza.col ? 306 : 60); width: raiz.u(44); height: width
            paso: raiz.pasoActivo ? raiz.pasoActivo.clave : "analizar"; tono: raiz.oro
            visible: raiz.final === ""; vivo: raiz.vivo; corre: raiz.rindiendo ? raiz.progreso : -1
            Pista { texto: raiz.ahora }
        }
        Cruce {      // (9-dic, propuestas 1 y 12) el viejo SALE antes de que entre el nuevo; el rojo llega con fundido
            id: tituloPaso
            x: cabeza.xT + (raiz.final === "" ? raiz.u(56) : 0); y: raiz.u(cabeza.col ? 305 : 55)
            Behavior on x { enabled: raiz.vivo; NumberAnimation { duration: 380; easing.type: Easing.OutCubic } }
            width: raiz.u(cabeza.col ? 246 : 330) - (x - cabeza.xT)
            texto: raiz.tituloAhora
            ajusta: true; minimo: raiz.u(24); viaje: raiz.u(10); dura: 380
            tinta: raiz.final === "error" ? "#FF8A80" : raiz.blanco
            Behavior on tinta { enabled: raiz.vivo; ColorAnimation { duration: 300 } }
            tam: raiz.u(cabeza.col ? 34 : 38); peso: Font.Bold
        }
        Text {       // el final con algo pendiente («3 de 4 videos salieron») no se queda sin palabras
            visible: raiz.final === "aviso" && text !== ""
            x: cabeza.xT; y: raiz.u(cabeza.col ? 352 : 104); width: raiz.u(cabeza.col ? 240 : 330); elide: Text.ElideRight
            text: raiz.finalTexto; color: raiz.oro; font.family: raiz.familia; font.pixelSize: raiz.u(17); font.weight: Font.DemiBold
        }

        // ---- el tiempo, dibujado: el punto es ahora, la bandera es el final. Encima, lo que falta; junto a la bandera, la hora
        Item {
            id: tiempoD
            // de «Listo a las <b>15:50</b> · <span>falta 1 h 47 min</span>» (trailer_xv._poner_eta) salen la hora y lo que falta
            readonly property var hm: /<b>(\d{1,2}:\d{2})<\/b>/.exec(raiz.eta)
            readonly property var fm: /<span[^>]*>([^<]*)<\/span>/.exec(raiz.eta)
            readonly property string hora: hm ? hm[1] : ""
            readonly property string falta: fm ? fm[1].replace(/^\D+/, "").replace(/(\d+ h \d+) min$/, "$1") : /^Terminando/.test(raiz.eta) ? "< 1 min"
                                             : /tardando más/.test(raiz.eta) ? qsTr("tarda más") : ""
            x: cabeza.col ? cabeza.xT : Math.max(raiz.u(560), Math.round((parent.width - width) / 2)); y: raiz.u(cabeza.col ? 384 : 42)
            width: raiz.u(cabeza.col ? 226 : 290); height: raiz.u(66)
            opacity: raiz.eta !== "" && raiz.final !== "error" ? 1 : 0
            Behavior on opacity { enabled: raiz.vivo; NumberAnimation { duration: 260 } }
            visible: opacity > 0.01
            // (9-dic, propuestas 4-6) la hora se tiñe al moverse: oro si se adelanta, naranja si se atrasa
            property color tinteHora: raiz.blanco
            property string _horaAntes: ""
            function _min(h) { var p = h.split(":"); return parseInt(p[0]) * 60 + parseInt(p[1]) }
            onHoraChanged: {
                if (raiz.vivo && !raiz.rindiendo && raiz.final === "" && hora !== "" && _horaAntes !== "") {
                    var d = _min(hora) - _min(_horaAntes)
                    if (d < -720) d += 1440; else if (d > 720) d -= 1440
                    if (d !== 0) { tinteHora = d < 0 ? raiz.oro : "#E8935A"; vuelveHora.restart() }
                }
                if (hora !== "") _horaAntes = hora
            }
            SequentialAnimation { id: vuelveHora
                PauseAnimation { duration: 420 }
                ColorAnimation { target: tiempoD; property: "tinteHora"; to: raiz.blanco; duration: 700 } }
            property real pasa: 1            // al bajar lo que falta, una chispa corre de ahora a la bandera
            onFaltaChanged: if (raiz.vivo && !raiz.rindiendo && falta !== "") corrida.restart()
            NumberAnimation { id: corrida; target: tiempoD; property: "pasa"; from: 0; to: 1; duration: 1100; easing.type: Easing.InOutQuad }
            readonly property real fin: cabeza.fin ? 1 : 0

            Text { id: faltaT; text: tiempoD.falta; color: raiz.blanco; font.family: raiz.familia; font.pixelSize: raiz.u(26); font.weight: Font.DemiBold; font.features: ({ "tnum": 1 }) }
            Item {
                id: via
                y: raiz.u(50); width: tiempoD.width - (tiempoD.hora !== "" ? horaT.implicitWidth + raiz.u(8) : 0) - raiz.u(28)
                readonly property int n: Math.max(4, Math.floor((width - raiz.u(16)) / raiz.u(10)))
                Rectangle { width: raiz.u(10); height: width; radius: width / 2; y: -height / 2; color: raiz.oro }
                Repeater {
                    model: via.n
                    Rectangle {
                        readonly property real cerca: Math.max(0, 1 - Math.abs((index + 0.5) / via.n - tiempoD.pasa * 1.3) * 6)
                        x: raiz.u(17) + index * (via.width - raiz.u(20)) / via.n; width: raiz.u(4); height: width; radius: width / 2; y: -height / 2
                        color: cerca > 0.02 || tiempoD.fin ? raiz.oro : "#F4F5F5"; opacity: tiempoD.fin ? 0.9 : 0.26 + 0.74 * cerca; scale: 1 + 0.5 * cerca
                    }
                }
            }
            Image {
                id: banderaT
                x: via.width + raiz.u(4); y: via.y - height * 0.88; width: raiz.u(23); height: width       // clavada al final de la línea
                source: "image://icono/bandera/E2B04F/" + Math.max(8, width); sourceSize: Qt.size(width * 2, height * 2); smooth: true
                transformOrigin: Item.BottomLeft; rotation: 9 * Math.sin(Math.PI * 3 * tiempoD.pasa) * Math.max(0, 1 - Math.abs(tiempoD.pasa - 0.9) * 5)
            }
            Text { id: horaT; anchors.right: parent.right; y: via.y - height / 2 - raiz.u(1); text: tiempoD.hora; color: tiempoD.tinteHora
                font.family: raiz.familia; font.pixelSize: raiz.u(22); font.weight: Font.Bold; font.features: ({ "tnum": 1 }) }
            Pista { texto: raiz.eta.replace(/<[^>]+>/g, "").replace(/\s+/g, " ").trim() }
        }

        // ---- «Cancelar»: una «x» redonda (al pulsar, Python pregunta con todas sus letras). Al terminar se va: abajo del cuadro quedan
        //      los dos botones
        Item {
            id: botonCancelar
            x: cabeza.col ? raiz.u(56) : parent.width - width - raiz.u(56)
            y: cabeza.col ? cabeza.height - height - raiz.u(16) : raiz.u(50)
            width: raiz.u(46); height: width
            visible: opacity > 0.01
            opacity: raiz.final !== "" ? 0 : raiz.cancelarActivo ? 1 : 0.7
            Behavior on opacity { NumberAnimation { duration: 220 } }
            scale: zonaC.pressed ? 0.94 : zonaC.containsMouse && raiz.cancelarActivo ? 1.05 : 1
            Behavior on scale { NumberAnimation { duration: zonaC.pressed ? 90 : 300; easing.type: zonaC.pressed || raiz.quieto_ ? Easing.OutQuad : Easing.OutBack; easing.overshoot: 2.2 } }
            activeFocusOnTab: raiz.cancelarActivo && raiz.final === ""
            Accessible.role: Accessible.Button; Accessible.name: raiz.cancelarTexto
            function pulsar() { if (!raiz.cancelarActivo || raiz.final !== "") return; if (!raiz.vivo) raiz.cancelarClic(); else if (!confirmaCancelar.running) confirmaCancelar.restart() }
            Keys.onReturnPressed: pulsar()
            Keys.onSpacePressed: pulsar()
            Anillo { de: botonCancelar }
            Vidrio { anchors.fill: parent; radio: height / 2; tinteA: 0.07
                encima: zonaC.containsMouse && raiz.cancelarActivo; apretado: zonaC.pressed }
            // (9-dic, propuesta 11) al apretar se llena de rojo y avisa a Python; el rojo se va solo (Python pregunta antes de
            // cancelar de verdad)
            Rectangle {
                id: llenaCancelar
                property real f: 0
                anchors.centerIn: parent; width: parent.width * f; height: width; radius: width / 2; color: raiz.rojo
                opacity: 0.85 * Math.min(1, f * 3); visible: f > 0.01
                SequentialAnimation { id: confirmaCancelar
                    NumberAnimation { target: llenaCancelar; property: "f"; from: 0; to: 1; duration: 240; easing.type: Easing.OutCubic }
                    ScriptAction { script: raiz.cancelarClic() }
                    PauseAnimation { duration: 500 }
                    NumberAnimation { target: llenaCancelar; property: "f"; to: 0; duration: 380; easing.type: Easing.InCubic } }
            }
            Image { anchors.centerIn: parent; width: raiz.u(20); height: width; visible: raiz.cancelarActivo
                source: "image://icono/x/F4F5F5/" + Math.max(8, width); sourceSize: Qt.size(width * 2, height * 2); smooth: true }
            Aro { anchors.centerIn: parent; width: raiz.u(24); height: width; visible: !raiz.cancelarActivo && raiz.final === ""; estado: "va"; f: -1; vivo: raiz.vivo }     // «Cancelando…»
            MouseArea { id: zonaC; anchors.fill: parent; hoverEnabled: true
                enabled: raiz.cancelarActivo && raiz.final === ""; cursorShape: Qt.PointingHandCursor
                onClicked: botonCancelar.pulsar() }
        }

        // ---- lo que va encontrando, seis como mucho (cifras grandes y pocas): en la «ancha», bajo la hora (en las demás, bajo los
        //      videos). Un aviso les pide sitio un rato
        Insignias {
            visible: cabeza.col
            opacity: raiz.yaConCifras ? 0 : 1; Behavior on opacity { NumberAnimation { duration: 260; easing.type: Easing.OutCubic } }
            readonly property real techo: raiz.u(484)
            x: cabeza.xT; y: techo + (avisoN.visible ? (avisoN.height + raiz.u(16)) * avisoN.f : 0); width: raiz.u(240)
            lista: cabeza.col ? raiz.insignias : []
            filas: Math.max(0, Math.min(3, Math.floor((botonCancelar.y - raiz.u(14) - techo - (avisoN.visible ? avisoN.height + raiz.u(16) : 0)) / paso)))
            tam: raiz.u(28); letra: raiz.familia; vivo: raiz.vivo && !raiz.rindiendo
            viene: Qt.point(raiz.u(300), -raiz.u(70))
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
            width: raiz.alta ? parent.width : lado.x - raiz.u(26)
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
                                    Image { anchors.centerIn: parent; width: 34; height: 34; smooth: true
                                        source: "image://icono/" + (raiz.iconoMotivo[raiz.letraDe(model.motivo)] || "x") + "/FF8A7A/34"; sourceSize: Qt.size(68, 68) }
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
                                    y: raiz.mix(gyA, 582 - (i % 3) * 5, alMazo) + 760 * cae * cae
                                    width: raiz.mix(132, 88, alMazo); height: raiz.mix(88, 59, alMazo)
                                    rotation: (raiz.ruido(i) > 0.5 ? 55 : -55) * cae + (raiz.ruido(i + 40) - 0.5) * 22 * alMazo
                                    opacity: entro * (1 - cae) * (1 - raiz.seg(alMazo, 0.7, 1))
                                    visible: nombre !== "" && opacity > 0.01
                                    z: cae > 0 ? 40 : pop > 0.01 ? 20 : 1
                                    scale: (0.82 + 0.18 * entro) + 0.07 * pop + 0.05 * raiz.golpeMuro * (0.5 + 0.5 * Math.sin((i % 8) * 0.9 + Math.floor(i / 8) * 0.5 + raiz.eqT * 3))
                                    transform: Rotation { origin.x: tes.width / 2; origin.y: tes.height / 2; axis { x: 0; y: 1; z: 0 } angle: tes.giro }
                                    // (5-dic) esquinas curvas SIN máscara: la imagen va 2 px adentro y el marco opaco, de
                                    // 2,5 px y radio 6,5, tapa sus cuatro esquinas (vale mientras radio de adentro <= 2,4 x marco)
                                    Rectangle { anchors.fill: parent; anchors.margins: -5; radius: 11; color: "#000000"; opacity: 0.4 }
                                    Rectangle { anchors.fill: parent; radius: 6.5; color: "#121618" }
                                    Image { anchors.centerIn: parent; width: 26; height: 26; visible: imgT.status !== Image.Ready; opacity: 0.16; smooth: true
                                        source: "image://icono/" + (/\.(jpe?g|png|heic)$/i.test(tes.nombre) ? "foto" : "video") + "/FFFFFF/26"; sourceSize: Qt.size(52, 52) }
                                    Image { id: imgT; anchors.fill: parent; anchors.margins: 2; source: tes.url; fillMode: Image.PreserveAspectCrop
                                        asynchronous: true; sourceSize: Qt.size(264, 176) }
                                    Rectangle { anchors.fill: parent; anchors.margins: 2; color: "#C40F1113"; visible: tes.juicioV === "fuera" }
                                    // por qué cae: el icono de su motivo, en su medalla roja
                                    Rectangle {
                                        visible: tes.juicioV === "fuera"; anchors.centerIn: parent; width: 42; height: 42; radius: 21
                                        color: "#D91A0A08"; border.width: 2; border.color: raiz.rojo; opacity: 1 - tes.alMazo; scale: Math.min(1.1, tes.pastilla)
                                        Image { anchors.centerIn: parent; width: 22; height: 22; smooth: true; sourceSize: Qt.size(44, 44)
                                            source: parent.visible ? "image://icono/" + (raiz.iconoMotivo[raiz.letraDe(tes.motivoV)] || "x") + "/FF8A7A/22" : "" }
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
                                    // lo que se midió de ella: un nivel que sube (24-dic: eran treinta cifras a la vez); la que sirve, su palomita
                                    Rectangle {
                                        visible: tes.nitV >= 0 && tes.juicioV !== "fuera"
                                        x: parent.width - 14; y: 8; width: 6; height: 30; radius: 3; color: "#99080B0C"; opacity: 1 - tes.alMazo
                                        Rectangle { anchors.bottom: parent.bottom; width: parent.width; radius: 3; color: raiz.oro
                                            height: Math.max(width, parent.height * Math.min(100, tes.nitV) / 100 * Math.min(1, tes.pastilla)) }
                                    }
                                    Rectangle {
                                        visible: tes.juicioV === "sirve" && tes.nitV < 0
                                        x: parent.width - width - 7; y: 7; width: 22; height: 22; radius: 11; color: raiz.oro
                                        scale: tes.pastilla; opacity: 1 - tes.alMazo     // en el mazo, sin pastilla
                                        Image { anchors.centerIn: parent; width: 13; height: 13; source: "image://icono/check/101214/26" }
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
                                        Image { anchors.centerIn: parent; width: 12; height: 12; source: "image://icono/brillo/101214/24" }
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
                            Repeater {
                                model: dia.lista.length
                                Item {
                                    readonly property var it: dia.lista[index]
                                    readonly property real k: raiz.oc(raiz.seg(dia.e, 0.12 + 0.2 * index, 0.5 + 0.2 * index))
                                    readonly property color tinta: raiz.coloresMomento[it.n] || raiz.coloresCap[(index + 1) % 4]
                                    x: dia.width * it.x + (index > 0 ? 6 : 0); y: 22
                                    width: dia.width * it.w - (index > 0 ? 6 : 0); height: 56
                                    opacity: Math.min(1, k * 1.6)
                                    Row { spacing: 8; transform: Translate { y: 6 * (1 - k) }
                                        Image { width: 16; height: 16; anchors.verticalCenter: parent.verticalCenter; smooth: true; sourceSize: Qt.size(32, 32)
                                            source: "image://icono/" + ({ "MAQUILLAJE": "pincel", "IGLESIA": "iglesia", "FIESTA": "fiesta" }[it.n] || "reloj") + "/F4F5F5/16" }
                                        Text { text: it.m.desde || ""; color: raiz.blanco; font.family: raiz.familia; font.pixelSize: 15; font.weight: Font.DemiBold; font.features: ({ "tnum": 1 }) }
                                    }
                                    Rectangle { y: 22; width: parent.width; height: 6; radius: 3; color: "#1A1E20" }
                                    Rectangle { y: 22; width: parent.width * k; height: 6; radius: 3; color: tinta }
                                    // el punto que corre por la barra mientras crece
                                    Rectangle { x: parent.width * k - 5; y: 20; width: 10; height: 10; radius: 5; color: raiz.blanco
                                        opacity: Math.sin(Math.PI * k) * 0.9; visible: opacity > 0.02 }
                                }
                            }
                        }
                        // ---- MICROANÁLISIS: la toma de ahora en grande, y encima lo que se MIDIÓ de ella, dibujado (600 x 400 a 1,3 veces).
                        //      (24-dic, la persona: «menos texto, motion graphics») sin su ficha —nombre, cámara, diafragma, «archivo 9 de
                        //      50»—: la nitidez y la luz son dos niveles, el motivo es su icono y lo que dice la IA, una frase corta
                        Item {
                            id: micro
                            x: 185; y: 74; width: 600; height: 400; scale: 1.3; transformOrigin: Item.TopLeft
                            opacity: raiz.microVis
                            visible: opacity > 0.01
                            // (9-dic, propuestas 52 y 53) nace de SU tesela del muro y al cerrarse se encoge hasta ella
                            transform: Scale {
                                origin.x: micro.casilla >= 0 ? (17 + (micro.casilla % 8) * 140 + 66 - micro.x) / 1.3 : 300
                                origin.y: micro.casilla >= 0 ? (muro.y0 + Math.floor(micro.casilla / 8) * 96 + 44 - micro.y) / 1.3 : 200
                                xScale: raiz.mix(micro.casilla >= 0 ? 0.16 : 0.92, 1, raiz.oc(raiz.microVis)); yScale: xScale }
                            // (7-dic) también en el análisis: el repaso dice «fuera: motivo» con las reglas de las fotos
                            readonly property bool fuera: raiz.mVeredicto === "fuera" && (raiz.mModo === "juicio" || raiz.mModo === "analiza")
                            readonly property string url: raiz.fotoDe(raiz.mNombre)
                            function numero(re) { var m = re.exec(raiz.mFicha); return m ? parseInt(m[1]) : -1 }
                            readonly property int minimo: numero(/(?:^| · )m[ií]n (\d+) %/)
                            readonly property int luz: numero(/(?:^| · )luz (\d+) %/)
                            // lo que la IA dice de la toma: una frase de siete palabras como mucho, sin cortar ninguna
                            readonly property string dicho: {
                                if (raiz.mModo !== "ia" || (fin && fin.lento)) return ""         // (la cámara lenta la cuenta su tira)
                                var p = raiz.mTexto.replace(/^Ve: /, "").replace(/[.;:]+$/, "").split(/\s+/)
                                return p.length <= 7 ? p.join(" ") : p.slice(0, 7).join(" ").replace(/[,.;:]+$/, "").replace(/( (de|del|la|el|los|las|un|una|y|en|a|al|con|por|para|que|su|sus))+$/i, "")
                            }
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
                            property real masF: 1             // (propuesta 54) «+N»: las limpias que van directo al muro
                            property int masN: 0
                            // ---- (5-dic) el PORQUÉ del veredicto: la tira de la toma con sus pedazos y la cabeza que la lee
                            readonly property bool juicio: raiz.mModo === "juicio"
                            readonly property bool esFoto: juicio && raiz.mTipo === "foto"
                            property var tramos: []           // los pedazos de la toma, a escala (raiz.tramosDe)
                            property var motivos: []          // [{c, s}] lo que queda fuera, sumado por motivo, de más a menos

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

                            onBajoChanged: {
                                if (bajo !== "") fxLetra = bajo
                                if (!capaMuro.vivo) { fx = bajo !== "" ? 1 : 0; return }
                                fxA.stop(); fxA.to = bajo !== "" ? 1 : 0; fxA.start()
                            }
                            NumberAnimation { id: fxA; target: micro; property: "fx"; duration: 150; easing.type: Easing.OutCubic }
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
                                tramos = ts; motivos = ms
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
                                        Text { id: lblF; anchors.centerIn: parent; text: raiz.mQuien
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
                                        Rectangle { x: 11; y: parent.height - 39; width: 28; height: 28; radius: 14; color: raiz.oro
                                            Palomita { anchors.centerIn: parent; width: 16; height: 16; tinta: "#101214"; t: gemela.k } }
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
                                    // ---- (5-dic) qué pasa en ESTE pedazo: el icono de su motivo, mientras la cabeza lo lee
                                    Rectangle {
                                        visible: micro.juicio && micro.fx > 0.01 && micro.fxLetra !== "" && micro.sello < 0.5
                                        x: 16; y: 16; width: 44; height: 44; radius: 22; scale: 0.6 + 0.4 * micro.fx
                                        color: "#E61A0A08"; border.width: 2; border.color: raiz.rojo; opacity: micro.fx
                                        Image { anchors.centerIn: parent; width: 24; height: 24; smooth: true; sourceSize: Qt.size(48, 48)
                                            source: parent.visible ? "image://icono/" + (raiz.iconoMotivo[micro.fxLetra] || "x") + "/FF8A7A/24" : "" }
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
                                // imagen de la toma: tres puntos que laten (solo mientras se ve)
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
                                // el sello de la descartada: el icono de su motivo, que cae como un tampón
                                Rectangle {
                                    visible: micro.fuera && micro.sello > 0 && micro.rompe < 1
                                    anchors.centerIn: parent; width: 132; height: 132; radius: 66; rotation: -10
                                    color: "#D01A0A08"; border.width: 5; border.color: raiz.rojo
                                    scale: raiz.mix(2, 1, micro.sello); opacity: micro.sello * (1 - micro.rompe)
                                    Image { anchors.centerIn: parent; width: 68; height: 68; smooth: true; sourceSize: Qt.size(136, 136)
                                        source: parent.visible ? "image://icono/" + (raiz.iconoMotivo[micro.letra] || "x") + "/E5534B/68" : "" }
                                }
                            }

                            // (9-dic, propuesta 54) con prisa, las tomas limpias van directo al muro: cuántas
                            Row {
                                x: 600 - width; y: 412 - 8 * raiz.oc(raiz.seg(micro.masF, 0, 0.25)); spacing: 6
                                visible: micro.masF < 1 && micro.masN > 0
                                opacity: raiz.seg(micro.masF, 0, 0.15) * (1 - raiz.seg(micro.masF, 0.72, 1))
                                Palomita { width: 14; height: 14; anchors.verticalCenter: parent.verticalCenter; tinta: raiz.oro }
                                Text { text: "+" + micro.masN; color: raiz.oro; font.family: raiz.familia; font.pixelSize: 16; font.weight: Font.Bold }
                            }
                            // ================= encima de la foto: lo que se midió, lo que dijo la IA y el veredicto
                            Item {
                                width: 600; height: 400
                                opacity: micro.rompe > 0 ? 1 - micro.rompe : 1
                                Rectangle { y: 270; width: 600; height: 130; radius: 14; visible: medidas.visible || dichoT.visible || finV.visible
                                    gradient: Gradient { GradientStop { position: 0; color: "#00080B0C" } GradientStop { position: 1; color: "#E6080B0C" } } }
                                // al analizarla: la nitidez (con la raya de lo que pide el armado) y la luz, dos niveles que suben
                                Column {
                                    id: medidas
                                    x: 54; y: 332; spacing: 10; visible: raiz.mModo === "analiza" && micro.nit >= 0
                                    Nivel { icono: "enfoque"; valor: micro.nit; minimo: micro.minimo; entra: micro.mide
                                        malo: micro.fuera || (micro.minimo >= 0 && micro.nit < micro.minimo) }
                                    Nivel { icono: "sol"; valor: micro.luz; entra: micro.mide; visible: micro.luz >= 0; oro: false }
                                }
                                // lo que la IA dice de ella, como un subtítulo
                                Text {
                                    id: dichoT
                                    x: 30; width: 540; y: finV.visible ? 304 : 344; visible: micro.dicho !== ""
                                    horizontalAlignment: Text.AlignHCenter; elide: Text.ElideRight; text: micro.dicho
                                    opacity: raiz.seg(micro.mide, 0.1, 0.6); transform: Translate { y: 10 * (1 - raiz.oc(raiz.seg(micro.mide, 0.1, 0.7))) }
                                    color: raiz.blanco; font.family: raiz.familia; font.pixelSize: 19; font.weight: Font.DemiBold
                                }
                                // ---- (8-dic) DE PRINCIPIO A FIN: la tira de la toma con un punto por cada cuadro que la IA grande miró (rojo el
                                //      que no sirve), los corchetes sobre el tramo que sirve y cuánto emociona, en estrellas
                                Item {
                                    id: finV
                                    visible: micro.fin !== null
                                    x: 30; y: 340; width: 540; height: 50
                                    readonly property var f: micro.fin || ({ "c": [], "d": 0, "a": 0, "b": 0, "e": 0, "v": "", "p": "", "k": "", "f": "" })
                                    readonly property int n: f.c.length
                                    readonly property real dur: Math.max(0.1, f.d, n > 0 ? f.c[n - 1].t : 0)
                                    readonly property real lectura: raiz.seg(micro.lee, 0, 0.55)
                                    // (17-dic, mejora 2343) la revisión de la cámara lenta usa esta misma tira: los puntos rojos
                                    // son lo sucio (de espaldas, algo delante, borrosa), el oro el tramo limpio más largo
                                    readonly property bool lento: !!f.lento
                                    readonly property bool mala: f.v === "mala" || (lento && (f.l || 0) < 2)
                                    Rectangle { y: 15; width: parent.width; height: 4; radius: 2; color: "#40FFFFFF" }
                                    Rectangle { y: 14; height: 6; radius: 3; color: raiz.oro; opacity: 0.7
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
                                }
                                Row {                            // cuánto emociona (1-5)
                                    x: 54; y: 26; spacing: 5; visible: finV.visible && finV.f.e > 0
                                    Repeater { model: finV.f.e
                                        Image { width: 22; height: 22; smooth: true; source: "image://icono/estrella/E2B04F/22"; sourceSize: Qt.size(44, 44)
                                            scale: raiz.ob(raiz.seg(micro.lee, 0.7 + 0.035 * index, 0.82 + 0.035 * index)) } }
                                }
                                // el veredicto, en el aro de siempre: la palomita o la cruz
                                Aro {
                                    x: 504; y: 28; width: 46; height: 46; vivo: capaMuro.vivo
                                    readonly property bool hay: finV.visible ? finV.f.v !== "" || finV.lento : raiz.mModo === "juicio" || (raiz.mModo === "analiza" && micro.fuera)
                                    readonly property bool ya: finV.visible ? micro.lee > 0.82 : micro.juicio ? micro.aguja > 0.9 || !micro.cuenta && micro.mide > 0.5 : micro.fx > 0.5
                                    visible: hay && micro.sello < 0.5
                                    estado: !ya ? "va" : (finV.visible ? finV.mala : micro.fuera) ? "mal" : "listo"
                                    f: finV.visible ? micro.lee : micro.juicio ? micro.aguja : micro.fx
                                }
                                // (7-dic) caras: cuántas hay en la foto
                                Dato { x: 22; y: 18; visible: micro.caras; icono: "personas"; valor: micro.caras ? raiz.mCaras.length : 0; tam: 30; letra: raiz.familia; vivo: capaMuro.vivo }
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
                        property string pqNombre: ""          // la toma que acaba de caer: la enseña la tarjeta de su video
                        // (9-dic, propuesta 58) dónde cayó: sus vecinas se asientan
                        property int caeFila: -1
                        property int caeJ: -1
                        property int caeId: 0
                        function cae(k, j) { caeFila = k; caeJ = j; caeId++ }
                        Connections { target: raiz; function onCapIdChanged() { capas.pqNombre = ""; capas.filasListas = 0; capas.caeFila = -1; capas.caeJ = -1 } }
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
                                    Text { x: 62; y: 20; width: capas.tilesX - 70 - (fila.c.vivo ? 18 : 0); elide: Text.ElideRight
                                        text: fila.c.t || ""
                                        color: fila.est === "hecho" ? raiz.blanco : raiz.claro
                                        Behavior on color { enabled: capas.vivo; ColorAnimation { duration: 420 } }
                                        font.family: raiz.familia; font.pixelSize: 16; font.weight: Font.DemiBold
                                        font.letterSpacing: 10 * (1 - fila.nace) }
                                    // (9-dic, propuesta 61) momento en vivo: un micrófono chico que late UNA vez al entrar
                                    Item {
                                        visible: !!fila.c.vivo; x: capas.tilesX - 24; y: 23; width: 12; height: 16
                                        scale: 1 + 0.5 * Math.sin(Math.PI * raiz.seg(fila.nace, 0.35, 1))
                                        Rectangle { x: 3; width: 6; height: 10; radius: 3; color: raiz.oro }
                                        Rectangle { x: 5.25; y: 11; width: 1.5; height: 3; color: raiz.oro }
                                        Rectangle { x: 2; y: 14; width: 8; height: 1.5; radius: 0.75; color: raiz.oro }
                                    }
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
                                            ScriptAction { script: { fila.vuelan--; capas.chispa(tc.sx + 49, fila.ys + 32); capas.pqNombre = tc.nombre; capas.cae(fila.i, tc.j) } } }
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

                            Image { x: -26; y: 13; width: 18; height: 18; smooth: true; source: "image://icono/nota/E2B04F/18"; sourceSize: Qt.size(36, 36); opacity: raiz.oc(raiz.seg(musica.e, 0, 0.25)) }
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
                        }

                        // (9-dic, propuesta 55) los planos puestos: su icono, la cifra que cuenta y su barrita
                        Item {
                            x: 1000; y: 6; width: 112; height: 34; z: 40
                            opacity: capas.planosTodos > 0 && raiz.fase === "caps" ? 1 : 0
                            Behavior on opacity { NumberAnimation { duration: 300 } }
                            visible: opacity > 0.01
                            Dato { anchors.right: parent.right; icono: "pelicula"; valor: capas.puestosTodos; tam: 22; letra: raiz.familia; vivo: capas.vivo }
                            Rectangle { y: 31; width: parent.width; height: 3; radius: 1.5; color: "#1A1E20" }
                            Rectangle { y: 31; height: 3; radius: 1.5; color: raiz.oro
                                width: parent.width * (capas.planosTodos > 0 ? Math.min(1, capas.puestosTodos / capas.planosTodos) : 0)
                                Behavior on width { enabled: capas.vivo; NumberAnimation { duration: 320; easing.type: Easing.OutCubic } } }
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
                        readonly property string nombreV: raiz.versionRender ? String(raiz.versionRender.nombre || "") + " " + raiz.etqRender : ""
                        readonly property bool esVertical: (raiz.versionRender !== null && raiz.versionRender.vertical === true) || /vertical|9:16/i.test(nombreV)
                        property real vertF: esVertical && raiz.final === "" ? 1 : 0
                        Behavior on vertF { enabled: capaCuadro.vivo; NumberAnimation { duration: 420; easing.type: Easing.InOutCubic } }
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
                            scale: (0.7 + 0.3 * capaCuadro.nace) * (1 + 0.1 * capaCuadro.crece) * raiz.mix(0.27, 1, raiz.estrena)
                            opacity: Math.min(1, capaCuadro.nace) * Math.min(1, 4 * raiz.estrena)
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
                            // el punto rojo del que graba, mientras DaVinci renderiza (su nombre y su %, en su tarjeta)
                            Rectangle { id: rec; x: 20; y: 20; width: 14; height: 14; radius: 7; color: raiz.rojo; visible: raiz.versionRender !== null && raiz.final === ""
                                property bool encendido: true
                                opacity: encendido ? 1 : 0.25
                                // (7-dic) a saltos, como el REC de una cámara: 2 cuadros por segundo y no 60
                                Timer { interval: 650; repeat: true
                                    running: capaCuadro.vivo && raiz.versionRender !== null && capaCuadro.activa
                                    onTriggered: rec.encendido = !rec.encendido
                                    onRunningChanged: rec.encendido = true } }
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
                        // (9-dic, propuesta 78) la revisión del video: una palomita por cada cosa que pasa; la que pide mirarse, con palabras
                        Row {
                            id: revisionP
                            readonly property var lista: raiz.eventos.revisiones || []
                            anchors.horizontalCenter: parent.horizontalCenter; y: 584; spacing: 9
                            opacity: lista.length > 0 && raiz.final === "" && raiz.fase === "cuadro" ? 1 : 0
                            Behavior on opacity { NumberAnimation { duration: 300 } }
                            visible: opacity > 0.01
                            Repeater {
                                model: revisionP.lista
                                Item {
                                    readonly property bool ok: modelData.ok === true
                                    width: ok ? 30 : avisoRT.width + 38; height: 30
                                    Aro { width: 30; height: 30; vivo: capaCuadro.vivo; estado: "va"; f: 1
                                        icono: parent.ok ? "" : "aviso"; Component.onCompleted: if (parent.ok) estado = "listo" }
                                    Text { id: avisoRT; visible: !parent.ok; x: 38; anchors.verticalCenter: parent.verticalCenter
                                        text: parent.ok ? "" : modelData.corto || modelData.texto || ""; width: Math.min(implicitWidth, 300); elide: Text.ElideRight
                                        color: raiz.oro; font.family: raiz.familia; font.pixelSize: 14; font.weight: Font.DemiBold }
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
                            Image { x: -34; y: -5; width: 24; height: 24; smooth: true; source: "image://icono/altavoz/F4F5F5/24"; sourceSize: Qt.size(48, 48) }
                        }
                        // (9-dic, propuesta 95) el resumen del final cuenta uno tras otro: videos, minutos y tomas usadas
                        Item {
                            id: resumenF
                            anchors.horizontalCenter: parent.horizontalCenter; y: 530; width: 800; height: 34
                            property real f: 1
                            NumberAnimation { id: resumenA; target: resumenF; property: "f"; from: 0; to: 1; duration: 2100 }
                            readonly property int videos: { var n = 0; for (var i = 0; i < raiz.versiones.length; i++) if (raiz.versiones[i].estado === "listo") n++; return n }
                            readonly property int minutos: raiz.inicio > 0 && raiz.finalDesde > raiz.inicio ? Math.max(1, Math.round((raiz.finalDesde - raiz.inicio) / 60000)) : 0
                            readonly property int tomas: raiz.tomasUsadas
                            opacity: capaCuadro.alFinal ? capaCuadro.crece : 0
                            visible: opacity > 0.01
                            Connections { target: capaCuadro; function onAlFinalChanged() { if (capaCuadro.alFinal && capaCuadro.vivo) resumenA.restart() } }
                            Row { anchors.centerIn: parent; spacing: 44
                                Dato { icono: "video"; valor: resumenF.f > 0.02 ? resumenF.videos : 0; tam: 26; letra: raiz.familia; vivo: capaCuadro.vivo; visible: resumenF.videos > 0 }
                                Dato { icono: "reloj"; valor: resumenF.f > 0.32 ? resumenF.minutos : 0; detras: " min"; tam: 26; letra: raiz.familia; vivo: capaCuadro.vivo; visible: resumenF.minutos > 0 && resumenF.minutos < 1500 }
                                Dato { icono: "pelicula"; valor: resumenF.f > 0.62 ? resumenF.tomas : 0; tam: 26; letra: raiz.familia; vivo: capaCuadro.vivo; visible: resumenF.tomas > 0 }
                            }
                        }
                        }
                        // (9-dic, propuesta 76) el cuadro del video recién listo, volando hacia su tarjeta de la derecha
                        Item {
                            visible: capaCuadro.vuela < 1 && capaCuadro.vuelaUrl !== ""
                            readonly property real k: capaCuadro.vuela
                            width: 800; height: 450
                            // (24-dic: a la altura de su tarjeta de verdad, sea cual sea la ventana)
                            readonly property real suya: ((Math.floor(capaCuadro.vuelaFila / lado.cols) + 0.5) * (lado.altoT + lado.hueco) - lado.corre - lienzo.y) / lienzo.ke - 225
                            x: raiz.mix(175, raiz.alta ? 175 : 790, k); y: raiz.mix(30, raiz.alta ? 420 : suya, k)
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
                                        text: modelData.texto || modelData.n + " " + qsTr(modelData.n === 1 ? "cosa para revisar" : "cosas para revisar")
                                        color: "#F3D58C"; font.family: raiz.familia; font.pixelSize: 15; font.weight: Font.DemiBold }
                                    MouseArea { id: zonaH; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor
                                        onClicked: raiz.abrirArchivo(modelData.ruta) }
                                }
                            }
                            BotonFinal { texto: "Abrir carpeta"; lleno: true; onClic: raiz.abrirCarpeta() }
                            Repeater { model: raiz.editarEn; BotonFinal { required property var modelData; texto: modelData[1]; onClic: raiz.editarClic(modelData[0]) } }
                            BotonFinal { texto: "Volver al inicio"; onClic: salida.restart() }
                        }
                        // el final: destello, la luz barre el cuadro y saltan chispas
                        Connections {
                            target: raiz
                            function onFinalChanged() { if ((raiz.final === "ok" || raiz.final === "aviso") && raiz.vivo) fiestaFinal.empieza() }
                            function onRepetirFinal() { if (raiz.vivo) fiestaFinal.empieza() }      // (mejora 1139)
                        }
                        SequentialAnimation {
                            id: fiestaFinal
                            function empieza() { antesFiesta.duration = raiz.juntaria() ? raiz.juntaMs : 0; restart() }
                            PauseAnimation { id: antesFiesta; duration: 0 }
                            NumberAnimation { target: destelloFinal; property: "opacity"; from: 0; to: 0.34; duration: 70; easing.type: Easing.OutQuad }
                            NumberAnimation { target: destelloFinal; property: "opacity"; to: 0; duration: 480; easing.type: Easing.OutCubic }
                            ScriptAction { script: chFinal.saltar() }
                            NumberAnimation { target: marco; property: "barre"; from: 0; to: 1; duration: 900; easing.type: Easing.InOutCubic }
                        }
                    }
                }

                // el paso, en grande, en cada cambio (24-dic: su icono hace su gesto y su nombre entra desenfocado y se cierra; antes,
                // «02 / 05», el nombre y lo que logró el de antes, en letras). Un video que ya salió: su palomita y su nombre
                Item {
                    id: titular
                    anchors.fill: parent
                    property real f: 1
                    property string paso: ""         // el que hace su gesto; "" = la palomita
                    property string grande: ""
                    readonly property real env: raiz.seg(f, 0, 0.1) * (1 - raiz.seg(f, 0.76, 1))
                    visible: f < 1
                    function calla() { pasaT.stop(); f = 1 }       // (el nombre del último video no se encima con las tomas que se juntan)
                    function decir(p, g) {
                        if (!raiz.vivo || !g) return
                        pasaT.stop(); f = 1
                        paso = p; grande = g; aroG.estado = "va"
                        f = 0; pasaT.restart(); chispaG.da()
                        if (p !== "") iconoG.gesto(); else aroG.estado = "listo"
                    }
                    NumberAnimation { id: pasaT; target: titular; property: "f"; from: 0; to: 1; duration: 1300 }
                    // (24-dic) las letras se abren solo lo que cabe: «Plantilla DaVinci» entraba con los extremos cortados a regla
                    readonly property int cuerpo: grande.length > 12 ? 78 : 104
                    TextMetrics { id: mideT; text: titular.grande; font.family: raiz.familia; font.weight: Font.Black; font.pixelSize: titular.cuerpo }
                    readonly property real abre: Math.max(0, Math.min(40, (920 - mideT.advanceWidth) / Math.max(1, grande.length)))
                    RectangularShadow { anchors.centerIn: parent; width: 900; height: 300; radius: 130; blur: 240; spread: 0
                        color: "#E6000000"; opacity: raiz.tapado ? 0 : titular.env }       // (la escena nueva ya se apaga ella: no hace falta)
                    Estallido { id: chispaG; anchors.horizontalCenter: parent.horizontalCenter; y: 251 - height / 2; width: 760; height: width; n: 26; dura: 1150; arriba: 251
                        vivo: raiz.vivo && !raiz.liviano; opacity: raiz.seg(titular.f, 0, 0.1) }
                    PasoVivo { id: iconoG; anchors.horizontalCenter: parent.horizontalCenter; y: 176; width: 150; height: 150; visible: titular.paso !== ""
                        paso: titular.paso; vivo: raiz.vivo; cada: 0; tono: raiz.oro; opacity: titular.env
                        scale: raiz.mix(0.82, 1, raiz.ob(raiz.seg(titular.f, 0, 0.26))) + 0.06 * raiz.seg(titular.f, 0.76, 1) }
                    Aro { id: aroG; anchors.horizontalCenter: parent.horizontalCenter; y: 176; width: 150; height: 150; visible: titular.paso === ""; vivo: raiz.vivo; estalla: false
                        f: 0.7; opacity: titular.env }
                    Item {
                        anchors.fill: parent
                        opacity: titular.env
                        layer.enabled: titular.visible
                        layer.effect: MultiEffect { blurEnabled: true; blurMax: 48
                            blur: (1 - raiz.oc(raiz.seg(titular.f, 0.04, 0.32))) * 0.9 + raiz.seg(titular.f, 0.78, 1) * 0.9 }
                        Text { anchors.horizontalCenter: parent.horizontalCenter; anchors.verticalCenter: parent.verticalCenter; anchors.verticalCenterOffset: 82
                            text: titular.grande; color: raiz.blanco; font.family: raiz.familia; font.weight: Font.Black
                            font.pixelSize: titular.cuerpo
                            font.letterSpacing: raiz.mix(titular.abre, -2, raiz.oc(raiz.seg(titular.f, 0.04, 0.5))) + Math.min(14, titular.abre) * raiz.seg(titular.f, 0.76, 1)
                            scale: raiz.mix(1.16, 1.0, raiz.oc(titular.f)) }
                    }
                }
                // las tomas, juntándose en el video (solo mientras dura)
                Loader {
                    active: raiz.juntando; visible: active; width: parent.width; y: (escFinal.cubre ? 282 : 269) - height / 2
                    opacity: 1 - raiz.seg(escFinal.cubre && escFinal.item ? escFinal.item.nace : raiz.estrena, 0.02, 0.3)
                    sourceComponent: EscenaAviso { cual: "une"; e: 1.3; vivo: raiz.juntando; tono: raiz.oro; letra: raiz.familia
                        d: { var l = raiz.tomasCuadro.slice(0, 6), u = raiz.luzNueva !== "" ? raiz.luzNueva : marco.srcB; if (l.length > 3 && u !== "") l[2] = u; return { "fotos": l } } }
                }
                // el destello del final: un resplandor sin bordes (24-dic; era un rectángulo crema de toda la escena, con sus esquinas a
                // regla, que salía entero en un cuadro)
                RectangularShadow { id: destelloFinal; anchors.fill: parent; anchors.margins: 130; radius: 130; blur: 130; spread: 0
                    color: "#FFF6E0"; opacity: 0; visible: opacity > 0.01 }

                // se detuvo o se canceló: lo que pasó, en una frase, y la salida (que se canceló o se detuvo ya lo dice la cabecera)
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
                    readonly property bool cancelado: /^Cancelado/.test(raiz.finalTexto)       // lo pidió la persona: no es un fallo
                    // (25-dic) la línea de tomas, partida donde se paró; cancelado, lo hecho y ya (lo mismo que en su aviso)
                    Loader { active: raiz.final === "error" || errorV.visible; width: parent.width; y: 108
                        sourceComponent: EscenaAviso { cual: errorV.cancelado ? "queda" : "corte"; e: 1.1; vivo: raiz.final === "error"; tono: raiz.oro; mal: raiz.rojo; letra: raiz.familia
                            d: ({ "mal": true, "parte": raiz.progreso, "fotos": raiz.fotos.slice(0, 6) }) } }
                    Text { anchors.horizontalCenter: parent.horizontalCenter; y: 344; width: 760; visible: !errorV.cancelado; horizontalAlignment: Text.AlignHCenter
                        wrapMode: Text.WordWrap; maximumLineCount: 3; elide: Text.ElideRight
                        readonly property string dice: raiz.finalTexto.replace(/^(Cancelado|Se detuvo):\s*/, "")
                        text: dice.charAt(0).toUpperCase() + dice.slice(1)
                        opacity: raiz.seg(errorV.ef, 0.25, 0.62); transform: Translate { y: 14 * (1 - raiz.oc(raiz.seg(errorV.ef, 0.25, 0.72))) }
                        color: raiz.blanco; font.family: raiz.familia; font.pixelSize: 26; font.weight: Font.DemiBold }
                    BotonFinal { anchors.horizontalCenter: parent.horizontalCenter; y: errorV.cancelado ? 366 : 440; texto: "Volver al inicio"; lleno: true; onClic: salida.restart()
                        opacity: raiz.seg(errorV.ef, 0.55, 0.92) }
                }
            }
        }

        // ---- a la derecha: los videos, cada uno en su tarjeta, y debajo lo que va encontrando (24-dic: sin rótulos)
        Item {
            id: lado
            x: raiz.alta ? 0 : centro.width - width; y: raiz.alta ? escenario.height : 0
            width: raiz.alta ? parent.width : raiz.u(raiz.ancha ? 300 : 220); height: raiz.alta ? altoFila : parent.height
            readonly property int n: mVers.count
            readonly property real hueco: raiz.u(12)
            // (9-dic) en la ventana «alta» las tarjetas van en FILA bajo la escena (hasta 2 filas; más, corre); en las demás, una
            // debajo de otra (de dos en dos si ni así caben)
            readonly property int cols: raiz.alta ? Math.max(1, Math.min(Math.max(1, n), Math.floor((width + hueco) / (raiz.u(250) + hueco)))) : (centro.height - pie - (conInsignias ? raiz.u(110) : 0)) / Math.max(1, n) - hueco < raiz.u(56) ? 2 : 1
            readonly property int filasV: Math.ceil(n / cols)
            readonly property real anchoT: Math.floor((width - (cols - 1) * hueco) / cols)
            readonly property real altoFila: n === 0 ? 0 : raiz.u(10) + Math.min(2, filasV) * (raiz.u(filasV > 1 ? 84 : 118) + hueco)
            readonly property bool conInsignias: !raiz.ancha
            readonly property real pie: raiz.sigue !== "" && !raiz.alta ? raiz.u(50) : 0
            // cada tarjeta, a la forma de su video (16:9); con muchos se bajan para que quepan todas y quede sitio a las insignias
            readonly property real libre: height - pie - (conInsignias && !raiz.alta ? raiz.u(110) : 0)
            readonly property real altoT: raiz.alta ? raiz.u(filasV > 1 ? 84 : 118)
                : Math.max(raiz.u(54), Math.min(Math.round(anchoT * 9 / 16), Math.floor(libre / Math.max(1, filasV)) - hueco))
            // (9-dic, propuesta 81) el alto de las tarjetas cambia con animación (antes saltaba al llegar otro video)
            property real altoA: altoT
            Behavior on altoA { enabled: raiz.vivo; NumberAnimation { duration: 320; easing.type: Easing.InOutCubic } }
            readonly property real totalV: filasV * (altoT + hueco)
            readonly property real altoLista: Math.min(totalV, height - pie)
            property int activa: 0                     // la tarjeta que se arma o renderiza (lo dice ella)
            property real corre: Math.max(0, Math.min(totalV - altoLista, Math.floor(activa / cols) * (altoT + hueco) - (altoLista - altoT) / 2))
            Behavior on corre { enabled: raiz.vivo; NumberAnimation { duration: 500; easing.type: Easing.InOutCubic } }
            Item {
                x: -raiz.u(30); y: raiz.u(raiz.alta ? 4 : -6); width: lado.width + raiz.u(60); height: lado.altoLista + raiz.u(6)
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
            Insignias {                          // bajo los videos; en la «alta», en una fila entre la escena y ellos (si queda sitio)
                visible: lado.conInsignias; columnas: raiz.alta ? 7 : 2
                opacity: raiz.yaConCifras ? 0 : 1; Behavior on opacity { NumberAnimation { duration: 260; easing.type: Easing.OutCubic } }
                y: raiz.alta ? -height - raiz.u(14) : lado.filasV * (lado.altoA + lado.hueco) + raiz.u(12); width: parent.width
                lista: lado.conInsignias ? raiz.insignias : []
                filas: raiz.alta ? Math.min(1, Math.floor((escenario.height - lienzo.y - 650 * lienzo.ke - raiz.u(28)) / paso))
                                 : Math.max(0, Math.min(3, Math.floor((lado.height - lado.totalV - lado.pie - raiz.u(12)) / paso)))
                tam: raiz.u(23); letra: raiz.familia; vivo: raiz.vivo && !raiz.rindiendo
                viene: Qt.point(raiz.alta ? 0 : -raiz.u(260), -raiz.u(60))
            }
            // (9-dic, propuesta 90) con otro evento en la cola: una flecha y cuál sigue
            Item {
                x: raiz.alta ? lado.width - width : 0; y: raiz.alta ? -raiz.u(26) : lado.height - raiz.u(38)
                width: raiz.alta ? Math.min(lado.width * 0.55, raiz.u(380)) : lado.width; height: raiz.u(raiz.alta ? 26 : 38)
                opacity: raiz.sigue !== "" ? 0.85 : 0
                Behavior on opacity { NumberAnimation { duration: 320 } }
                visible: opacity > 0.01
                Image { id: flechaS; anchors.verticalCenter: parent.verticalCenter; width: raiz.u(18); height: width
                    source: "image://icono/flecha/E2B04F/" + Math.max(8, width); sourceSize: Qt.size(width * 2, height * 2); smooth: true }
                Text { x: raiz.u(28); width: parent.width - x; anchors.verticalCenter: parent.verticalCenter; elide: Text.ElideRight
                    text: raiz.sigue; color: raiz.claro; font.family: raiz.familia; font.pixelSize: raiz.u(15); font.weight: Font.DemiBold }
                Pista { texto: raiz.sigue !== "" ? qsTr("Después sigue") + " " + raiz.sigue : "" }
            }
        }
    }

    // ================================================================== ABAJO: los pasos, sin letras (BarraTrabajo.qml)
    Item {
        id: abajo
        x: raiz.u(40); width: parent.width - raiz.u(80); height: raiz.u(46)
        y: parent.height - height - raiz.u(16)
        Rectangle { anchors.fill: parent; radius: height / 2; color: "#B80B0D0E"; border.color: "#1E2326" }
        // (9-dic, propuesta 98) un aviso que no es error: una pastilla ámbar nace del paso que corre y se va sola
        Rectangle {
            id: avisoP
            readonly property var av: raiz.eventos.aviso || null
            readonly property string clave: av ? String(av.n || 0) + "|" + String(av.t || "") : ""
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
            x: Math.max(raiz.ancha ? cabeza.width - abajo.x : 0, Math.min(abajo.width - width, barraT.xActiva))
            y: -height - raiz.u(8) - (raiz.alta ? lado.altoFila : 0)      // en la ventana «alta», sobre la fila de videos
            height: raiz.u(34); radius: height / 2; width: Math.min(raiz.u(680), avisoPT.implicitWidth + raiz.u(52))
            color: "#F01A1408"; border.width: 1; border.color: raiz.oro
            scale: p1; transformOrigin: Item.BottomLeft; opacity: Math.min(1, p1) * (1 - p2)
            Image { x: raiz.u(12); anchors.verticalCenter: parent.verticalCenter; width: raiz.u(16); height: width
                source: "image://icono/aviso/E2B04F/" + Math.max(8, width); sourceSize: Qt.size(width * 4, height * 4) }
            Text { id: avisoPT; x: raiz.u(36); width: parent.width - raiz.u(48); anchors.verticalCenter: parent.verticalCenter; elide: Text.ElideRight
                text: avisoP.av ? String(avisoP.av.t || "") : ""; color: raiz.blanco; font.family: raiz.familia; font.pixelSize: raiz.u(13) }
        }
        BarraTrabajo { id: barraT; anchors.fill: parent; pagina: raiz; filas: mPasos; aEscala: raiz.p2821 }
    }

    // (23-dic, mejora 2885; VISTO en la boda 62: cortado con «…», encima de la línea del día y de la lista) un aviso que no es
    // error: en una frase corta (trailer_xv.AVISOS), en el hueco que hay entre la hora y «Cancelar» (en la ventana «ancha»,
    // bajo «Cancelar»; en la «alta», sobre las tarjetas). Si llegan varios, uno tras otro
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
        readonly property real izq: tiempoD.x + tiempoD.width + raiz.u(36)
        readonly property real tope: raiz.alta ? raiz.u(560) : raiz.ancha ? raiz.u(244) : Math.min(raiz.u(430), raiz.width - raiz.u(212) - izq)
        width: Math.min(tope, avisoNT.implicitWidth + raiz.u(56)); height: Math.max(raiz.u(38), avisoNT.height + raiz.u(20))
        x: raiz.alta ? centro.x + (centro.width - width) / 2 : raiz.ancha ? raiz.u(56) : izq
        y: raiz.alta ? centro.y + centro.height - lado.altoFila - height - raiz.u(8) : raiz.ancha ? raiz.u(478) : raiz.u(73) - height / 2
        z: 5; radius: raiz.u(17); color: "#F01A1408"; border.width: 1; border.color: raiz.oro
        visible: f > 0.01 && raiz.final === ""; opacity: Math.min(1, 1.5 * f)
        transform: Translate { y: -raiz.u(14) * (1 - avisoN.f) }
        Image { x: raiz.u(15); anchors.verticalCenter: parent.verticalCenter; width: raiz.u(17); height: width
            source: "image://icono/aviso/E2B04F/" + Math.max(8, width); sourceSize: Qt.size(width * 4, height * 4) }
        Text { id: avisoNT; x: raiz.u(41); width: Math.min(implicitWidth, avisoN.tope - raiz.u(56)); anchors.verticalCenter: parent.verticalCenter
            wrapMode: Text.WordWrap; maximumLineCount: 3; elide: Text.ElideRight; lineHeight: 1.04
            text: qsTr(avisoN.texto); color: raiz.blanco; font.family: raiz.familia; font.pixelSize: raiz.u(15); font.weight: Font.DemiBold }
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
        // (24-dic; VISTO: «Renderizar», ya borroso, encima de los videos que asomaban) la escena entra cuando el nombre ya casi no está
        opacity: raiz.seg(1 - titular.env, 0.55, 1)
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

    // un nivel medido (0-100): su icono y la barra que sube con un rebote corto; la raya, el mínimo que pide el armado
    component Nivel: Item {
        id: nv
        property string icono: ""
        property real valor: 0
        property real minimo: -1
        property bool malo: false
        property bool oro: true
        property real entra: 1
        width: 230; height: 20
        Image { width: 20; height: 20; smooth: true; source: "image://icono/" + nv.icono + "/" + (nv.malo ? "E5534B" : "F4F5F5") + "/20"; sourceSize: Qt.size(40, 40) }
        Rectangle { x: 34; y: 7; width: 196; height: 7; radius: 3.5; color: "#40FFFFFF"
            Rectangle { height: parent.height; radius: 3.5; color: nv.malo ? raiz.rojo : nv.oro ? raiz.oro : "#E9EEEF"
                width: parent.width * Math.min(100, Math.max(0, nv.valor) * raiz.ob(raiz.seg(nv.entra, 0.2, 1))) / 100 }
            Rectangle { visible: nv.minimo >= 0; x: parent.width * nv.minimo / 100 - 1; y: -5; width: 2; height: 17; radius: 1; color: raiz.blanco; opacity: raiz.oc(raiz.seg(nv.entra, 0.35, 0.7)) }
        }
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
        Text { id: bfT; anchors.centerIn: parent; text: qsTr(bf.texto)
            color: bf.lleno ? "#101214" : "#F4F5F5"; font.family: raiz.familia; font.pixelSize: 16; font.weight: Font.DemiBold }
        MouseArea { id: bfZ; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: bf.clic() }
    }

    // un video en su tarjeta (24-dic, la persona: «menos texto es mejor»): su imagen la llena, y encima solo su nombre y el aro que
    // dice cómo va —apagado el que espera, el arco de oro el que se arma, la claqueta que se cierra el ya armado, su % el que sale de
    // DaVinci, la palomita el que salió—. Al quedar LISTO lo celebra una vez (borde de oro, onda y chispas) y se queda con su ▶: se
    // abre con un clic en él o doble clic en la tarjeta. También el armado («armada»): el ▶ le sale al acercarse
    component TarjetaVersion: Item {
        id: tv
        property var dato: ({})
        property int orden: 0
        property real alto: raiz.u(124)
        property bool abriendo: false
        readonly property string e: dato.estado || "cola"
        readonly property bool listo: e === "listo"
        readonly property bool corriendo: e === "render" || e === "armando"
        readonly property bool seAbre: listo || e === "armada"
        readonly property bool mal: e === "error"
        // ya armado: con su claqueta de oro hasta que le toca salir de DaVinci (en la fila del render volvía a verse apagado, como si
        // aún no estuviera hecho)
        readonly property bool enFila: e === "cola" && (raiz.escena === "revisar" || raiz.escena === "render" || raiz.escena === "master")
        readonly property bool armado: e === "armada" || enFila
        readonly property bool chica: alto < raiz.u(100)
        readonly property string nombre: dato.corto || raiz.nombreVersion(dato.etq)
        // lo que lleva: al salir de DaVinci, su %; al armarse, lo mismo que su tramo en la barra (-1: aún no se sabe)
        readonly property real lleva: e === "render" ? (dato.pct || 0) : e === "armando" ? raiz.armando(nombre) : 0
        property string _antes: ""
        property real cel: 1                    // 0-1: la celebración
        readonly property bool encima: zonaT.containsMouse && seAbre
        onEChanged: {
            if (e === "listo" && _antes !== "" && _antes !== "listo" && Date.now() - raiz.entradaMs > 1200) {
                celebrar(0)
                raiz.anunciarListo(dato.etq || "")
            }
            if (e === "armada" && _antes === "armando") { claquetaT.gesto(); chispaT.da(); barreT.da() }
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
        SequentialAnimation {
            id: fiesta
            PauseAnimation { id: esperaF; duration: 0 }
            NumberAnimation { target: tv; property: "cel"; from: 0; to: 1; duration: 1300 }
        }
        height: alto; z: zonaT.containsMouse ? 5 : cel < 1 ? 3 : 1
        scale: (1 + 0.05 * Math.sin(Math.PI * Math.min(1, cel * 2.5))) * (zonaT.pressed && seAbre ? 0.985 : 1)
        opacity: 0
        Component.onCompleted: { _antes = e; entraT.start() }
        SequentialAnimation { id: entraT
            PauseAnimation { duration: raiz.quieto_ ? 0 : 60 * Math.max(0, tv.orden) }   // (21-dic) index -1 al irse
            NumberAnimation { target: tv; property: "opacity"; to: 1; duration: 260; easing.type: Easing.OutCubic } }
        activeFocusOnTab: seAbre
        Accessible.role: seAbre ? Accessible.Button : Accessible.StaticText; Accessible.name: [nombre, dato.texto || "", dato.detalle || "", dato.hora || ""].filter(function (x) { return x !== "" }).join(", ")
        Keys.onReturnPressed: if (seAbre && !abriendo) abrir()
        Keys.onSpacePressed: if (seAbre && !abriendo) abrir()

        ArmadoCuadro {
            id: cuadroT
            anchors.fill: parent; radio: raiz.u(tv.chica ? 12 : 16)
            // (9-dic, propuesta 89) mientras se arma, la imagen cruza a la toma de AHORA (al renderizar cambia cada segundo: se
            // queda con la portada de su video, sin cruces)
            url: tv.corriendo && !raiz.rindiendo && raiz.tomaAhora !== "" && raiz.esDe(tv.dato.etq) ? raiz.tomaAhora : raiz.portadaDe(tv.dato.etq, tv.orden * 5)
            pide: Qt.size(Math.round(tv.width * 1.6), 0); vivo: raiz.vivo && !raiz.rindiendo
            entera: Math.min(razonA || 2, razonB || 2) < 1 ? 1 : 0       // una toma de pie, entera, con ella misma oscura detrás
            gris: tv.enFila ? 0.35 : tv.e === "cola" ? 0.85 : tv.mal ? 0.7 : 0
            luz: tv.enFila ? 0.62 : tv.e === "cola" ? 0.36 : tv.mal ? 0.5 : tv.encima ? 1.08 : 0.94
            Behavior on gris { enabled: raiz.vivo; NumberAnimation { duration: 700; easing.type: Easing.OutCubic } }
            Behavior on luz { enabled: raiz.vivo; NumberAnimation { duration: 420; easing.type: Easing.OutCubic } }
            borde: tv.encima || tv.corriendo || tv.mal ? 1.5 : 1
            colorBorde: tv.encima ? "#D9FFFFFF" : tv.mal ? "#99E5534B" : tv.corriendo ? "#B3E2B04F" : "#24FFFFFF"
        }
        Image {                                  // aún sin imagen: qué clase de video es
            anchors.centerIn: parent; anchors.verticalCenterOffset: -raiz.u(6); width: Math.round(tv.height * 0.3); height: width; visible: !cuadroT.hay; opacity: 0.16
            source: "image://icono/" + (/dron/i.test(tv.nombre) ? "dron" : /vertical/i.test(tv.nombre) ? "celular" : "pelicula") + "/FFFFFF/" + Math.max(8, width); sourceSize: Qt.size(width * 2, height * 2); smooth: true
        }
        Rectangle {                              // la sombra de abajo, para que el nombre se lea sobre cualquier foto
            anchors.fill: parent; radius: cuadroT.radio
            gradient: Gradient { GradientStop { position: 0.36; color: "#00060A0B" } GradientStop { position: 1; color: "#D9060A0B" } }
        }
        // (29-dic, 3260) el video que se está armando: una luz lo cruza de vez en cuando; al quedar armado, estalla su aro
        Barrido { id: barreT; anchors.fill: parent; anchors.margins: raiz.u(1); vivo: raiz.vivo && !raiz.rindiendo && !raiz.liviano }
        Timer { interval: 6500; repeat: true; triggeredOnStart: true; running: tv.e === "armando" && barreT.puede; onTriggered: barreT.da() }
        Estallido { id: chispaT; anchors.centerIn: aroV; width: raiz.u(210); height: width; n: 16; vivo: raiz.vivo && !raiz.liviano }
        Rectangle { anchors.fill: parent; anchors.margins: -raiz.u(3); radius: cuadroT.radio + raiz.u(3); color: "transparent"
            border.width: raiz.u(2); border.color: raiz.oro; opacity: (1 - tv.cel) * 0.9; visible: tv.cel < 1 }
        Rectangle {                              // la onda al quedar listo
            anchors.centerIn: parent
            width: tv.width * (1 + 0.16 * raiz.oc(tv.cel)); height: tv.height * (1 + 0.3 * raiz.oc(tv.cel)); radius: raiz.u(20)
            color: "transparent"; border.width: raiz.u(2); border.color: raiz.oro
            opacity: (1 - tv.cel) * 0.8; visible: tv.cel > 0 && tv.cel < 1
        }
        Repeater {                               // chispas de la celebración
            model: tv.cel > 0 && tv.cel < 1 ? 14 : 0
            Rectangle {
                readonly property real a: index * Math.PI * 2 / 14 + 0.3
                readonly property real d: raiz.u(16 + (index % 2 ? 70 : 115) * raiz.oc(tv.cel))
                width: raiz.u(index % 3 ? 4 : 6); height: width; radius: width / 2; color: index % 2 ? raiz.oro : "#FFF1CF"
                x: tv.width / 2 + Math.cos(a) * d * 1.3; y: tv.height / 2 + Math.sin(a) * d * 0.8
                opacity: 1 - tv.cel
            }
        }
        Rectangle {                              // el ▶: siempre en el listo (de vidrio oscuro) y, al acercarse, claro
            id: playT
            anchors.centerIn: parent; anchors.verticalCenterOffset: -raiz.u(tv.chica ? 2 : 8)
            width: Math.min(raiz.u(44), tv.height * 0.42); height: width; radius: width / 2
            readonly property bool claro: tv.encima || tv.abriendo || tv.activeFocus
            color: claro ? "#F2F4F5F5" : "#8C080B0C"; border.width: claro ? 0 : 1; border.color: "#66FFFFFF"
            Behavior on color { enabled: raiz.vivo; ColorAnimation { duration: 160 } }
            property real ve: claro || tv.listo ? 1 : 0
            Behavior on ve { enabled: raiz.vivo; NumberAnimation { duration: 240; easing.type: Easing.OutBack; easing.overshoot: 1.6 } }
            scale: (0.6 + 0.4 * ve) * (claro ? 1.1 : 1); opacity: Math.min(1, 1.4 * ve); visible: ve > 0.01
            Behavior on scale { enabled: raiz.vivo && tv.cel === 1; NumberAnimation { duration: 200; easing.type: Easing.OutBack } }
            Image { anchors.centerIn: parent; anchors.horizontalCenterOffset: raiz.u(1.5); width: Math.round(parent.width * 0.48); height: width; visible: !tv.abriendo
                source: "image://icono/play/" + (playT.claro ? "101214" : "F4F5F5") + "/" + Math.max(8, width); sourceSize: Qt.size(width * 4, height * 4) }
            Aro { anchors.centerIn: parent; width: parent.width * 0.6; height: width; visible: tv.abriendo; estado: "va"; f: -1; oro: "#101214"; vivo: raiz.vivo }
        }
        Rectangle { anchors.fill: aroV; anchors.margins: -raiz.u(1); radius: width / 2; color: "#8C080B0C" }      // el aro se lee sobre cualquier foto
        Aro {
            id: aroV
            anchors.right: parent.right; anchors.bottom: parent.bottom; anchors.margins: raiz.u(tv.chica ? 8 : 11)
            width: raiz.u(tv.chica ? 24 : 36); height: width; vivo: raiz.vivo && !raiz.rindiendo
            estado: tv.mal ? "mal" : tv.listo ? "listo" : tv.corriendo || tv.armado ? "va" : "espera"
            f: tv.armado ? 1 : tv.lleva; opacity: tv.enFila ? 0.7 : 1
            PasoVivo { id: claquetaT; anchors.centerIn: parent; width: Math.round(aroV.width * 0.52); height: width; visible: tv.armado; paso: "armar"; cada: 0; tono: raiz.blanco; vivo: aroV.vivo }
            Text { anchors.centerIn: parent; visible: tv.e === "render"; text: Math.round(100 * tv.lleva)
                color: raiz.blanco; font.family: raiz.familia; font.pixelSize: Math.round(aroV.width * 0.39); font.weight: Font.Bold; font.features: ({ "tnum": 1 }) }
        }
        Column {
            x: raiz.u(tv.chica ? 10 : 14); anchors.bottom: parent.bottom; anchors.bottomMargin: raiz.u(tv.chica ? 8 : 12)
            width: aroV.x - x - raiz.u(6)
            Text { width: parent.width; elide: Text.ElideRight; text: tv.nombre
                color: tv.e === "cola" && !tv.enFila ? raiz.claro : raiz.blanco; font.family: raiz.familia; font.pixelSize: raiz.u(tv.chica ? 13 : 19); font.weight: Font.DemiBold }
            Text { width: parent.width; elide: Text.ElideRight; visible: tv.mal; text: tv.dato.texto || ""        // lo que no salió se dice con palabras
                color: "#FF8A80"; font.family: raiz.familia; font.pixelSize: raiz.u(tv.chica ? 11 : 13); font.weight: Font.DemiBold }
        }
        Anillo { de: tv; aire: raiz.u(3) }
        MouseArea {
            id: zonaT
            anchors.fill: parent
            hoverEnabled: true
            cursorShape: tv.seAbre ? Qt.PointingHandCursor : Qt.ArrowCursor
            // (15-dic, mejora 1165) el doble clic con alternativa: el ▶ es un botón y UN clic en él lo abre (en trackpads el doble
            // clic falla); el doble clic en toda la tarjeta sigue igual
            onClicked: (mouse) => {
                if (raiz.p1165 && tv.seAbre && !tv.abriendo && Math.hypot(mouse.x - playT.x - playT.width / 2, mouse.y - playT.y - playT.height / 2) < playT.width * 0.62) tv.abrir()
            }
            onDoubleClicked: if (tv.seAbre && !(raiz.p1165 && tv.abriendo)) tv.abrir()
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
