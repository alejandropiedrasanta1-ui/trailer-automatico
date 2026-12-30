// Pagina Horizontal (Tráilers): la plantilla con que se arma lo horizontal.
// (1.7.9) musica en portadas · (1.9.29) «Portada grande con filas» · (1.9.32) «Foto completa y barra abajo» ·
// (1.9.34) «Cartel de cine centrado», con la portada pintada por la ventana (accion «mirando»).
// (6-dic, la persona eligio la propuesta 2 de 5 en video: «en horizontal el 2, Carrusel de pantallas») Cada plantilla
// es una PANTALLA 16:9 grande al centro; las vecinas asoman a los lados (clic en una, flechas del teclado, rueda o los
// puntos de abajo = pasar) y al final del carrusel van las dos de subir (tráiler de 1 a 3 min, largo de 15 a 30).
// Debajo de la pantalla: el nombre grande y fino, para que es, «En uso / Usar esta plantilla», «Ver ejemplo», sus
// captions y los puntos del carrusel. El fondo es el negro de la ventana con un resplandor muy suave del color de la
// portada que se mira (la portada entera de fondo ya no va: la accion «mirando» no se manda). Nada se mueve solo: en
// reposo la pagina no repinta.
// (24-dic, la persona: «menos texto es mejor, en vez de texto motion graphics») Las frases ya no están. La de subir ENSEÑA qué es
// una plantilla (GestoPlantilla.qml: un video entra, se marcan sus cortes y en esos huecos caen tus fotos); debajo de cada una, su
// nombre, lo que dura y su ritmo dibujado (TiraCortes.qml, si Python manda «cortes»; si no, cuántos son). Nada escrito sale al
// pasar el ratón (la persona, 1-dic).
// Python (PaginaQML) pone d = {plantilla, base, plantilla2, vistas, propias, largas, captions, p2_captions,
// p2_con_captions, estilos, estilo, intros, intro, speed_ramp} y hace accion("plantilla"|"plantilla_propia"|
// "plantilla_larga"|"ver_plantilla"|"ver_propia"|"captions"|"agregar_plantilla"|"agregar_larga", valor); guardadas sin
// verse (`guardados`): "estilo"|"oir"|"intro"|"ver_intro"|"speed_ramp".
import QtQuick
import QtQuick.Effects
import QtQuick.Shapes

Item {
    id: raiz
    // (1.8.4, auditoria) la pagina se ve (barra_qml.PaginaQML.sincronizar): los adornos que se repiten, solo asi
    property bool activa: true
    property real escala: 0.6
    property string familia: "Segoe UI"
    property var d: ({})
    signal accion(string nombre, var valor)
    signal soltado(var urls)
    // las listas solo se renuevan si cambian (si no, el Repeater rehace las pantallas)
    property var estilosL: []
    property var introsL: []
    property var propiasL: []
    property var largasL: []
    // esperaNueva: se pidio subir una plantilla (boton, clic en la pantalla de subir o soltar un video); cuando llega a
    // la lista UNA nueva, el carrusel va a ella (antes aparecia en la tira; ahora quedaria lejos de la de subir)
    property bool esperaNueva: false
    function nueva(antes, ahora) {
        var n = "", cuantas = 0
        for (var i = 0; i < ahora.length; i++) if (!buscar(antes, ahora[i].nombre)) { n = ahora[i].nombre; cuantas++ }
        var ir = esperaNueva && cuantas === 1 ? n : ""
        if (cuantas > 0) esperaNueva = false
        return ir
    }
    onDChanged: {
        if (JSON.stringify(d.propias || []) !== JSON.stringify(propiasL)) {
            var np = nueva(propiasL, d.propias || []); propiasL = d.propias || []; if (np !== "") raiz.foco = "t:" + np }
        if (JSON.stringify(d.largas || []) !== JSON.stringify(largasL)) {
            var nl = nueva(largasL, d.largas || []); largasL = d.largas || []; if (nl !== "") raiz.foco = "l:" + nl }
        if (JSON.stringify(d.estilos || []) !== JSON.stringify(estilosL)) estilosL = d.estilos || []
        if (JSON.stringify(d.intros || []) !== JSON.stringify(introsL)) introsL = d.intros || []
    }
    function px(v) { return Math.round(v * escala) }
    readonly property bool sinMov: typeof quieto !== "undefined" && quieto      // movimiento reducido
    // (1.8.4) con movimiento reducido entra solo fundiendose; «entro» avisa a las piezas que escalonan su entrada.
    // Cada pieza entra a su tiempo (`sale(t0)`): las pantallas llegan desde la derecha, de la que se mira hacia afuera,
    // y luego suben el nombre, su texto, los botones y los puntos.
    signal entro()
    function entrar(dx, espera) {
        aguarda.duration = espera || 0
        raiz.opacity = 0; baja.x = sinMov ? 0 : (dx || 0) * px(60); baja.y = (sinMov || dx) ? 0 : px(14); entra.restart()
        viaje.stop(); raiz.pos = raiz.indice
        cambioPie.stop(); raiz.pieClave = raiz.focoVivo; pie.opacity = 1; pieMov.y = 0
        raiz.listo = true; _anota()
        if (sinMov) { reloj.stop(); raiz.ent = 2 } else reloj.restart()
        raiz.forceActiveFocus()
        entro()
    }
    transform: Translate { id: baja }
    // (24-dic, mejora 2930) espera a que se vaya la página de antes, si la hay (barra_qml.PaginaQML.entra_ya)
    SequentialAnimation { id: entra
        PauseAnimation { id: aguarda; duration: 0 }
        ParallelAnimation {
            NumberAnimation { target: raiz; property: "opacity"; to: 1; duration: 200; easing.type: Easing.OutCubic }
            NumberAnimation { target: baja; property: "y"; to: 0; duration: 280; easing.type: Easing.OutQuint }
            NumberAnimation { target: baja; property: "x"; to: 0; duration: 300; easing.type: Easing.OutQuint } } }
    property real ent: 2                 // segundos desde que la pagina entro (2 = todo en su sitio)
    NumberAnimation { id: reloj; target: raiz; property: "ent"; from: 0; to: 1.5; duration: 1500 }
    // (24-dic, mejora 2931, VISTO cuadro a cuadro: el botón principal salía a los 0,65 s y lo último a 1,3) la misma entrada por
    // partes, en 0,6 s: a esta página se viene muchas veces al día
    readonly property bool _p2931: typeof pulido !== "undefined" && !!pulido.m2931
    function sale(t0) { var u = (ent - t0 * (_p2931 ? 0.4 : 1)) / (_p2931 ? 0.36 : 0.62); return u <= 0 ? 0 : (u >= 1 ? 1 : 1 - Math.pow(1 - u, 4)) }

    implicitHeight: altoZona > 0 ? alto : alto + px(10)
    property int altoZona: 0             // (1.9.32) lo que se ve de la pagina, de Python (PaginaQML._alto)
    readonly property int alto: Math.max(px(860), altoZona)
    readonly property int margen: Math.max(px(70), Math.round((width - px(1700)) / 2))
    // la pantalla del centro: lo mas grande que deja la ventana (el alto, descontado lo de abajo; o el 56 % del ancho,
    // para que las vecinas asomen), siempre 16:9; lo de abajo (nombre, texto, botones y puntos) mide `pieAlto`
    readonly property int pieBase: px(340)
    readonly property int pieAlto: pieBase + (guardados ? px(300) : 0)
    readonly property int pantH: Math.max(px(240), Math.min(alto - px(30) - pieAlto, Math.round(width * 0.56 * 9 / 16)))
    readonly property int pantW: Math.round(pantH * 16 / 9)
    // (8-dic noche) centrado con lo que de verdad ocupa lo de abajo (termina en los puntos, 44 antes del pie)
    readonly property int pantY: Math.max(px(16), Math.round((alto - pantH - pieAlto + px(44)) * 0.46))
    readonly property int radio: Math.max(8, Math.round(pantH * 0.036))


    // icono, descripcion y los dos colores de la portada de cada estilo
    readonly property var info: ({
        "auto": ["brillo", "El que le va al tipo de evento", "#2BD08C", "#0B4A3B"],
        "cine latino": ["pelicula", "Épica y cálida, de película", "#E2B04F", "#6B3410"],
        "juvenil": ["fiesta", "Ritmo y energía para bailar", "#D4537E", "#3C3489"],
        "clásico": ["nota", "Cuerdas y piano, elegante", "#85B7EB", "#173C6E"],
        "emotivo": ["corazon", "Suave, para emocionar", "#F0997B", "#7A2E16"],
        "plantilla": ["claqueta", "Las canciones de la plantilla", "#8C8A82", "#2E2E2C"]
    })
    readonly property var ritmos: ({ "rampa": [5, 5, 5, 5, 5, 5, 5, 5], "acelera": [9, 7, 6, 5, 4, 4, 3, 2],
                                     "frena": [2, 3, 4, 4, 5, 6, 7, 9], "latido": [7, 3, 7, 3, 7, 3, 7, 3],
                                     "zoom": [7, 6, 5, 5, 5, 4, 4, 4], "destello": [7, 6, 5, 5, 5, 4, 4, 4],
                                     "b/n a color": [9, 7, 6, 5, 4, 4, 3, 2],
                                     // (9-dic) las de composición (armado/intro_fotos.py): 40 u 80 cuadros
                                     "ráfaga": [9, 7, 6, 5, 4, 4, 3, 2], "película": [5, 5, 5, 5, 5, 5, 5, 5],
                                     "glitch": [5, 5, 5, 5, 5, 5, 5, 5], "giro": [5, 5, 5, 5, 5, 5, 5, 5],
                                     "polaroids": [10, 10, 10, 10, 10, 10, 10, 10], "mosaico": [10, 10, 10, 10, 10, 10, 10, 10],
                                     "muro": [20, 20, 20, 20, 0, 0, 0, 0], "luz suave": [10, 10, 10, 10, 10, 10, 10, 10],
                                     "abanico": [10, 10, 10, 10, 10, 10, 10, 10], "vuelo": [10, 10, 10, 10, 10, 10, 10, 10] })
    readonly property var textosIntro: ({ "rampa": "Cada 5 cuadros", "acelera": "De lenta a rápida",
                                          "frena": "Ráfaga que se frena", "latido": "De dos en dos",
                                          "zoom": "Zoom continuo", "destello": "Destello dorado",
                                          "b/n a color": "El video entra a color",
                                          "ráfaga": "Disparos de cámara", "polaroids": "Caen sobre la mesa",
                                          "película": "Tira de cine en sepia", "mosaico": "Un mural que se arma",
                                          "muro": "Columnas que suben y bajan", "luz suave": "Fundidos con luz cálida",
                                          "glitch": "Colores partidos, de fiesta", "giro": "Cada foto entra girando",
                                          "abanico": "Se abren como cartas", "vuelo": "La cámara vuela entre fotos" })
    // (9-dic) las intros de composición no van de ficha: se eligen en «Ver más»; la elegida sí se ve en la fila
    readonly property int introsBase: d.intros_base || 99

    // ---------------------------------------------------------------- lo que se mira
    // foco: «p1» | «p2» | «t:<nombre>» (tus plantillas de 1 a 3 min) | «l:<nombre>» (las de 15 a 30 min) |
    //       «+t» | «+l» (las dos de subir, al final del carrusel). Sin foco propio se mira la que esta en uso.
    property string foco: ""
    readonly property string enUso: {
        for (var i = 0; i < miniaturas.length; i++) if (dato(miniaturas[i]).usada) return miniaturas[i]
        if (d.solo_auto) return miniaturas.length ? miniaturas[0] : "+t"     // (8-dic noche) sin la 1 ni la 2
        return "p" + (d.plantilla || 1)
    }
    readonly property string focoVivo: foco !== "" && dato(foco).hay !== undefined ? foco : enUso
    function buscar(lista, nombre) { for (var i = 0; i < lista.length; i++) if (lista[i].nombre === nombre) return lista[i]; return null }
    // lo que dice la pagina de cada cosa que se puede mirar
    function dato(k) {
        // (24-dic, la persona quiere anunciar «sube tu video de referencia, de cualquier nicho») con solo las automáticas, UNA de
        // subir, de cualquier largo: la que dura más de 5 min entra sola con los videos largos (plantilla_ref.preparar)
        if (k === "+t" && d.solo_auto) return { titulo: "Un video que te guste", hay: true, subir: true,
                                 detalle: "De cualquier tema: copio sus cortes, su música y su cámara. También puedes soltarlo aquí." }
        if (k === "+t") return { titulo: "Tu video", hay: true, subir: true, dur: "1–3 min",
                                 detalle: "Un video tuyo de 1 a 3 minutos: los tráilers se arman como él. También puedes soltarlo aquí." }
        if (k === "+l") return { titulo: "Tu video largo", hay: true, subir: true, dur: "15–30 min",
                                 detalle: "Un video tuyo de 15 a 30 minutos: el video largo se arma como él." }
        var v = d.vistas || {}
        if (k === "p1") return { titulo: "Horizontal 1", hay: true, usada: (d.plantilla || 1) === 1 && d.base !== false, portada: (v["1"] || {}).portada || "", trae_captions: true,
            video: !!(v["1"] || {}).video, detalle: "La de siempre: 1, 3, 15 y 30 min, con sus capítulos, sus frases y la foto final." }
        if (k === "p2") return { titulo: "Horizontal 2", hay: !!d.plantilla2, usada: d.plantilla === 2 && d.base !== false, portada: (v["2"] || {}).portada || "",
            trae_captions: !!d.p2_captions, captions: !!d.p2_con_captions,
            video: !!(v["2"] || {}).video, detalle: d.plantilla2 ? "Como «Denis e Iris»: 2:55 de cine, con su música y sus fundidos." : "Falta importar el video de referencia." }
        var t = k.indexOf("t:") === 0 ? buscar(propiasL, k.slice(2)) : (k.indexOf("l:") === 0 ? buscar(largasL, k.slice(2)) : null)
        if (!t) return {}
        // lo que se puede decir sin palabras: lo que dura, sus cortes y las fotos de la intro. De Python si llega (dur, cortes); si
        // no, de su frase
        var s = t.detalle || "", m, seg = Math.round(+t.dur || 0)
        return { titulo: t.titulo || t.nombre, hay: true, usada: !!t.marcada, portada: t.portada || "", video: t.ejemplo !== false, auto: !!t.auto, captions_ok: t.captions_ok !== false,
                 trae_captions: !!t.trae_captions, captions: (d.captions || []).indexOf(t.nombre) >= 0, detalle: s, cortes: t.cortes || [],
                 // (la portada de una automática ya dice lo que dura, en grande)
                 dur: t.auto && t.portada ? "" : seg ? (seg >= 600 ? Math.round(seg / 60) + " min" : Math.floor(seg / 60) + ":" + ("0" + seg % 60).slice(-2))
                      : (m = /(\d+:\d\d)/.exec(s)) ? m[1] : (m = /(\d+ min)/.exec(s)) ? m[1] : "",
                 planos: (m = /(\d+) (?:planos|cortes)/.exec(s)) ? +m[1] : 0, fotos: (m = /intro con (\d+) fotos/.exec(s)) ? +m[1] : 0 }
    }
    function usar(k) {          // (pulsar la que ya esta en uso la apaga: lo hace Python)
        if (k === "p1" || k === "p2") { var n = parseInt(k[1]); if (dato(k).hay) accion("plantilla", n) }
        else if (k.indexOf("t:") === 0) accion("plantilla_propia", k.slice(2))
        else if (k.indexOf("l:") === 0) accion("plantilla_larga", k.slice(2))
    }
    function ver(k) {
        if (k === "p1" || k === "p2") accion("ver_plantilla", parseInt(k[1]))
        else if (k.indexOf("t:") === 0 || k.indexOf("l:") === 0) accion("ver_propia", k.slice(2))
    }
    function subirYa(k) { raiz.esperaNueva = true; accion(k === "+l" ? "agregar_larga" : "agregar_plantilla", 0) }
    readonly property var miniaturas: {
        var r = d.solo_auto ? [] : ["p1", "p2"]      // (8-dic noche) solo las automáticas: Horizontal 1, 2, 3 y 4
        for (var i = 0; i < propiasL.length; i++) r.push("t:" + propiasL[i].nombre)
        for (var j = 0; j < largasL.length; j++) r.push("l:" + largasL[j].nombre)
        return r
    }

    // ---------------------------------------------------------------- el carrusel
    // claves = las plantillas + las dos de subir; `pos` viaja (por tiempo) hasta `indice`, la que se mira; cada pantalla
    // se coloca sola segun cuanto le falta para el centro. `tope`: el empujoncito al querer pasar del final.
    // (15-dic, mejora 2205, VISTO en la ventana con solo las automáticas y aún ninguna hecha —al abrir por primera vez,
    // mientras el programa las prepara—: abajo decía «Subir plantilla de tráiler» y arriba no había pantalla, solo negro)
    // sin ninguna, el carrusel muestra la pantalla de subir (la del +), la misma que va al final cuando hay plantillas
    readonly property bool _p2205: typeof pulido !== "undefined" && !!pulido.m2205
    readonly property bool _p1156: typeof pulido !== "undefined" && !!pulido.m1156
    // (21-dic, mejora 2504; la persona: «ordena mejor las plantillas») los puntos en dos grupos con su nombre: los
    // tráilers (1-3 min) y los videos largos (15-45 min); el grupo que se mira, más claro
    readonly property bool _p2504: typeof pulido !== "undefined" && !!pulido.m2504
    readonly property bool _p2832: typeof pulido !== "undefined" && !!pulido.m2832
    readonly property bool _p2833: typeof pulido !== "undefined" && !!pulido.m2833
    function grupoDe(k) { return k.indexOf("t:") === 0 ? "Tráilers" : (k.indexOf("l:") === 0 ? "Largos" : "") }
    // (24-dic) hasta que llegan los datos, ninguna: al abrir se hacían cuatro pantallas para tirarlas al momento
    readonly property var claves: d.propias === undefined ? [] : miniaturas.concat(d.solo_auto ? ["+t"] : ["+t", "+l"])
    readonly property int indice: Math.max(0, claves.indexOf(focoVivo))
    property real pos: 0
    property real tope: 0
    property real topeHacia: 0
    property bool listo: false           // ya entro una vez: desde entonces los cambios se animan
    // (el destino se pone a mano: enlazado a `indice`, al llegar este aviso la animación aún tenía el anterior y `pos`
    // viajaba a la pantalla de antes; VISTO en la ventana)
    onIndiceChanged: {
        viaje.stop()
        if (!listo || sinMov) raiz.pos = indice
        else { viaje.from = raiz.pos; viaje.to = indice; viaje.start() }
    }
    NumberAnimation { id: viaje; target: raiz; property: "pos"; duration: 520; easing.type: Easing.OutCubic }
    SequentialAnimation { id: rebote
        NumberAnimation { target: raiz; property: "tope"; to: raiz.topeHacia * 0.07; duration: 110; easing.type: Easing.OutQuad }
        NumberAnimation { target: raiz; property: "tope"; to: 0; duration: 340; easing.type: Easing.OutBack } }
    function mover(n) {
        var k = indice + n
        if (k < 0 || k >= claves.length) { if (!sinMov) { raiz.topeHacia = n; rebote.restart() } return }
        raiz.foco = claves[k]
    }
    function peso(i) { return Math.max(0, 1 - Math.abs(i - pos)) }
    // lo de abajo cambia a mitad del viaje: se funde, toma los datos de la nueva y vuelve a subir
    property string pieClave: ""
    readonly property string pieK: pieClave !== "" && dato(pieClave).hay !== undefined ? pieClave : focoVivo
    readonly property var actual: dato(pieK)
    function _anota() { _mirada = focoVivo }
    onFocoVivoChanged: {
        Qt.callLater(raiz._anota)
        if (!listo) return               // (antes de entrar pieClave va vacia y lo de abajo sigue a focoVivo)
        if (sinMov) { cambioPie.stop(); raiz.pieClave = focoVivo; pie.opacity = 1; pieMov.y = 0 }
        else cambioPie.restart()
    }
    SequentialAnimation { id: cambioPie
        ParallelAnimation {
            NumberAnimation { target: pie; property: "opacity"; to: 0; duration: 120; easing.type: Easing.OutQuad }
            NumberAnimation { target: pieMov; property: "y"; to: -raiz.px(8); duration: 120; easing.type: Easing.OutQuad } }
        ScriptAction { script: { raiz.pieClave = raiz.focoVivo; pieMov.y = raiz.px(18); if (raiz._p3280) tira.pasa(140) } }
        ParallelAnimation {
            NumberAnimation { target: pie; property: "opacity"; to: 1; duration: 260; easing.type: Easing.OutCubic }
            NumberAnimation { target: pieMov; property: "y"; to: 0; duration: 320; easing.type: Easing.OutQuint } }
    }
    // (29-dic, mejora 3280; la persona: «sigue mejorando los motions») AL PONERLA EN USO: del botón sale una luz que sube por los dos lados
    // de la pantalla, la palomita cae cuando esa luz pasa por su esquina, un brillo cruza la portada y el resplandor de detrás late. Una vez.
    readonly property bool _p3280: typeof pulido !== "undefined" && !!pulido.m3280
    readonly property bool usadaC: focoVivo.charAt(0) !== "+" && !!dato(focoVivo).usada
    property string _mirada: ""           // (pasar de una sin usar a otra en uso no es ponerla: se mira cuál era en el aviso de antes)
    onUsadaCChanged: if (usadaC && _mirada === focoVivo && _p3280 && activa && listo && ent >= 1 && !sinMov) { filoC.da(); barreC.da(300); chispaC.da(330); lateA.restart() }
    property real late: 0
    SequentialAnimation { id: lateA
        NumberAnimation { target: raiz; property: "late"; to: 1; duration: 420; easing.type: Easing.OutCubic }
        NumberAnimation { target: raiz; property: "late"; to: 0; duration: 900; easing.type: Easing.InOutQuad } }
    Item { z: 12; x: Math.round((raiz.width - raiz.pantW) / 2); y: raiz.pantY; width: raiz.pantW; height: raiz.pantH
        Item { anchors.fill: parent; anchors.margins: Math.max(1, raiz.radio * 0.3); Barrido { id: barreC; anchors.fill: parent; vivo: raiz.activa; dura: 900 } }
        Filo { id: filoC; anchors.fill: parent; radio: raiz.radio; vivo: raiz.activa; uno: "#5CD69A"; dos: "#F2FFF8"; linea: Math.max(1.6, raiz.px(3)) }
        Estallido { id: chispaC; readonly property real medio: raiz.orlaDe(raiz.dato(raiz.focoVivo).auto) + Math.round(raiz.px(56)) / 2
            x: medio - width / 2; y: x; width: raiz.px(300); height: width; vivo: raiz.activa; uno: "#5CD69A"; dos: "#F2FFF8" } }
    function orlaDe(auto) { return auto ? Math.round(pantH * 0.06) + px(20) : px(30) }

    // teclado y rueda
    focus: true
    Keys.onLeftPressed: mover(-1)
    Keys.onRightPressed: mover(1)
    Keys.onPressed: (ev) => {
        if (ev.key === Qt.Key_Home) { raiz.foco = claves[0]; ev.accepted = true }
        else if (ev.key === Qt.Key_End) { raiz.foco = claves[claves.length - 1]; ev.accepted = true }
        // (15-dic, mejora 1070) Enter = usar la que se mira (en las de subir: elegir el video; la que ya está en uso no
        // se apaga con Enter, solo con su botón), Espacio = ver su ejemplo
        else if (ev.key === Qt.Key_Return || ev.key === Qt.Key_Enter) {
            var k = raiz.focoVivo
            if (k === "+t" || k === "+l") raiz.subirYa(k); else if (!raiz.dato(k).usada) raiz.usar(k)
            ev.accepted = true
        }
        else if (ev.key === Qt.Key_Space) { if (raiz.dato(raiz.focoVivo).video) raiz.ver(raiz.focoVivo); ev.accepted = true }
    }
    property real ruedaAc: 0
    property real ruedaT: 0
    WheelHandler {
        acceptedDevices: PointerDevice.Mouse | PointerDevice.TouchPad
        onWheel: (ev) => {
            var paso = ev.angleDelta.y !== 0 ? ev.angleDelta.y : ev.angleDelta.x
            var ahora = Date.now()
            if (ahora - raiz.ruedaT > 600) raiz.ruedaAc = 0          // un gesto nuevo
            raiz.ruedaAc += paso
            if (Math.abs(raiz.ruedaAc) >= 100 && ahora - raiz.ruedaT > 150) {
                raiz.mover(raiz.ruedaAc > 0 ? -1 : 1); raiz.ruedaAc = 0; raiz.ruedaT = ahora
            }
        }
    }

    // ---------------------------------------------------------------- el resplandor de la portada que se mira
    // La portada reducida a unas decenas de puntos y muy desenfocada, detras de la pantalla: queda como una mancha de su
    // color que asoma alrededor y se pierde en el negro antes de llegar a los bordes (el desenfoque la deja sin orillas).
    // (24-dic, MEDIDO: todas dentro de UNA mancha se rehacía en cada cuadro del viaje y pedía otro: 120 por segundo) cada portada tiene
    // la suya, hecha una vez, y al pasar solo se cruzan.
    Repeater {
        model: raiz.claves
        Item {
            readonly property real w: raiz.peso(index)
            width: Math.round(raiz.pantW * 1.16); height: Math.round(raiz.pantH * 0.86)
            x: Math.round((raiz.width - width) / 2); y: raiz.pantY + Math.round(raiz.pantH * 0.30)
            opacity: (0.42 + 0.40 * raiz.late) * raiz.sale(0) * w; visible: w > 0.001 && modelData.charAt(0) !== "+"
            layer.enabled: visible; layer.smooth: true; layer.textureSize: Qt.size(64, 36)
            layer.effect: MultiEffect { blurEnabled: true; blur: 1.0; blurMax: 64; blurMultiplier: Math.max(1, raiz.pantH / 180)
                                        autoPaddingEnabled: true }
            Image { anchors.fill: parent; source: modelData.charAt(0) === "+" ? "" : (raiz.dato(modelData).portada || "")
                asynchronous: true; sourceSize: Qt.size(48, 27); fillMode: Image.Stretch; smooth: true }
        }
    }

    // ---------------------------------------------------------------- las pantallas
    Item {              // la forma de la pantalla (esquinas redondas): una sola mascara para todas
        id: mascP
        width: raiz.pantW; height: raiz.pantH; visible: false; layer.enabled: true
        Rectangle { anchors.fill: parent; radius: raiz.radio; color: "black" }
    }
    Repeater {
        model: raiz.claves
        Pantalla { clave: modelData; i: index }
    }
    // (23-dic, mejora 2833, VISTO: las vecinas acababan en un corte recto a 22 px del borde de la ventana, con el número a
    // medias) por los lados se pierden en el negro del fondo
    Repeater {
        model: raiz._p2833 ? 2 : 0
        Rectangle {
            z: 11; width: Math.round(Math.max(0, (raiz.width - raiz.pantW) / 2) * 0.62); height: Math.round(raiz.pantH * 0.62)
            x: index ? raiz.width - width + 1 : -1; y: raiz.pantY + Math.round(raiz.pantH * 0.19)      // (la vecina mide 0,6)
            gradient: Gradient { orientation: Gradient.Horizontal
                GradientStop { position: index ? 1 : 0; color: "#FF080808" }
                GradientStop { position: index ? 0.55 : 0.45; color: "#90080808" }
                GradientStop { position: index ? 0 : 1; color: "#00080808" } }
        }
    }

    // ---------------------------------------------------------------- debajo: nombre, para que es y sus botones
    Item {
        id: pie
        width: raiz.width; height: raiz.pieAlto
        y: raiz.pantY + raiz.pantH + raiz.px(22)
        transform: Translate { id: pieMov }
        readonly property bool sub: !!raiz.actual.subir
        Text {
            id: nombreT
            anchors.horizontalCenter: parent.horizontalCenter
            width: Math.min(implicitWidth, raiz.width - raiz.px(160)); elide: Text.ElideRight
            opacity: raiz.sale(0.28); transform: Translate { y: raiz.px(26) * (1 - raiz.sale(0.28)) }
            text: raiz.actual.auto && raiz.actual.portada ? "" : qsTr(raiz.actual.titulo || "")      // (las automáticas lo llevan escrito en su cartel: no dos veces)
            color: "white"
            font.family: raiz.familia; font.pixelSize: raiz.px(62); font.weight: Font.Light; font.letterSpacing: raiz.px(1)
        }
        // lo que dura, su ritmo y lo demás, en dibujos
        Row {
            id: datosP
            anchors.horizontalCenter: parent.horizontalCenter
            readonly property var a: raiz.actual
            readonly property bool hay: !!a.dur || tira.hay || a.planos > 0 || a.fotos > 0
            y: raiz.px(nombreT.text === "" ? 14 : 88); height: hay ? raiz.px(48) : 0; spacing: raiz.px(30)
            opacity: raiz.sale(0.36); transform: Translate { y: raiz.px(26) * (1 - raiz.sale(0.36)) }
            Dato { anchors.verticalCenter: parent.verticalCenter; visible: !!datosP.a.dur; icono: "reloj"; texto: datosP.a.dur || ""; tam: raiz.px(32); letra: raiz.familia; vivo: raiz._p3280 && raiz.activa; peso: Font.Medium }
            // (en oro, las fotos de la intro)
            TiraCortes { id: tira; anchors.verticalCenter: parent.verticalCenter; width: Math.min(raiz.px(620), raiz.width * 0.42); height: raiz.px(30); cortes: datosP.a.cortes || []; enOro: datosP.a.fotos || 0; vivo: raiz.activa
                Connections { target: raiz; function onEntro() { if (raiz._p3280) tira.pasa(420 + aguarda.duration) } } }
            Dato { anchors.verticalCenter: parent.verticalCenter; visible: !tira.hay && (datosP.a.planos || 0) > 0; icono: "corte"; valor: datosP.a.planos || 0; tam: raiz.px(32); letra: raiz.familia; vivo: raiz._p3280 && raiz.activa; peso: Font.Medium; pista: "Los cortes, al ritmo de su canción" }
            Dato { anchors.verticalCenter: parent.verticalCenter; visible: !tira.hay && (datosP.a.fotos || 0) > 0; icono: "foto"; valor: datosP.a.fotos || 0; tam: raiz.px(32); letra: raiz.familia; vivo: raiz._p3280 && raiz.activa; peso: Font.Medium; pista: "Las fotos de la intro" }
        }
        Item { anchors.fill: nombreT; Pista { texto: raiz.actual.detalle || "" } }
        Row {
            id: botones
            anchors.horizontalCenter: parent.horizontalCenter
            y: datosP.y + datosP.height + raiz.px(datosP.hay ? 28 : 14)
            spacing: raiz.px(16)
            // en una ventana angosta los tres se encogen juntos antes que salirse
            scale: Math.min(1, (raiz.width - raiz.px(60)) / Math.max(1, width)); transformOrigin: Item.Top
            opacity: raiz.sale(0.44); transform: Translate { y: raiz.px(26) * (1 - raiz.sale(0.44)) }
            Boton { escala: raiz.escala * 0.72; familia: raiz.familia; visible: !pie.sub
                activo: !!raiz.actual.hay
                principal: !!raiz.actual.usada
                icono: raiz.actual.usada ? "palomita" : "check"
                texto: raiz.actual.usada ? qsTr("En uso") : qsTr("Usar")
                onClic: raiz.usar(raiz.pieK) }
            Boton { escala: raiz.escala * 0.72; familia: raiz.familia; visible: !pie.sub && !!raiz.actual.video
                icono: "play"; texto: qsTr("Ver"); onClic: raiz.ver(raiz.pieK) }
            // (2-dic, la persona: «coloca abajo poner captions, ya que algunas plantillas no tienen y quisiera poner»)
            // se guarda por plantilla (accion «captions»: estado «captions_plantillas») y el video armado lleva las
            // frases del programa. La que ya trae los suyos lo dice, sin poder pulsarse: no se pondrian dos veces.
            Boton {
                id: botonCap
                escala: raiz.escala * 0.72; familia: raiz.familia
                visible: !pie.sub && !!raiz.actual.hay && raiz.actual.captions_ok !== false
                readonly property bool trae: !!raiz.actual.trae_captions
                activo: !trae
                principal: !trae && !!raiz.actual.captions
                icono: trae || raiz.actual.captions ? "palomita" : "texto"      // (la palomita dice que los lleva)
                texto: "Captions"
                onClic: if (!trae) raiz.accion("captions", raiz.pieK === "p2" ? "p2" : raiz.pieK.slice(2))
                Pista { texto: botonCap.trae ? "Trae sus captions" : raiz.actual.captions ? "Con captions" : "Poner captions" }
            }
            // en las de subir, «Elegir video». Se crea al llegar a ellas, ya con su tamaño: un boton blanco (principal)
            // que cambia de ancho estando blanco —o que nace escondido y luego cambia la escala— deja su resplandor
            // (el MultiEffect de Vidrio) con la textura del tamaño anterior, corrido a un lado. VISTO en la ventana y
            // reproducido aparte: «En uso» → «Elegir video» en el mismo boton lo saca; uno recien creado, no.
            Loader {
                active: pie.sub; visible: active
                sourceComponent: Boton { escala: raiz.escala * 0.72; familia: raiz.familia
                    principal: true; icono: "carpeta"; texto: qsTr("Elegir")
                    onClic: raiz.subirYa(raiz.pieK) }
            }
        }
    }

    // ---------------------------------------------------------------- los puntos del carrusel (clic = ir)
    // (24-dic, MEDIDO: en una Row, el punto que crece obligaba a recolocarla y a otro cuadro en cada cuadro) cada uno sabe su sitio
    Item {
        id: puntos
        anchors.horizontalCenter: parent.horizontalCenter
        y: raiz.pantY + raiz.pantH + raiz.pieBase - raiz.px(58); height: raiz.px(40)
        readonly property real spacing: raiz.px(14)
        readonly property int normales: raiz.claves.filter(function (k) { return k.charAt(0) !== "+" }).length      // (los «+» van al final y no crecen)
        function abre(i) { var g = raiz.grupoDe(raiz.claves[i]); return raiz._p2504 && g !== "" && raiz.claves.length > 1 && (i === 0 || raiz.grupoDe(raiz.claves[i - 1]) !== g) }
        function letras(i) { return abre(i) ? (raiz.grupoDe(raiz.claves[i]) === "Largos" ? g2.advanceWidth : g1.advanceWidth) + raiz.px(i ? 34 : 14) : 0 }
        readonly property var sitios: { var r = [], x = 0
            for (var i = 0; i < raiz.claves.length; i++) { r.push(x); x += letras(i) + raiz.px(i < normales ? 14 : 22) + spacing }
            r.push(x); return r }
        function sitio(i) { return (sitios[i] || 0) + raiz.px(44) * Math.max(0, Math.min(1, Math.min(i, normales) - raiz.pos)) }
        width: Math.max(0, sitio(raiz.claves.length) - spacing)
        TextMetrics { id: g1; text: qsTr("Tráilers"); font.family: raiz.familia; font.pixelSize: raiz.px(20) }
        TextMetrics { id: g2; text: qsTr("Largos"); font.family: raiz.familia; font.pixelSize: raiz.px(20) }
        opacity: raiz.sale(0.56); transform: Translate { y: raiz.px(18) * (1 - raiz.sale(0.56)) }
        visible: !raiz._p2205 || raiz.claves.length > 1         // (mejora 2205) con una sola pantalla no hay qué pasar
        Repeater {
            model: raiz.claves
            Item {
                id: pt
                readonly property real w: raiz.peso(index)
                readonly property bool mas: modelData.charAt(0) === "+"
                readonly property real enc: zonaPt.containsMouse ? 1 : 0
                readonly property string grupo: raiz.grupoDe(modelData)
                readonly property bool abre: puntos.abre(index)
                readonly property real extra: puntos.letras(index)
                readonly property real punto: mas ? raiz.px(22) : raiz.px(14) + raiz.px(44) * w
                x: puntos.sitio(index); width: punto + extra; height: raiz.px(40)
                Text { id: etqG; visible: pt.abre; x: index ? raiz.px(20) : 0; anchors.verticalCenter: parent.verticalCenter
                    text: qsTr(pt.grupo); color: "white"; font.family: raiz.familia; font.pixelSize: raiz.px(20)
                    opacity: raiz.grupoDe(raiz.focoVivo) === pt.grupo ? 0.85 : 0.38
                    Behavior on opacity { NumberAnimation { duration: 260; easing.type: Easing.OutCubic } } }
                Rectangle { visible: !pt.mas; anchors.verticalCenter: parent.verticalCenter; x: pt.extra; width: pt.punto; height: Math.max(3, raiz.px(6)); radius: height / 2
                    color: "white"; opacity: Math.min(1, 0.28 + 0.72 * pt.w + 0.3 * pt.enc) }
                Item { visible: pt.mas; anchors.verticalCenter: parent.verticalCenter; x: pt.extra + (pt.punto - width) / 2; width: raiz.px(18); height: width
                    opacity: Math.min(1, 0.34 + 0.66 * pt.w + 0.3 * pt.enc)
                    Rectangle { anchors.centerIn: parent; width: parent.width; height: Math.max(2, raiz.px(4)); radius: height / 2; color: "white" }
                    Rectangle { anchors.centerIn: parent; height: parent.height; width: Math.max(2, raiz.px(4)); radius: width / 2; color: "white" } }
                // (15-dic, mejora 1156) zona de clic de 24 px como mínimo (a escala 0,42 el punto quedaba en ~11 px):
                // alta 24 y ancha hasta llenar el hueco con la vecina, sin pisarla
                MouseArea { id: zonaPt; anchors.centerIn: parent; anchors.horizontalCenterOffset: pt.extra / 2; hoverEnabled: true
                    width: raiz._p1156 ? Math.max(pt.punto + 2 * raiz.px(6), Math.min(24, pt.punto + puntos.spacing)) : pt.punto + 2 * raiz.px(6)
                    height: raiz._p1156 ? Math.max(parent.height + 2 * raiz.px(6), 24) : parent.height + 2 * raiz.px(6)
                    cursorShape: Qt.PointingHandCursor; onClicked: raiz.foco = modelData }
            }
        }
    }

    // ---------------------------------------------------------------- (9-dic) «Ver más»: las intros de fotos
    // (la persona: «en la página de Horizontal abajo deja un icono de ver más y metes estas intros, y la que seleccione
    // le aplicas la intro; esto aplica para todos los horizontales») Abajo a la derecha, a la altura de los puntos:
    // dice la intro en uso y abre las de composición (accion «mas_intros»: trailer_xv._mas_intros). Si no cabe junto
    // a los puntos, queda solo el icono. (24-dic) «Ver más» es una flecha.
    // (22-dic, mejora 2546, la persona: «mejora el final», «dame propuestas») debajo de la de la intro, la del FINAL del
    // tráiler: con qué composición de fotos cierra (accion «mas_finales»: trailer_xv._mas_finales). Las dos del mismo
    // ancho; si no caben junto a los puntos o a los botones, quedan solo los iconos.
    readonly property real pastW: Math.max(masIntros.entero, masFinal.entero)
    readonly property bool pastChica: width - margen - pastW < Math.max(puntos.x + puntos.width,
                                          (width + botones.width * botones.scale) / 2) + px(24)
    PastillaVista {
        id: masIntros
        objectName: "verMasIntros"
        rotulo: qsTr("Intro"); pide: "mas_intros"
        enUso: (raiz.d.intros && raiz.d.intro >= 0 && raiz.d.intros[raiz.d.intro]) || "Zoom"
        y: raiz.pantY + raiz.pantH + raiz.pieBase - raiz.px(69) - (masFinal.visible ? raiz.px(74) : 0)
        llegaPastilla: raiz.sale(0.6)
        Grid {                                       // cuatro fotos que se abren al pasar el ratón
            parent: masIntros.icono; anchors.centerIn: parent; columns: 2
            spacing: masIntros.encima ? raiz.px(6) : raiz.px(3)
            Behavior on spacing { NumberAnimation { duration: 220; easing.type: Easing.OutBack; easing.overshoot: 2.5 } }
            Repeater { model: 4
                Rectangle { width: raiz.px(10); height: width; radius: raiz.px(3); color: "#E2B04F" } }
        }
    }
    PastillaVista {
        id: masFinal
        objectName: "verMasFinales"
        visible: !!raiz.d.final_nombre
        rotulo: qsTr("Final"); pide: "mas_finales"
        enUso: raiz.d.final_nombre === "Como la intro" ? "Igual" : raiz.d.final_nombre || ""
        y: raiz.pantY + raiz.pantH + raiz.pieBase - raiz.px(69)
        llegaPastilla: raiz.sale(0.66)
        Rectangle {                                  // una foto con su margen para el nombre: se ladea al pasar el ratón
            parent: masFinal.icono; anchors.centerIn: parent
            width: raiz.px(22); height: raiz.px(26); radius: raiz.px(3); color: "#E2B04F"; antialiasing: true
            rotation: masFinal.encima ? -10 : 0
            Behavior on rotation { NumberAnimation { duration: 260; easing.type: Easing.OutBack; easing.overshoot: 2.5 } }
            Rectangle { x: raiz.px(3); y: raiz.px(3); width: parent.width - raiz.px(6); height: raiz.px(14)
                radius: raiz.px(1); color: "#14181B"; antialiasing: true }
        }
    }

    // (21-dic, mejora 2393, la persona: «en la página horizontal, una opción para cambiar a música cristiana en todas
    // las plantillas») a la izquierda, a la altura de «Intro · Ver más»: una pastilla con su cruz y su interruptor.
    // Si llega a los puntos, queda sin la letra.
    Item {
        id: cristiana
        objectName: "musicaCristiana"
        readonly property real entero: cruzC.width + txtC.implicitWidth + intC.width + raiz.px(24) + raiz.px(48)
        readonly property bool chica: raiz.margen + entero > puntos.x - raiz.px(24)
        width: chica ? cruzC.width + intC.width + raiz.px(12) + raiz.px(44) : entero; height: raiz.px(62)
        x: raiz.margen
        y: raiz.pantY + raiz.pantH + raiz.pieBase - raiz.px(69)
        opacity: raiz.sale(0.6); transform: Translate { y: raiz.px(18) * (1 - raiz.sale(0.6)) }
        Rectangle {
            anchors.fill: parent; radius: height / 2
            color: zonaC.containsMouse ? Qt.rgba(1, 1, 1, 0.10) : Qt.rgba(1, 1, 1, 0.04)
            Behavior on color { ColorAnimation { duration: 180 } }
            border.width: 1
            border.color: intC.v ? Qt.rgba(226 / 255, 176 / 255, 79 / 255, 0.60)
                                 : Qt.rgba(1, 1, 1, zonaC.containsMouse ? 0.30 : 0.14)
            Behavior on border.color { ColorAnimation { duration: 220 } }
        }
        MouseArea { id: zonaC; anchors.fill: parent; hoverEnabled: true; acceptedButtons: Qt.NoButton }
        Row {
            anchors.centerIn: parent; spacing: raiz.px(12)
            Item {                                   // la cruz: crece un poco al encender
                id: cruzC
                anchors.verticalCenter: parent.verticalCenter; width: raiz.px(20); height: raiz.px(28)
                scale: intC.v ? 1 : 0.84; opacity: intC.v ? 1 : 0.7
                Behavior on scale { NumberAnimation { duration: 260; easing.type: Easing.OutBack; easing.overshoot: 2.0 } }
                Behavior on opacity { NumberAnimation { duration: 200 } }
                Rectangle { anchors.horizontalCenter: parent.horizontalCenter; width: raiz.px(4); height: parent.height
                    radius: width / 2; color: "#E2B04F" }
                Rectangle { y: raiz.px(7); width: parent.width; height: raiz.px(4); radius: height / 2; color: "#E2B04F" }
                Estallido { id: chispaCr; anchors.centerIn: parent; width: raiz.px(150); height: width; n: 12; vivo: raiz.activa }
            }
            Text { id: txtC; anchors.verticalCenter: parent.verticalCenter; visible: !cristiana.chica
                text: qsTr("Cristiana"); color: intC.v ? "#FFFFFF" : "#D5DDE0"
                Behavior on color { ColorAnimation { duration: 160 } }
                font.family: raiz.familia; font.pixelSize: raiz.px(22) }
            Interruptor { id: intC; anchors.verticalCenter: parent.verticalCenter; escala: raiz.escala
                si: !!raiz.d.cristiana
                onCambiado: (si) => { if (si && raiz._p3280) chispaCr.da(60); raiz.accion("cristiana", si) } }
        }
    }

    // ---------------------------------------------------------------- guardado, sin verse
    // (1.9.33 y 1.9.35, la persona: «elimina eso») la barra de Música e Intro y el Speed ramp ya no se ven: quedan las
    // de siempre (la música segun el tipo de evento, la intro Zoom, el speed ramp apagado). Aqui siguen enteros, sin
    // crearse: con `guardados` vuelven.
    property bool guardados: false
    Loader {
        active: raiz.guardados
        sourceComponent: Component {
            Item {
                width: raiz.width; height: raiz.alto
                // (1.9.1, la persona: «agrega la opción en Tráiler de speed ramp»; 1.9.35, «elimina eso»: ya no se ve, queda
                // como este guardado —apagado de fabrica—)
                Row {
                    y: raiz.alto - raiz.px(300)
                    anchors.horizontalCenter: parent.horizontalCenter
                    spacing: px(14)
                    Image { anchors.verticalCenter: parent.verticalCenter; width: px(26); height: width
                        source: "image://icono/rayo/E2B04F/" + width; sourceSize: Qt.size(width * 4, height * 4) }
                    Text { anchors.verticalCenter: parent.verticalCenter; text: qsTr("Speed ramp"); color: "#D5DDE0"
                        font.family: raiz.familia; font.pixelSize: px(24) }
                    Text { anchors.verticalCenter: parent.verticalCenter; text: qsTr("· rápido y cámara lenta en tomas de acción"); color: "#9DB0B6"
                        font.family: raiz.familia; font.pixelSize: px(21) }
                    Item { width: px(6); height: 1 }
                    Interruptor { anchors.verticalCenter: parent.verticalCenter; escala: raiz.escala; si: !!raiz.d.speed_ramp
                        onCambiado: (si) => raiz.accion("speed_ramp", si) }
                }
            Rectangle {
                id: barra
                // (1.9.33, la persona: «elimina eso») sin la barra de Música e Intro: quedan las de siempre (la música segun el
                // tipo de evento y la intro Zoom)
                x: raiz.margen; width: raiz.width - 2 * raiz.margen
                y: raiz.alto - height - px(36); height: filas.implicitHeight + px(56)
                radius: px(40); color: Qt.rgba(5 / 255, 6 / 255, 7 / 255, 0.74)
                border.width: 1; border.color: Qt.rgba(1, 1, 1, 0.12)
                Column {
                    id: filas
                    x: px(40); y: px(28); width: parent.width - px(80)
                    spacing: px(18)
                    // la musica
                    Item {
                        width: parent.width; height: px(60)
                        Text { id: rotM; anchors.verticalCenter: parent.verticalCenter; text: qsTr("MÚSICA"); color: "#E2B04F"; width: px(150)
                            font.family: raiz.familia; font.pixelSize: px(21); font.weight: Font.DemiBold; font.letterSpacing: px(5) }
                        Flickable {
                            x: rotM.width; y: -px(30); height: parent.height + px(30) + px(4)
                            width: parent.width - rotM.width - escuchar.width - px(20)
                            contentWidth: filaM.implicitWidth; clip: contentWidth > width; interactive: contentWidth > width
                            flickableDirection: Flickable.HorizontalFlick
                        Row {
                            id: filaM
                            y: px(30); height: px(60); spacing: px(12)
                            Repeater {
                                model: raiz.estilosL
                                Chip {
                                    readonly property var info: raiz.info[modelData.toLowerCase()] || ["nota", "", "#2BD08C", "#0B4A3B"]
                                    elegida: raiz.d.estilo === index
                                    texto: modelData; icono: info[0]; pista: info[1]
                                    retraso: index * 30
                                    onElegir: raiz.accion("estilo", index)
                                    onDoble: raiz.accion("oir", index)
                                }
                            }
                        }
                        }
                        Row {
                            id: escuchar
                            anchors.right: parent.right; anchors.verticalCenter: parent.verticalCenter; spacing: px(14)
                            Text { anchors.verticalCenter: parent.verticalCenter; color: "#9DB0B6"; text: qsTr("Escuchar")
                                font.family: raiz.familia; font.pixelSize: px(23) }
                            Redondo { anchors.verticalCenter: parent.verticalCenter; onClic: raiz.accion("oir", Math.max(0, raiz.d.estilo || 0)) }
                        }
                    }
                    Rectangle { width: parent.width; height: 1; color: Qt.rgba(1, 1, 1, 0.08) }
                    // la intro y el speed ramp
                    Item {
                        width: parent.width; height: px(60)
                        Text { id: rotI; anchors.verticalCenter: parent.verticalCenter; text: qsTr("INTRO"); color: "#E2B04F"; width: px(150)
                            font.family: raiz.familia; font.pixelSize: px(21); font.weight: Font.DemiBold; font.letterSpacing: px(5) }
                        Flickable {
                            x: rotI.width; y: -px(30); height: parent.height + px(30) + px(4)
                            width: parent.width - rotI.width - verMas.width - px(20)
                            contentWidth: filaI.implicitWidth; clip: contentWidth > width; interactive: contentWidth > width
                            flickableDirection: Flickable.HorizontalFlick
                        Row {
                            id: filaI
                            y: px(30); height: px(60); spacing: px(12)
                            Repeater {
                                model: raiz.introsL
                                Chip {
                                    id: pi
                                    readonly property string clave: modelData.toLowerCase()
                                    readonly property var ritmo: raiz.ritmos[clave] || [5, 5, 5, 5, 5, 5, 5, 5]
                                    elegida: raiz.d.intro === index
                                    visible: index < raiz.introsBase || elegida
                                    texto: modelData
                                    pista: raiz.textosIntro[clave] || ""
                                    retraso: 180 + index * 30
                                    conVer: true
                                    onElegir: raiz.accion("intro", index)
                                    onDoble: raiz.accion("ver_intro", index)
                                    onVer: raiz.accion("ver_intro", index)
                                    // las 8 fotos de la intro como barritas a su ritmo; la que «suena» se ilumina
                                    Row {
                                        id: barrasI
                                        parent: pi.contenido
                                        spacing: px(2)
                                        property int foco: 0
                                        Repeater {
                                            model: 8
                                            Rectangle {
                                                width: Math.max(px(3), px(34) * (pi.ritmo[index] || 5) / 40); height: px(18); radius: px(2)
                                                anchors.verticalCenter: parent.verticalCenter
                                                color: index === barrasI.foco && (pi.elegida || pi.encima) ? (pi.elegida ? "#0B0F10" : "#E2B04F")
                                                       : (pi.elegida ? Qt.rgba(11 / 255, 15 / 255, 16 / 255, 0.40) : Qt.rgba(1, 1, 1, 0.25))
                                            }
                                        }
                                        Timer {
                                            running: raiz.activa && pi.visible && (pi.elegida || pi.encima)
                                            repeat: true
                                            interval: Math.max(60, (pi.ritmo[barrasI.foco] || 5) * 1000 / 24 * 2)
                                            onTriggered: barrasI.foco = (barrasI.foco + 1) % 8
                                        }
                                    }
                                }
                            }
                        }
                        }
                        // (9-dic, la persona: «abajo deja un icono de ver más y metes estas intros») las 10 de composición
                        Row {
                            id: verMas
                            anchors.right: parent.right; anchors.verticalCenter: parent.verticalCenter; spacing: px(14)
                            Text { anchors.verticalCenter: parent.verticalCenter; text: qsTr("Ver más")
                                color: zonaVM.containsMouse ? "#FFFFFF" : "#9DB0B6"
                                Behavior on color { ColorAnimation { duration: 160 } }
                                font.family: raiz.familia; font.pixelSize: px(23)
                                MouseArea { id: zonaVM; anchors.fill: parent; anchors.margins: -px(10); hoverEnabled: true
                                    cursorShape: Qt.PointingHandCursor; onClicked: raiz.accion("mas_intros", 0) } }
                            Redondo { anchors.verticalCenter: parent.verticalCenter; mas: true; onClic: raiz.accion("mas_intros", 0) }
                        }
                    }
                }
            }
            }
        }
    }

    // (26-nov) soltar un video en la pagina = subirlo como plantilla de tráiler
    DropArea {
        id: zonaSoltar
        anchors.fill: parent
        onDropped: (drop) => { if (drop.hasUrls) { raiz.esperaNueva = true; raiz.soltado(drop.urls); drop.accept() } }
    }

    // ------------------------------------------------------------------ (9-dic; 22-dic, la misma para la intro y el final)
    // la pastilla que dice lo que está en uso y abre sus ejemplos al pulsarla
    component PastillaVista: Item {
        id: pv
        property string rotulo: ""
        property string enUso: ""
        property string pide: ""
        property real llegaPastilla: 1
        property alias icono: icoPV
        readonly property bool encima: zonaPV.containsMouse || activeFocus || estrena
        // (29-dic, mejora 3280) al escoger otra, el nombre de antes sube y el nuevo llega de abajo, y el dibujo se abre un momento
        property bool estrena: false
        property string visto: ""
        Component.onCompleted: visto = enUso
        onEnUsoChanged: { if (visto === "" || !raiz._p3280 || raiz.sinMov || !raiz.activa || raiz.ent < 1) { cruceU.stop(); visto = enUso; estrena = false; usoPV.opacity = 1; subeU.y = 0 } else cruceU.restart() }
        SequentialAnimation { id: cruceU
            ParallelAnimation {
                NumberAnimation { target: usoPV; property: "opacity"; to: 0; duration: 110; easing.type: Easing.OutQuad }
                NumberAnimation { target: subeU; property: "y"; to: -raiz.px(12); duration: 110; easing.type: Easing.OutQuad } }
            ScriptAction { script: { pv.visto = pv.enUso; subeU.y = raiz.px(16); pv.estrena = true } }
            ParallelAnimation {
                NumberAnimation { target: usoPV; property: "opacity"; to: 1; duration: 220; easing.type: Easing.OutCubic }
                NumberAnimation { target: subeU; property: "y"; to: 0; duration: 320; easing.type: Easing.OutBack; easing.overshoot: 1.8 } }
            PauseAnimation { duration: 420 }
            ScriptAction { script: pv.estrena = false } }
        activeFocusOnTab: raiz._p2832                // (23-dic, mejora 2832)
        Keys.onReturnPressed: raiz.accion(pv.pide, 0)
        Keys.onEnterPressed: raiz.accion(pv.pide, 0)
        Keys.onSpacePressed: raiz.accion(pv.pide, 0)
        Anillo { de: pv; aire: raiz.px(5); grosor: raiz.px(3) }
        readonly property real entero: icoPV.width + txtPV.implicitWidth + usoPV.implicitWidth + masPV.width + raiz.px(38) + raiz.px(48)
        width: raiz.pastChica ? height : raiz.pastW; height: raiz.px(62)
        x: raiz.width - width - raiz.margen
        opacity: llegaPastilla; transform: Translate { y: raiz.px(18) * (1 - pv.llegaPastilla) }
        Rectangle {
            anchors.fill: parent; radius: height / 2
            color: pv.encima ? Qt.rgba(1, 1, 1, 0.10) : Qt.rgba(1, 1, 1, 0.04)
            Behavior on color { ColorAnimation { duration: 180 } }
            border.width: 1; border.color: Qt.rgba(1, 1, 1, pv.encima ? 0.30 : 0.14)
            scale: zonaPV.pressed ? 0.95 : 1
            Behavior on scale { NumberAnimation { duration: zonaPV.pressed ? 90 : 260; easing.type: zonaPV.pressed ? Easing.OutQuad : Easing.OutBack; easing.overshoot: 2.0 } }
        }
        Item { id: icoPV; anchors.verticalCenter: parent.verticalCenter; width: raiz.px(26); height: width
            x: raiz.pastChica ? (pv.width - width) / 2 : raiz.px(24) }
        Text { id: txtPV; anchors.verticalCenter: parent.verticalCenter; visible: !raiz.pastChica
            x: icoPV.x + icoPV.width + raiz.px(12)
            text: pv.rotulo; color: "#F4F5F5"
            font.family: raiz.familia; font.pixelSize: raiz.px(23); font.weight: Font.Medium }
        Text { id: usoPV; anchors.verticalCenter: parent.verticalCenter; visible: !raiz.pastChica
            x: masPV.x - width - raiz.px(12)
            text: qsTr(pv.visto); color: pv.encima ? "#D5DDE0" : "#8E9A9E"; transform: Translate { id: subeU }
            Behavior on color { ColorAnimation { duration: 160 } }
            font.family: raiz.familia; font.pixelSize: raiz.px(22) }
        Image { id: masPV; anchors.verticalCenter: parent.verticalCenter; visible: !raiz.pastChica
            x: pv.width - width - raiz.px(20) + (pv.encima && !raiz.sinMov ? raiz.px(4) : 0); width: raiz.px(22); height: width; opacity: pv.encima ? 1 : 0.6; mipmap: true
            Behavior on x { NumberAnimation { duration: 200; easing.type: Easing.OutCubic } }
            source: "image://icono/flecha/F4F5F5/" + Math.max(8, width); sourceSize: Qt.size(width * 4, height * 4) }
        Accessible.role: Accessible.Button; Accessible.name: rotulo + ": " + enUso

        MouseArea { id: zonaPV; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor
            onClicked: raiz.accion(pv.pide, 0) }
    }

    // ------------------------------------------------------------------ (6-dic) una pantalla del carrusel
    // dd = cuanto le falta para el centro (0 = es la que se mira): de ahi su sitio, su tamaño (la vecina, al 60 %) y lo
    // que se oscurece. Clic en una vecina = mirarla; doble clic = ver su ejemplo; en las de subir, clic = elegir video.
    component Pantalla: Item {
        id: c
        property string clave: ""
        property int i: 0
        readonly property var dat: raiz.dato(clave)
        readonly property bool subir: clave.charAt(0) === "+"
        readonly property real dd: i - raiz.pos - raiz.tope
        readonly property real ad: Math.abs(dd)
        readonly property real a: Math.min(1, ad)
        readonly property real e: raiz.sale(0.08 + 0.09 * Math.min(4, Math.abs(i - raiz.indice)))
        readonly property bool centro: i === raiz.indice
        property real enc: zonaC.containsMouse && (!centro || subir) ? 1 : 0
        // (6-dic, VISTO en la ventana: la portada de la Horizontal 2 trae las franjas negras del cine y la pantalla salia
        // con dos bandas) cuanto hay que acercar la portada para que sus franjas queden fuera: lo mide `lupa`
        property real zoom: 1
        property bool medida: false
        readonly property bool cerca: ad < 2.6          // solo se miden las que estan por verse (cargar la portada cuesta)
        onCercaChanged: lupa.mirar()
        Behavior on enc { NumberAnimation { duration: 180; easing.type: Easing.OutCubic } }
        width: raiz.pantW; height: raiz.pantH
        x: Math.round((raiz.width - width) / 2) + (dd < 0 ? -1 : 1) * (a * 0.722 + Math.max(0, ad - 1) * 0.467) * width
           + raiz.px(220) * (1 - e)
        y: raiz.pantY
        z: 10 - ad
        scale: 1 - 0.40 * a + 0.02 * enc
        // (VISTO en una ventana chica: de la segunda vecina asomaban 2 puntos de su esquina) solo se pinta si asoma de verdad
        readonly property real orilla: x + width * (1 - scale) / 2
        readonly property bool asoma: orilla < raiz.width - raiz.px(36) && orilla + width * scale > raiz.px(36)
        opacity: e * (1 - 0.45 * Math.max(0, Math.min(1, ad - 1)))
        visible: ad < 3.5 && e > 0 && asoma
        // el marco
        Rectangle { anchors.fill: parent; anchors.margins: -1; radius: raiz.radio + 1; color: "#0B0D0E"
            border.width: c.subir ? 0 : 1; border.color: Qt.rgba(1, 1, 1, 0.10 + 0.25 * c.enc) }
        // la portada, con las esquinas redondas
        Item {
            anchors.fill: parent; visible: !c.subir
            opacity: img.status === Image.Ready && c.medida ? 1 : 0
            Behavior on opacity { NumberAnimation { duration: 240; easing.type: Easing.OutCubic } }
            layer.enabled: visible; layer.smooth: true
            layer.effect: MultiEffect { maskEnabled: true; maskSource: mascP; maskThresholdMin: 0.5; maskSpreadAtMin: 1.0 }
            Image { id: img; anchors.fill: parent; source: c.subir ? "" : (c.dat.portada || ""); asynchronous: true
                fillMode: Image.PreserveAspectCrop; sourceSize.width: 1280; opacity: c.dat.hay ? 1 : 0.45
                scale: c.zoom }
        }
        // la portada en 16 x 90 puntos, detras del marco (no se ve): cuenta los renglones negros de arriba y de abajo
        Canvas {
            id: lupa
            z: -1; width: 16; height: 90; x: 2; y: 2
            readonly property string url: c.subir ? "" : (c.dat.portada || "")
            // (con la pagina escondida el lienzo aun no existe y lo pedido se perdia: se vuelve a pedir cuando ya esta)
            property string hecha: ""               // la portada ya medida
            onUrlChanged: { c.zoom = 1; hecha = ""; mirar() }
            onAvailableChanged: mirar()
            onImageLoaded: if (available) requestPaint()
            function mirar() {
                // (8-dic noche) la portada de una automática la hace el programa: no trae franjas de cine que quitar
                // (acercarla le cortaba el marco dorado por los lados)
                if (url === "" || c.dat.auto) { c.zoom = 1; c.medida = true; return }
                if (hecha === url) return
                c.medida = false
                if (!available || !c.cerca) return
                // (si la imagen ya estaba cargada, loadImage no avisa con imageLoaded: se pinta ya)
                if (!isImageLoaded(url) && !isImageError(url)) loadImage(url)
                if (isImageLoaded(url)) requestPaint()
            }
            onPaint: {
                if (url === "" || !isImageLoaded(url)) return
                var ctx = getContext("2d")
                ctx.clearRect(0, 0, width, height)
                ctx.drawImage(url, 0, 0, width, height)
                // (getImageData da puntos de PANTALLA: con Windows al 125 % el lienzo de 90 mide 112 y leyendo 90 nunca se
                // llegaba a la franja de abajo; se piden de más y el alto de verdad es hasta donde hay imagen)
                var alto = 300, p = ctx.getImageData(0, 0, 16, alto).data, n = 0
                while (n < alto && p[n * 64 + 3] > 200) n++
                function negro(y) {
                    for (var x = 0; x < 16; x++) { var k = (y * 16 + x) * 4; if (p[k] > 12 || p[k + 1] > 12 || p[k + 2] > 12) return false }
                    return true
                }
                var a = 0, b = 0, tope = Math.floor(n * 0.3)
                while (a < tope && negro(a)) a++
                while (b < tope && negro(n - 1 - b)) b++
                var f = Math.min(a, b)              // franjas parejas arriba y abajo (una toma oscura no cuenta)
                c.zoom = n >= 40 && f >= 0.03 * n && f < tope ? n / (n - 2 * (f + 1)) : 1
                c.medida = true; hecha = url
                unloadImage(url)                    // (la portada entera ya no hace falta aqui)
            }
        }
        Timer { interval: 900; running: !c.medida && lupa.available && c.cerca; onTriggered: c.medida = true }      // (si no se pudo medir, sale igual)
        Image { anchors.centerIn: parent; visible: !c.subir && !c.dat.portada; width: raiz.px(120); height: width; opacity: 0.6
            source: "image://icono/claqueta/9DB0B6/" + width; sourceSize: Qt.size(width * 2, height * 2) }
        // la vecina, mas oscura (se aclara con el raton encima)
        Rectangle { anchors.fill: parent; radius: raiz.radio; color: "#050607"
            opacity: 0.58 * c.a * (1 - 0.5 * c.enc); visible: !c.subir && opacity > 0.001 }
        // en uso: su palomita verde (24-dic: sin letras; el botón de abajo ya lo dice). Al centro, en su esquina; en las vecinas, del
        // lado que asoma (en la de la derecha la otra esquina la tapa la del centro)
        Rectangle {
            readonly property bool si: !c.subir && !!c.dat.usada
            readonly property real orla: raiz.orlaDe(c.dat.auto)      // (por dentro del marco dorado de una automática)
            width: Math.round(raiz.px(56) * (1 + 0.45 * c.a)); height: width; radius: width / 2; antialiasing: true; color: "#5CD69A"
            readonly property real tapa: c.width * (0.15 + 0.1 * Math.max(0, Math.min(1, c.ad - 1)))      // (lo que le tapa la de delante)
            x: c.dd > 0 ? orla + c.a * tapa : orla + c.a * (c.width - tapa - width - 2 * orla); y: orla
            property real k: si ? 1 : 0
            Behavior on k { SequentialAnimation {
                PauseAnimation { duration: raiz._p3280 && !raiz.sinMov && c.centro && si && raiz.ent >= 1 ? 230 : 0 }      // (cae cuando la luz del borde llega a su esquina)
                NumberAnimation { duration: raiz.sinMov ? 0 : 340; easing.type: Easing.OutBack; easing.overshoot: 2.2 } } }
            scale: 0.4 + 0.6 * k; opacity: Math.min(1, k * 1.6); visible: k > 0.01
            Image { anchors.centerIn: parent; width: Math.round(parent.width * 0.58); height: width; mipmap: true
                source: "image://icono/palomita/0B1211/32"; sourceSize: Qt.size(128, 128) }
        }
        // el nombre de la vecina, del lado que asoma (la portada de una automática ya trae el suyo)
        Text { visible: opacity > 0.01 && !c.subir && !c.dat.auto; opacity: c.a
            x: c.dd > 0 ? Math.round(c.width * 0.167) : Math.round(c.width * 0.833) - width
            anchors.bottom: parent.bottom; anchors.bottomMargin: Math.round(c.height * 0.05)
            width: Math.min(implicitWidth, c.width * 0.5); elide: Text.ElideRight
            text: c.dat.titulo || ""; color: "white"; style: Text.Raised; styleColor: Qt.rgba(0, 0, 0, 0.5)
            font.family: raiz.familia; font.pixelSize: Math.max(12, Math.round(c.height * 0.068)); font.weight: Font.Normal }
        // las de subir: el gesto que lo cuenta, en un hueco de borde partido (aquí se suelta un video)
        Loader { anchors.fill: parent; active: c.subir; asynchronous: true
            sourceComponent: Item {
                Rectangle { anchors.fill: parent; radius: raiz.radio; color: Qt.rgba(1, 1, 1, zonaSoltar.containsDrag ? 0.09 : 0.03 + 0.03 * c.enc) }
                Shape { anchors.fill: parent; preferredRendererType: Shape.CurveRenderer; opacity: zonaSoltar.containsDrag ? 1 : 0.42 + 0.4 * c.enc
                    ShapePath { strokeColor: zonaSoltar.containsDrag ? "#E2B04F" : "#F4F5F5"; strokeWidth: Math.max(1.4, raiz.px(2.6)); fillColor: "transparent"; strokeStyle: ShapePath.DashLine; dashPattern: [5, 5]; capStyle: ShapePath.RoundCap
                        PathRectangle { x: 1; y: 1; width: raiz.pantW - 2; height: raiz.pantH - 2; radius: raiz.radio } } }
                GestoPlantilla { id: gesto; anchors.fill: parent; vivo: raiz.activa; luz: 1 - 0.55 * c.a
                    // una vez al llegar a ella (cuando ya casi está en su sitio) o al entrar en la página; con el ratón encima, otra
                    Connections { target: c; function onCentroChanged() { if (!c.centro) gesto.para(); else if (raiz.listo) gesto.juega(300) } }
                    Connections { target: raiz; function onEntro() { if (c.centro) gesto.juega(380 + aguarda.duration, true) } }
                    Connections { target: zonaC; function onContainsMouseChanged() { if (zonaC.containsMouse && c.centro && !gesto.jugando) gesto.juega(120) } } }
                // a un lado, un «+»: la de poner otra
                Rectangle { anchors.centerIn: parent; width: Math.round(c.height * 0.26); height: width; radius: width / 2; antialiasing: true; opacity: c.a; visible: opacity > 0.01
                    color: Qt.rgba(8 / 255, 11 / 255, 12 / 255, 0.78); border.width: Math.max(1.5, raiz.px(4)); border.color: Qt.rgba(1, 1, 1, 0.55 + 0.45 * c.enc)
                    Rectangle { anchors.centerIn: parent; width: Math.round(parent.width * 0.4); height: Math.max(2, raiz.px(6)); radius: height / 2; color: "#F4F5F5"; antialiasing: true }
                    Rectangle { anchors.centerIn: parent; height: Math.round(parent.width * 0.4); width: Math.max(2, raiz.px(6)); radius: width / 2; color: "#F4F5F5"; antialiasing: true } }
            }
        }
        MouseArea { id: zonaC; anchors.fill: parent; hoverEnabled: true
            cursorShape: !c.centro || c.subir ? Qt.PointingHandCursor : Qt.ArrowCursor
            onClicked: { raiz.forceActiveFocus(); if (!c.centro) raiz.foco = c.clave; else if (c.subir) raiz.subirYa(c.clave) }
            onDoubleClicked: if (!c.subir && c.dat.video) raiz.ver(c.clave) }
    }

    // ------------------------------------------------------------------ (1.9.29) el ▶ redondo de vidrio verde
    component Redondo: Rectangle {
        id: rd
        signal clic()
        width: px(64); height: width; radius: width / 2; color: "transparent"
        Vidrio { anchors.fill: parent; radio: parent.radius; tinte: "#FFFFFF"; tinteA: 0.85; brillo: "#FFFFFF"; brilloA: 0.55; filo: 1.0; encima: zonaRd.containsMouse; apretado: zonaRd.pressed }
        scale: zonaRd.pressed ? 0.9 : (zonaRd.containsMouse ? 1.06 : 1)
        Behavior on scale { NumberAnimation { duration: zonaRd.pressed ? 90 : 260; easing.type: Easing.OutBack; easing.overshoot: 2.0 } }
        property bool mas: false                    // (9-dic) «Ver más»: cuatro fotos en vez del ▶
        Image { anchors.centerIn: parent; anchors.horizontalCenterOffset: px(2); width: px(28); height: width; visible: !rd.mas
            source: rd.mas ? "" : "image://icono/play/04150D/" + width; sourceSize: Qt.size(width * 4, height * 4) }
        Grid {                                       // se abren al pasar el ratón
            anchors.centerIn: parent; visible: rd.mas; columns: 2
            spacing: zonaRd.containsMouse ? px(6) : px(3)
            Behavior on spacing { NumberAnimation { duration: 220; easing.type: Easing.OutBack; easing.overshoot: 2.5 } }
            Repeater { model: rd.mas ? 4 : 0
                Rectangle { width: px(11); height: width; radius: px(3); color: "#04150D" } }
        }
        MouseArea { id: zonaRd; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: rd.clic() }
    }

    // ------------------------------------------------------------------ (1.9.32) una ficha de musica o de intro
    // Chica, de la barra de abajo: la elegida, blanca con letra oscura (como el instalador). `contenido` recibe lo de
    // adelante (las barritas de la intro); el texto de ayuda sale como globo encima. Clic = elegir, doble = oir / ver.
    component Chip: Item {
        id: o
        property string texto: ""
        property string icono: ""
        property string pista: ""
        property bool elegida: false
        property bool conVer: false
        property int retraso: 0
        readonly property bool encima: zonaO.containsMouse
        property alias contenido: frente
        signal elegir()
        signal doble()
        signal ver()
        width: fila.implicitWidth + px(40); height: px(58)
        // entra escalonada cada vez que se muestra la pagina
        opacity: 0
        Component.onCompleted: aparece.start()
        transform: Translate { id: subeO; y: 0 }
        Connections { target: raiz; function onEntro() {
            var q = typeof quieto !== "undefined" && quieto
            o.opacity = 0; subeO.y = q ? 0 : px(8); aparece.restart() } }
        SequentialAnimation { id: aparece
            PauseAnimation { duration: o.retraso }
            ParallelAnimation {
                NumberAnimation { target: o; property: "opacity"; to: 1; duration: 220; easing.type: Easing.OutCubic }
                NumberAnimation { target: subeO; property: "y"; to: 0; duration: 260; easing.type: Easing.OutQuint } } }
        Rectangle {
            anchors.fill: parent; radius: height / 2
            color: o.elegida ? "#F4F6F7" : (o.encima ? Qt.rgba(1, 1, 1, 0.09) : Qt.rgba(1, 1, 1, 0.03))
            Behavior on color { ColorAnimation { duration: 180 } }
            border.width: o.elegida ? 0 : 1
            border.color: Qt.rgba(1, 1, 1, o.encima ? 0.28 : 0.13)
            scale: zonaO.pressed ? 0.95 : 1
            Behavior on scale { NumberAnimation { duration: zonaO.pressed ? 90 : 260; easing.type: zonaO.pressed ? Easing.OutQuad : Easing.OutBack; easing.overshoot: 2.0 } }
        }
        Row {
            id: fila
            anchors.verticalCenter: parent.verticalCenter; x: px(20)
            spacing: px(10)
            Image { anchors.verticalCenter: parent.verticalCenter; visible: o.icono !== ""; width: px(22); height: width
                source: o.icono === "" ? "" : "image://icono/" + o.icono + "/" + (o.elegida ? "0B0F10" : "C9D2D5") + "/" + width
                sourceSize: Qt.size(width * 4, height * 4) }
            Item { id: frente; anchors.verticalCenter: parent.verticalCenter
                width: childrenRect.width; height: childrenRect.height }
            Text { anchors.verticalCenter: parent.verticalCenter; text: o.texto; color: o.elegida ? "#0B0F10" : "#D5DDE0"
                font.family: raiz.familia; font.pixelSize: px(23); font.weight: o.elegida ? Font.DemiBold : Font.Normal }
            // revisar_qml: ok (15-dic) solo en la barra «guardados» de Música e Intro, que ya no se crea (1.9.35): no corre
            Item { width: o.conVer && o.elegida ? px(34) : 0; height: 1
                Behavior on width { NumberAnimation { duration: 200; easing.type: Easing.OutCubic } } }  // revisar_qml: ok
        }
        MouseArea { id: zonaO; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor
            onClicked: o.elegir(); onDoubleClicked: o.doble() }
        // ▶ ver (la intro elegida)
        Rectangle {
            x: parent.width - width - px(10); anchors.verticalCenter: parent.verticalCenter
            width: px(38); height: width; radius: width / 2; color: zonaV.containsMouse ? "#0B0F10" : Qt.rgba(11 / 255, 15 / 255, 16 / 255, 0.12)
            Behavior on color { ColorAnimation { duration: 150 } }
            visible: opacity > 0; opacity: o.conVer && o.elegida ? 1 : 0
            Behavior on opacity { NumberAnimation { duration: 200; easing.type: Easing.OutCubic } }
            Image { anchors.centerIn: parent; anchors.horizontalCenterOffset: px(2); width: px(17); height: width
                source: "image://icono/play/" + (zonaV.containsMouse ? "FFFFFF" : "0B0F10") + "/" + width; sourceSize: Qt.size(width * 4, height * 4) }
            MouseArea { id: zonaV; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: o.ver() }
        }
        // el globo con su descripcion
        Rectangle {
            visible: false   // (1.9.33, la persona: «no me gusta que al pasar el mouse salga información»)
            Behavior on opacity { NumberAnimation { duration: 160; easing.type: Easing.OutCubic } }
            anchors.horizontalCenter: parent.horizontalCenter; y: -height - px(12); z: 50
            width: globo.implicitWidth + px(28); height: globo.implicitHeight + px(16); radius: px(12)
            color: "#0B0C0D"; border.width: 1; border.color: Qt.rgba(1, 1, 1, 0.14)
            Text { id: globo; anchors.centerIn: parent; text: o.pista; color: "#D5DDE0"
                font.family: raiz.familia; font.pixelSize: px(21) }
        }
    }
}
