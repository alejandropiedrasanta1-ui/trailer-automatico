// (1.7, parte 4) Pagina Plantillas (pestaña «Vertical»): las plantillas de video (Reels, TikTok, CapCut). Se pueden usar
// VARIAS (cada una sale como un video mas). Soltar un video encima = convertirlo en plantilla.
// (6-dic, la persona eligio la propuesta 4 «Baraja» de 5: «La propuesta 4 me gustó para vertical») Tres columnas:
//   izquierda  Boda | XV años; el nombre de la del frente en grande y fino, lo que dura, su RITMO dibujado (TiraCortes.qml: un
//              bloque por plano, que saltan a su compas al llegar la carta) y Usar / En uso, Ver, Captions
//   centro     el MAZO de portadas 9:16 que se pasa carta a carta (flechas ‹ · · › con un punto por carta, teclado, rueda, arrastrar
//              o clic en una de atras); las que estan en uso llevan su palomita verde
//   derecha    lo que sale en el evento: cuantos videos y cuanto duran; TODAS las plantillas con su miniatura, su nombre y su
//              interruptor (clic en la fila = verla en el mazo), el vertical de 1 min, los tres efectos y «Agregar»
// (24-dic, la persona: «menos texto es mejor, en vez de texto motion graphics») Se fueron «VIDEOS VERTICALES», «EN TU EVENTO», «EN
// TODAS», «así corta», «62 s · 26 planos · ritmo tranquilo» (dos veces) y «1 min 26 s en total». Mientras el programa prepara las suyas,
// se ve una plantilla armandose (PlantillaArmando.qml); si no hay ninguna, el gesto que dice que es (GestoPlantilla.qml). Nada escrito
// sale al pasar el raton (la persona, 1-dic).
// Python (PaginaQML) pone d = {lista: [{nombre, portada, dur, planos, cortes: [0-1], trae_captions}], marcadas, captions,
// opciones: [{clave, texto, si}], categoria, categorias: [{clave, texto, n}]} y hace accion("marcar" | "todas" | "opcion"
// | "agregar" | "categoria" | "ver" | "captions"). Antes: carrusel (1.7.8) y abanico (1.9.29).
import QtQuick
import QtQuick.Effects
import QtQuick.Shapes

Item {
    id: raiz
    // (1.8.4, auditoria) la pagina se ve (barra_qml.PaginaQML.sincronizar): sin esto sus animaciones infinitas
    // seguian con la pestaña escondida
    property bool activa: true
    property real escala: 0.6
    property string familia: "Segoe UI"
    property var d: ({})
    signal accion(string nombre, var valor)
    signal soltado(var urls)
    // las listas solo se renuevan si cambian (si no, el mazo rehace las portadas)
    property var listaL: []
    property var opcionesL: []
    onDChanged: {
        if (JSON.stringify(d.lista || []) !== JSON.stringify(listaL)) listaL = d.lista || []
        if (JSON.stringify(d.opciones || []) !== JSON.stringify(opcionesL)) opcionesL = d.opciones || []
        // (24-dic) los efectos van por su clave: al pulsar uno cambia su «si» y, por la lista, se rehacían los tres a mitad del gesto
        var c = opcionesL.map(function (o) { return o.clave })
        if (JSON.stringify(c) !== JSON.stringify(clavesOp)) clavesOp = c
    }
    property var clavesOp: []
    function opcion(k) { for (var i = 0; i < opcionesL.length; i++) if (opcionesL[i].clave === k) return opcionesL[i]; return ({}) }
    readonly property bool _quieto: typeof quieto !== "undefined" && quieto
    // (1.9.33, «mejora la adaptabilidad en pantallas») lo que se ve de la pagina a lo alto (Python,
    // barra_qml.PaginaQML._alto). La maqueta mide 2048 x 1010: en una ventana ancha y baja TODO se achica junto (f) para
    // caber sin barra de desplazamiento (f; hasta un 25 % mas que la escala de la ventana si hay sitio); en una alta
    // queda al centro
    property int altoZona: 0
    readonly property real zonaH: altoZona > 0 ? altoZona : Math.round(1010 * escala)
    readonly property real f: Math.max(0.30, Math.min(escala * 1.25, zonaH / 1010, width > 0 ? width / 2048 : escala))
    function px(v) { return Math.round(v * f) }
    implicitHeight: Math.max(303, zonaH)

    // (1.8.4) con movimiento reducido entra solo fundiendose (sin deslizar); «entro» avisa a las piezas que
    // escalonan su entrada (antes se animaban al crearse la pagina, escondida, y nunca se veia)
    signal entro()
    onEntro: if (carrusel.visible) carrusel.enfocar()     // (1.8.5) las flechas pasan las cartas
    function entrar(dx, espera) { var q = raiz._quieto; aguarda.duration = espera || 0
        opacity = 0; baja.x = q ? 0 : (dx || 0) * px(60); baja.y = (q || dx) ? 0 : px(14); entra.restart()
        if (q) { ent = 1; ent2 = 1 } else { entA.restart(); ent2A.restart() }
        entro() }   // (1.7.8) dx: +1 entra desde la derecha (pestaña de mas adelante), -1 desde la izquierda
    transform: Translate { id: baja }
    // (24-dic, mejora 2930) espera a que se vaya la página de antes, si la hay (barra_qml.PaginaQML.entra_ya)
    SequentialAnimation { id: entra
        PauseAnimation { id: aguarda; duration: 0 }
        ParallelAnimation {
            NumberAnimation { target: raiz; property: "opacity"; to: 1; duration: 200; easing.type: Easing.OutCubic }
            NumberAnimation { target: baja; property: "y"; to: 0; duration: 280; easing.type: Easing.OutQuint }
            NumberAnimation { target: baja; property: "x"; to: 0; duration: 300; easing.type: Easing.OutQuint } } }
    // la entrada escalonada de las piezas sale de UN reloj (ent: la pagina; ent2: lo de la categoria que se ve, que
    // vuelve a entrar al cambiar de Boda a XV): cada pieza toma su tramo con fase(desde ms, dura ms)
    property real ent: 1
    property real ent2: 1
    // (24-dic, mejora 2931) la misma entrada por partes, en 0,65 s y no en 1,3 (a esta página se viene muchas veces al día)
    readonly property real _prisa: typeof pulido !== "undefined" && !!pulido.m2931 ? 0.5 : 1
    NumberAnimation { id: entA; target: raiz; property: "ent"; from: 0; to: 1; duration: 1300 * raiz._prisa }
    NumberAnimation { id: ent2A; target: raiz; property: "ent2"; from: 0; to: 1; duration: 1300 * raiz._prisa }
    function _fase(e, a, dur) { var k = Math.max(0, Math.min(1, (e * 1300 - a) / (dur || 600))); return 1 - Math.pow(1 - k, 5) }
    function fase(a, dur) { return _fase(ent, a, dur) }
    function fase2(a, dur) { return _fase(ent2, a, dur) }

    readonly property var lista: listaL
    readonly property var marcadas: d.marcadas || []
    function usada(i) { return i >= 0 && i < lista.length && marcadas.indexOf(lista[i].nombre) >= 0 }
    function nombreBonito(n) { return (n || "").replace(/_/g, " ") }
    // (1.9.29) «PLANTILLA 1» -> «Plantilla 1» (solo si viene todo en mayusculas; «Boda de Ana» queda igual).
    // (6-dic) «XV 1» sigue «XV 1» (salia «Xv 1»)
    function nombreTitulo(n) { var t = nombreBonito(n)
        if (t !== t.toUpperCase()) return t
        // (23-dic, mejora 2833) «Automatico 1» lleva su tilde; por dentro el nombre no cambia
        return t.toLowerCase().replace(/(^|\s)\S/g, function (m) { return m.toUpperCase() }).replace(/(^|\s)Xv(?=\s|$)/g, "$1XV")
                .replace(/^Automatico(?=\s|$)/, _p2833 ? "Automático" : "Automatico") }
    readonly property bool _p2833: typeof pulido !== "undefined" && !!pulido.m2833
    readonly property bool _p3280: typeof pulido !== "undefined" && !!pulido.m3280
    // (mejora 2833, VISTO: «25 s» al lado de su portada, que dice «24 S»: 24,5 redondeado de dos maneras)
    function reloj(s) { s = Math.round((s || 0) - (_p2833 ? 0.01 : 0)); return Math.floor(s / 60) + ":" + (s % 60 < 10 ? "0" : "") + s % 60 }
    function iconoOpcion(k) { return k === "plantillas_texto" ? "texto" : (k === "plantillas_destellos" ? "brillo" : "capas") }
    function textoOpcion(o) { return ({ "plantillas_texto": "Título", "plantillas_destellos": "Destellos",
                                        "plantillas_fundidos": "Transiciones" })[o.clave] || o.texto }

    // ------------------------------------------------------------------ lo que sale en el evento
    readonly property int enUso: { var n = 0; for (var i = 0; i < lista.length; i++) if (usada(i)) n++; return n }
    readonly property real segundos: { var s = 0; for (var i = 0; i < lista.length; i++) if (usada(i)) s += lista[i].dur || 0; return s }
    // (21-dic, mejora 2518) el VERTICAL 1 min del programa también cuenta; enUso sigue siendo solo las plantillas (lo usa «Todas»)
    readonly property bool v1min: !!d.vertical1min
    readonly property int totalVideos: enUso + (v1min ? 1 : 0)
    readonly property real totalSeg: segundos + (v1min ? 60 : 0)
    property string _nombres: ""
    // otra lista (otra categoria, una plantilla nueva): vuelve la carta que se miraba en esa categoria y lo suyo entra
    property var _recuerdo: ({})
    onListaLChanged: {
        var L = listaL || []
        var nombres = L.map(function (c) { return c.nombre }).join("|")
        var otra = nombres !== _nombres
        _nombres = nombres
        if (otra) {
            var i = Math.max(0, Math.min(L.length - 1, _recuerdo[d.categoria || "boda"] || 0))
            carrusel.sinAnim = true; carrusel.currentIndex = i; carrusel.sinAnim = false
            if (!raiz._quieto && raiz.opacity > 0.5) ent2A.restart()
        }
    }

    // ================================================================== el lienzo: tres columnas
    Item {
        id: lienzo
        width: Math.max(px(1200), Math.min(raiz.width - px(154), px(2300)))
        height: px(956)
        x: Math.round((raiz.width - width) / 2)
        // en una ventana alta (pantalla vertical) no queda pegado arriba con media ventana vacia: al centro, un poco arriba
        y: Math.max(px(22), Math.round((raiz.zonaH - height) * 0.45))
        readonly property var actual: raiz.lista[carrusel.currentIndex] || ({})
        readonly property real mazoX: px(655) + Math.max(0, Math.round((bandejaCaja.x - px(34) - px(655) - mazo.width - px(168)) / 2))

        // ---------------------------------------------------------------- Boda | XV años
        Rectangle {
            id: cats
            readonly property var lista: raiz.d.categorias || []
            readonly property int cual: Math.max(0, (lista || []).map(function (c) { return c.clave }).indexOf(raiz.d.categoria || "boda"))
            readonly property real anchoP: px(183)
            width: lista.length * anchoP + px(10); height: px(59)
            visible: lista.length > 1
            radius: height / 2; antialiasing: true
            color: Qt.rgba(1, 1, 1, 0.04); border.width: 1; border.color: Qt.rgba(1, 1, 1, 0.12)
            opacity: raiz.fase(60, 600)
            Rectangle {
                x: px(5) + cats.cual * cats.anchoP; y: px(5)
                width: cats.anchoP; height: parent.height - px(10); radius: height / 2; antialiasing: true
                color: "#F4F5F5"
                Behavior on x { enabled: !raiz._quieto; NumberAnimation { duration: 320; easing.type: Easing.OutQuint } }
            }
            Row {
                x: px(5); anchors.verticalCenter: parent.verticalCenter
                Repeater {
                    model: cats.lista
                    Item {
                        objectName: "cat_" + modelData.clave
                        width: cats.anchoP; height: cats.height - px(10)
                        readonly property bool sel: index === cats.cual
                        Row {
                            anchors.centerIn: parent; spacing: px(10)
                            Text { text: modelData.texto
                                color: parent.parent.sel ? "#0B0D0E" : (zonaCat.containsMouse ? "#FFFFFF" : "#B7C1C4")
                                font.family: raiz.familia; font.pixelSize: px(22)
                                font.weight: parent.parent.sel ? Font.DemiBold : Font.Normal
                                Behavior on color { ColorAnimation { duration: 200 } } }
                            Text { visible: !!modelData.n; text: modelData.n || ""
                                color: parent.parent.sel ? "#6B7478" : "#6F7A7E"
                                font.family: raiz.familia; font.pixelSize: px(22)
                                Behavior on color { ColorAnimation { duration: 200 } } }
                        }
                        MouseArea { id: zonaCat; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor
                            onClicked: raiz.accion("categoria", modelData.clave) }
                    }
                }
            }
        }

        // ---------------------------------------------------------------- izquierda: la que se mira
        Item {
            id: izq
            visible: raiz.lista.length > 0
            x: 0; y: px(196)
            width: lienzo.mazoX - px(52); height: px(620)
            // el nombre, lo que dura y su ritmo: al pasar de carta se deslizan con ella (uno sale hacia arriba y el otro llega)
            Repeater {
                model: raiz.lista
                Item {
                    id: ficha
                    readonly property real dd: index - carrusel.foco
                    readonly property bool mira: index === carrusel.currentIndex
                    width: izq.width; height: px(330)
                    y: Math.round(dd * px(51))
                    opacity: Math.max(0, 1 - Math.abs(dd) * 2.4) * raiz.fase2(100, 600)
                    visible: opacity > 0.004
                    Text {
                        x: -px(6); width: parent.width; height: px(150)
                        text: qsTr(raiz.nombreTitulo(modelData.nombre)); color: "#FFFFFF"
                        verticalAlignment: Text.AlignVCenter
                        font.family: raiz.familia; font.pixelSize: px(128); font.weight: Font.Light; font.letterSpacing: -px(2.5)
                        fontSizeMode: Text.HorizontalFit; minimumPixelSize: px(54); elide: Text.ElideRight
                    }
                    Dato { y: px(164); icono: "reloj"; texto: raiz.reloj(modelData.dur); tam: px(50); letra: raiz.familia; peso: Font.Light; vivo: false }
                    // sus cortes: al llegar la carta saltan a su compás (una de 24 s pasa antes que una de 60)
                    TiraCortes {
                        id: ritmo
                        y: px(252); width: Math.min(px(560), parent.width); height: px(58)
                        cortes: ficha.visible ? (modelData.cortes || []) : []; vivo: raiz.activa; brillo: 0.8; dura: 800 + 14 * Math.min(90, modelData.dur || 0)
                        Connections { target: raiz; function onEnt2Changed() { if (raiz.ent2 === 0 && ficha.mira) ritmo.pasa(260) } }
                    }
                    onMiraChanged: if (mira && raiz.ent2 >= 1) ritmo.pasa(140)
                }
            }
            Row {
                id: botones
                y: px(382); spacing: px(16)
                scale: Math.min(1, izq.width / Math.max(1, width)); transformOrigin: Item.TopLeft
                readonly property bool us: raiz.usada(carrusel.currentIndex)
                Pildora {
                    objectName: "botonUsar"
                    ancho: px(206)
                    texto: botones.us ? qsTr("En uso") : qsTr("Usar"); icono: botones.us ? "palomita" : "check"
                    tipo: botones.us ? "verde" : "blanco"
                    opacity: raiz.fase(240, 600)
                    onClic: raiz.accion("marcar", lienzo.actual.nombre || "")
                }
                Pildora {
                    objectName: "botonVer"
                    ancho: px(150)
                    texto: qsTr("Ver"); icono: "play"
                    opacity: raiz.fase(330, 600)
                    onClic: raiz.accion("ver", lienzo.actual.nombre || "")
                }
                // (2-dic, la persona: «coloca abajo poner captions, ya que algunas plantillas no tienen y quisiera poner»)
                // «Poner captions» por plantilla (accion «captions»: estado «captions_plantillas»; al armar,
                // armar_ref.captions_propios). La palomita dice que los lleva; la que ya trae los suyos no se puede pulsar.
                Pildora {
                    id: botonCap
                    objectName: "botonCap"
                    ancho: px(200)
                    readonly property bool trae: !!lienzo.actual.trae_captions
                    readonly property bool puestos: (raiz.d.captions || []).indexOf(lienzo.actual.nombre) >= 0
                    readonly property string mirada: lienzo.actual.nombre || ""
                    onMiradaChanged: if (!raiz._quieto && raiz.ent >= 1) entradaCap.restart()
                    activo: !trae
                    tipo: !trae && puestos ? "verde" : "contorno"
                    icono: trae || puestos ? "palomita" : "texto"
                    texto: "Captions"
                    property real asoma: 1
                    opacity: raiz.fase(420, 600) * asoma * (trae ? 0.55 : 1)
                    NumberAnimation { id: entradaCap; target: botonCap; property: "asoma"; from: 0.25; to: 1; duration: 380; easing.type: Easing.OutCubic }
                    onClic: if (!trae) raiz.accion("captions", lienzo.actual.nombre || "")
                }
            }
        }

        // ---------------------------------------------------------------- sin plantillas: la invitacion a soltar
        Item {
            id: zonaVacia
            visible: raiz.lista.length === 0
            x: 0; y: px(96); width: bandejaCaja.x - px(40); height: px(820)
            opacity: raiz.fase(160, 700)
            readonly property bool preparando: !!raiz.d.prepara
            // (23-dic, mejora 2834) el programa está haciendo las suyas (minutos, la primera vez): una que se arma, y cuál va
            Loader { active: zonaVacia.visible && zonaVacia.preparando; anchors.fill: parent
                sourceComponent: Item {
                    PlantillaArmando { width: parent.width; height: px(690); vivo: raiz.activa }
                    Row { anchors.horizontalCenter: parent.horizontalCenter; y: px(738); spacing: px(20)
                        Aro { width: px(46); height: width; estado: "va"; f: -1; vivo: raiz.activa }
                        // («Automático 1: música de la plantilla «BODA 14» · lleva 0:22»: aquí, solo cuál)
                        Text { anchors.verticalCenter: parent.verticalCenter; color: "#F4F5F5"; font.family: raiz.familia; font.pixelSize: px(42); font.weight: Font.Light
                            text: { var m = /^([^:·]*\d+): /.exec(raiz.d.prepara || ""); return m ? qsTr(m[1]) : qsTr("Preparando") }
                            Pista { texto: raiz.d.prepara || "" } } } } }
            // ninguna: qué es una plantilla, y a soltar un video
            Loader { active: zonaVacia.visible && !zonaVacia.preparando && raiz.d.lista !== undefined; anchors.fill: parent
                sourceComponent: Item {
                    scale: soltar.containsDrag && !raiz._quieto ? 1.015 : 1
                    Behavior on scale { SpringAnimation { spring: 3.5; damping: 0.32; epsilon: 0.0005 } }
                    Rectangle { width: parent.width; height: px(700); radius: px(32); color: soltar.containsDrag ? Qt.rgba(1, 1, 1, 0.07) : Qt.rgba(1, 1, 1, 0.025); Behavior on color { ColorAnimation { duration: 220 } } }
                    Shape { width: parent.width; height: px(700); preferredRendererType: Shape.CurveRenderer; opacity: soltar.containsDrag ? 1 : 0.42
                        ShapePath { strokeColor: soltar.containsDrag ? "#E2B04F" : "#F4F5F5"; strokeWidth: Math.max(1.4, px(2.6)); fillColor: "transparent"; strokeStyle: ShapePath.DashLine; dashPattern: [5, 5]; capStyle: ShapePath.RoundCap
                            PathRectangle { x: 1; y: 1; width: zonaVacia.width - 2; height: px(700) - 2; radius: px(32) } } }
                    GestoPlantilla { id: gesto; width: parent.width; height: px(700); vertical: true; vivo: raiz.activa
                        Connections { target: raiz; function onEntro() { gesto.juega(420, true) } } }
                    Text { anchors.horizontalCenter: parent.horizontalCenter; y: px(732); color: "#FFFFFF"; text: qsTr("Un video que te guste")
                        font.family: raiz.familia; font.pixelSize: px(58); font.weight: Font.Light } } }
        }

        // ---------------------------------------------------------------- centro: el MAZO de portadas 9:16
        // La del frente, derecha y entera; las que esperan, detras: corridas a la derecha, un poco giradas, mas chicas y
        // oscuras (se ven 3); la que ya paso sale por la izquierda girando y se desvanece. «foco» va de una carta a la
        // otra por tiempo: de el salen la posicion de todas y la ficha de la izquierda.
        Item {
            id: carrusel
            objectName: "carrusel"
            visible: raiz.lista.length > 0
            x: lienzo.mazoX; y: px(8)
            width: mazo.width + px(168); height: px(940)
            focus: true
            activeFocusOnTab: true
            property int currentIndex: 0
            readonly property int count: raiz.lista.length
            property bool sinAnim: false
            property real foco: currentIndex
            Behavior on foco { enabled: !carrusel.sinAnim && !raiz._quieto
                NumberAnimation { duration: 460; easing.type: Easing.OutCubic } }
            onCurrentIndexChanged: { var r = raiz._recuerdo; r[raiz.d.categoria || "boda"] = currentIndex; raiz._recuerdo = r }
            // de la ultima a la primera (o un salto largo desde la bandeja): no pasan todas volando, el mazo se funde
            function enfocar() { _porClic = true; forceActiveFocus(); _porClic = false; _teclado = false }
            function ir(i, tecla) {
                if (tecla) { forceActiveFocus(); _teclado = true } else enfocar()
                if (count < 1) return
                i = ((i % count) + count) % count
                if (i === currentIndex) return
                if (Math.abs(i - currentIndex) > 3 && !raiz._quieto) { salto.destino = i; salto.restart() }
                else currentIndex = i
            }
            SequentialAnimation { id: salto
                property int destino: 0
                NumberAnimation { target: mazo; property: "opacity"; to: 0; duration: 120; easing.type: Easing.OutCubic }
                ScriptAction { script: { carrusel.sinAnim = true; carrusel.currentIndex = salto.destino; carrusel.sinAnim = false } }
                NumberAnimation { target: mazo; property: "opacity"; to: 1; duration: 240; easing.type: Easing.OutCubic } }
            Keys.onLeftPressed: ir(currentIndex - 1, true)
            Keys.onRightPressed: ir(currentIndex + 1, true)
            Keys.onUpPressed: ir(currentIndex - 1, true)
            Keys.onDownPressed: ir(currentIndex + 1, true)
            Keys.onReturnPressed: raiz.accion("marcar", (raiz.lista[currentIndex] || {}).nombre || "")
            Keys.onEnterPressed: raiz.accion("marcar", (raiz.lista[currentIndex] || {}).nombre || "")
            Keys.onSpacePressed: raiz.accion("marcar", (raiz.lista[currentIndex] || {}).nombre || "")

            Item {
                id: mazo
                width: px(477); height: px(848)
                Repeater {
                    model: raiz.lista
                    Portada {
                        id: carta
                        readonly property real dd: index - carrusel.foco
                        readonly property real atras: Math.min(3, Math.max(0, dd))        // esperando detras
                        readonly property real ida: Math.max(0, -dd)                       // ya paso: sale por la izquierda
                        readonly property real e: raiz.fase2(Math.min(4, Math.max(0, dd)) * 110, 800)
                        dato: modelData
                        width: mazo.width; height: mazo.height
                        centro: index === carrusel.currentIndex
                        usada: raiz.marcadas.indexOf(modelData.nombre) >= 0
                        z: dd < -0.02 ? 200 : 100 - Math.round(dd * 10)
                        x: Math.round(atras * px(45) - ida * px(270) + px(115) * (1 - e))
                        y: Math.round(atras * px(5) + ida * px(38))
                        rotation: atras * 3.6 - ida * 13
                        scale: 1 - atras * 0.055
                        transformOrigin: Item.Bottom
                        oscuro: Math.min(0.72, atras * 0.26)
                        opacity: (dd > 3.4 ? 0 : (dd > 2.6 ? (3.4 - dd) / 0.8 : 1)) * Math.max(0, 1 - ida * 1.7) * e
                        visible: opacity > 0.004
                        onTocar: { carrusel.enfocar(); if (centro) raiz.accion("marcar", modelData.nombre); else carrusel.ir(index) }
                        onPasar: (paso) => carrusel.ir(carrusel.currentIndex + paso)
                        onUsadaChanged: if (_lista && usada && centro && raiz._p3280 && raiz.activa && raiz.ent >= 1 && !raiz._quieto) mazo.celebra(modelData)
                    }
                }
                // (29-dic, mejora 3280) AL PONERLA EN EL VIDEO: la luz le da la vuelta desde abajo, la palomita estalla al pasar por ella, un
                // brillo la cruza y su copia vuela a su renglón de «en tu evento»
                function celebra(o) { filoV.da(); barreV.da(300); chispaV.da(390); vuelo.sale(o) }
                Item { z: 210; anchors.fill: parent
                    Item { anchors.fill: parent; anchors.margins: px(10); Barrido { id: barreV; anchors.fill: parent; vivo: raiz.activa; dura: 900 } }
                    Filo { id: filoV; anchors.fill: parent; radio: px(33); vivo: raiz.activa; uno: "#5DD696"; dos: "#F2FFF8"; linea: Math.max(1.6, px(3)) }
                    Estallido { id: chispaV; x: parent.width - px(38) - width / 2; y: px(38) - height / 2; width: px(280); height: width; vivo: raiz.activa; uno: "#5DD696"; dos: "#F2FFF8" } }
            }
            // pasar: ‹ · · ▬ · › (un punto por carta; en verde, las que están en uso; clic = ir)
            Item {
                id: pasa
                visible: carrusel.count > 1
                width: px(330); height: px(61); x: Math.round((mazo.width - width) / 2); y: px(875)
                opacity: raiz.fase(520, 600)
                Redondo { objectName: "flechaIzq"; izquierda: true; onClic: carrusel.ir(carrusel.currentIndex - 1) }
                Item { id: puntos; anchors.centerIn: parent; height: parent.height
                    readonly property real paso: Math.min(px(22), px(160) / Math.max(1, carrusel.count - 1))
                    width: paso * (carrusel.count - 1) + px(24)
                    Repeater { model: raiz.lista
                        Rectangle { readonly property real w: Math.max(0, 1 - Math.abs(index - carrusel.foco))      // (la larga empuja a las demás a los lados)
                            width: Math.min(puntos.paso * 0.62, px(9)) + px(16) * w; height: Math.max(3, px(7)); radius: height / 2; antialiasing: true
                            x: px(12) + index * puntos.paso + px(8) * (index > carrusel.foco ? 1 - w : index < carrusel.foco ? w - 1 : 0) - width / 2; y: (parent.height - height) / 2
                            color: raiz.marcadas.indexOf(modelData.nombre) >= 0 ? "#5DD696" : "#FFFFFF"; opacity: 0.34 + 0.66 * w
                            MouseArea { anchors.centerIn: parent; width: Math.max(parent.width, puntos.paso); height: Math.max(24, px(40)); cursorShape: Qt.PointingHandCursor; onClicked: carrusel.ir(index) } } } }
                Redondo { objectName: "flechaDer"; x: parent.width - width; onClic: carrusel.ir(carrusel.currentIndex + 1) }
            }
            // el anillo del teclado (solo si se llego con Tab o las flechas)
            Rectangle { x: -px(10); y: -px(10); width: mazo.width + px(20); height: mazo.height + px(20); radius: px(42)
                color: "transparent"; border.width: Math.max(1, px(2)); border.color: "#FFFFFF"
                opacity: carrusel.activeFocus && carrusel._teclado ? 0.5 : 0
                Behavior on opacity { NumberAnimation { duration: 160; easing.type: Easing.OutCubic } } }
            property bool _teclado: false
            property bool _porClic: false
            onActiveFocusChanged: _teclado = activeFocus && !_porClic
        }

        // ---------------------------------------------------------------- derecha: lo que sale en el evento
        Rectangle {
            id: bandejaCaja
            x: lienzo.width - width; y: 0
            width: px(527); height: raiz.lista.length > 0 ? lienzo.height : pie.height + px(60)
            radius: px(38); antialiasing: true
            color: Qt.rgba(1, 1, 1, 0.028); border.width: 1; border.color: Qt.rgba(1, 1, 1, 0.09)
            opacity: raiz.fase(140, 800)
            transform: Translate { x: px(64) * (1 - raiz.fase(140, 800)) }

            // cuantos videos de pie salen y lo que duran entre todos
            Row {
                visible: raiz.lista.length > 0
                x: px(34); y: px(28); height: px(84); spacing: px(30)
                Dato { anchors.verticalCenter: parent.verticalCenter; icono: "celular"; valor: raiz.totalVideos; tam: px(66); letra: raiz.familia; peso: Font.Light; vivo: raiz.activa && raiz.ent >= 1; pista: "videos verticales" }
                Dato { anchors.verticalCenter: parent.verticalCenter; visible: raiz.totalVideos > 0; icono: "reloj"; texto: raiz.reloj(raiz.totalSeg); tam: px(34); tono: "#A6B0B4"; tinte: "A6B0B4"; letra: raiz.familia; peso: Font.Normal; vivo: raiz.activa && raiz.ent >= 1; pista: "en total" }
            }
            // (1.9.42, la persona: «en vertical agrega la opción de seleccionar todo o deseleccionar») marca todas las de
            // esta categoria, o las quita si ya estan todas
            Pildora {
                id: todasB
                objectName: "todasB"
                readonly property bool todas: raiz.lista.length > 0 && raiz.enUso === raiz.lista.length
                visible: raiz.lista.length > 1
                anchors.right: parent.right; anchors.rightMargin: px(28); y: px(46)
                alto: px(48); letra: px(20)
                texto: todas ? qsTr("Ninguna") : qsTr("Todas"); icono: todas ? "x" : "check"
                onClic: raiz.accion("todas", !todas)
            }

            // todas, cada una con su interruptor: con pocas, la miniatura crece; si no caben, la lista se desplaza por dentro
            ListView {
                id: filas
                visible: raiz.lista.length > 0
                x: px(24); y: px(138); width: parent.width - px(48)
                height: Math.max(0, pie.y - y - px(22))
                readonly property real alta: Math.max(px(96), Math.min(px(176), Math.floor((height + spacing) / Math.max(1, count)) - spacing))
                clip: true
                spacing: px(12)
                model: raiz.lista
                boundsBehavior: Flickable.StopAtBounds
                interactive: contentHeight > height + 1
                // la que se mira, siempre a la vista
                Connections { target: carrusel; function onCurrentIndexChanged() { filas.positionViewAtIndex(carrusel.currentIndex, ListView.Contain) } }
                delegate: Item {
                    id: fila
                    width: filas.width; height: filas.alta
                    readonly property bool mirada: index === carrusel.currentIndex
                    readonly property bool usada: raiz.marcadas.indexOf(modelData.nombre) >= 0
                    // (29-dic, mejora 3280) recién puesta, su renglón se enciende y su foto salta: cuando llega la que vuela, o una tras otra con «Todas»
                    property bool _nacio: false
                    property alias miniatura: chica
                    Component.onCompleted: _nacio = true
                    onUsadaChanged: if (_nacio && usada && raiz._p3280 && raiz.activa && raiz.ent >= 1 && !raiz._quieto) { luceP.duration = mirada && carrusel.visible ? vuelo.dura + vuelo.espera - 60 : 45 * Math.min(10, index); luce.restart() }
                    SequentialAnimation { id: luce
                        PauseAnimation { id: luceP; duration: 0 }
                        ParallelAnimation {
                            SequentialAnimation { NumberAnimation { target: brilloF; property: "opacity"; to: 0.20; duration: 90 } NumberAnimation { target: brilloF; property: "opacity"; to: 0; duration: 620; easing.type: Easing.OutQuad } }
                            SequentialAnimation { NumberAnimation { target: chica; property: "scale"; to: 1.16; duration: 110; easing.type: Easing.OutQuad } NumberAnimation { target: chica; property: "scale"; to: 1; duration: 420; easing.type: Easing.OutBack; easing.overshoot: 2.4 } } } }
                    Rectangle { id: brilloF; anchors.fill: parent; radius: px(23); antialiasing: true; color: "#5DD696"; opacity: 0; visible: opacity > 0.004 }
                    Rectangle { anchors.fill: parent; radius: px(23); antialiasing: true
                        color: Qt.rgba(1, 1, 1, fila.mirada ? 0.085 : (zonaFila.containsMouse ? 0.06 : 0.03))
                        Behavior on color { ColorAnimation { duration: 180 } } }
                    Portada { id: chica; x: px(10); y: px(10); height: parent.height - px(20); width: Math.round(height * 9 / 16); radio: Math.max(px(8), width * 0.09); mini: true
                        dato: modelData; opacity: fila.usada ? 1 : 0.42; Behavior on opacity { NumberAnimation { duration: 220 } } }
                    Text { x: chica.x + chica.width + px(20); width: llave.x - x - px(12); elide: Text.ElideRight
                        y: Math.round(parent.height / 2) - height - (tiraF.hay ? -px(2) : -height / 2)
                        text: qsTr(raiz.nombreTitulo(modelData.nombre)); color: fila.usada ? "#F4F5F5" : "#9DAAAE"
                        Behavior on color { ColorAnimation { duration: 220 } }
                        font.family: raiz.familia; font.pixelSize: px(26); font.weight: Font.Medium }
                    TiraCortes { id: tiraF; x: chica.x + chica.width + px(20); y: Math.round(parent.height / 2) + px(12); width: llave.x - x - px(28); height: px(14); sola: false; vivo: false
                        cortes: modelData.cortes || []; opacity: fila.usada ? 0.8 : 0.4 }
                    MouseArea { id: zonaFila; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor
                        onClicked: carrusel.ir(index) }
                    Interruptor { id: llave
                        objectName: fila.usada ? "quitar" : "poner"
                        anchors.right: parent.right; anchors.rightMargin: px(16); anchors.verticalCenter: parent.verticalCenter
                        escala: raiz.f * 0.78; si: fila.usada; Accessible.name: qsTr(raiz.nombreTitulo(modelData.nombre))
                        onCambiado: raiz.accion("marcar", modelData.nombre) }
                }
                // cuando no caben todas: una barrita fina dice donde va la lista
                Rectangle { id: barrita
                    visible: filas.contentHeight > filas.height + 1
                    parent: filas; z: 5
                    x: filas.width - width - 1; width: Math.max(2, px(4)); radius: width / 2
                    height: Math.max(px(40), filas.height * filas.visibleArea.heightRatio)
                    y: filas.visibleArea.yPosition * filas.height
                    color: Qt.rgba(1, 1, 1, filas.moving ? 0.38 : 0.18)
                    Behavior on color { ColorAnimation { duration: 200 } } }
            }

            // abajo: el vertical de 1 min, los efectos (van en todas las plantillas) y «Agregar»
            Column {
                id: pie
                x: px(24); width: parent.width - px(48)
                y: parent.height - height - px(26)
                spacing: px(14)
                // (21-dic, mejora 2518; la persona: «SALE UNA PLANTILLA VERTICAL Y NO ESCOGÍ NINGUNA») el VERTICAL 1 min
                // del programa, A LA VISTA: antes se elegía en un popup que ya no se abre y quedaba marcado sin verse
                Rectangle { visible: raiz.d.vertical1min !== undefined; width: pie.width; height: px(76); radius: px(23); antialiasing: true; color: Qt.rgba(1, 1, 1, 0.03)
                    Rectangle { id: tel; x: px(20); anchors.verticalCenter: parent.verticalCenter; width: px(30); height: px(52); radius: px(8); antialiasing: true; color: raiz.v1min ? Qt.rgba(226 / 255, 176 / 255, 79 / 255, 0.28) : "transparent"
                        border.width: Math.max(1.4, px(2.6)); border.color: raiz.v1min ? "#E2B04F" : "#87929A"
                        Behavior on color { ColorAnimation { duration: 220 } } }
                    Text { x: px(72); width: v1.x - x - px(12); elide: Text.ElideRight
                        anchors.verticalCenter: parent.verticalCenter; text: qsTr("Vertical 1 min")
                        color: raiz.v1min ? "#F4F5F5" : "#9DAAAE"; font.family: raiz.familia; font.pixelSize: px(26); font.weight: Font.Medium }
                    Interruptor { id: v1; objectName: "vertical1min"
                        anchors.right: parent.right; anchors.rightMargin: px(16); anchors.verticalCenter: parent.verticalCenter
                        escala: raiz.f * 0.78; si: raiz.v1min
                        onCambiado: (si) => raiz.accion("vertical1min", si) } }
                Row { visible: raiz.lista.length > 0 && raiz.clavesOp.length > 0; spacing: px(12)      // sin plantillas los efectos aun no sirven
                    Repeater { model: raiz.clavesOp
                        Efecto { width: (pie.width - (raiz.clavesOp.length - 1) * px(12)) / Math.max(1, raiz.clavesOp.length); opcion: raiz.opcion(modelData) } } }
                Pildora { objectName: "agregar"; ancho: pie.width; alto: px(62); letra: px(24); mas: true; texto: qsTr("Agregar")
                    onClic: raiz.accion("agregar", 0) }
            }
        }

        // (29-dic, mejora 3280) la copia que vuela de la baraja a su renglón: un arco corto, y se hace del tamaño de la miniatura
        Item { id: vuelo
            property real t: 1
            property int espera: 330
            property int dura: 520
            property var de: [0, 0]
            property var a: [0, 0, 1]
            property string que: ""
            function sale(o) { var r = filas.itemAtIndex(carrusel.currentIndex); if (!r || !o.portada) return
                var c = r.miniatura.mapToItem(lienzo, r.miniatura.width / 2, r.miniatura.height / 2)
                if (c.y < filas.y || c.y > filas.y + filas.height) return      // (su renglón no está a la vista)
                que = o.portada; de = [carrusel.x + mazo.width / 2, carrusel.y + mazo.height / 2]; a = [c.x, c.y, r.miniatura.width / width]; vuela.restart() }
            Connections { target: raiz; function onActivaChanged() { if (!raiz.activa) { vuela.stop(); vuelo.t = 1 } } }
            SequentialAnimation { id: vuela
                PropertyAction { target: vuelo; property: "t"; value: 0 }
                PauseAnimation { duration: vuelo.espera }
                ParallelAnimation {
                    NumberAnimation { target: vuelo; property: "opacity"; from: 0; to: 1; duration: 110 }
                    NumberAnimation { target: vuelo; property: "t"; from: 0; to: 1; duration: vuelo.dura; easing.type: Easing.InOutQuad } } }
            z: 60; width: px(240); height: Math.round(width * 16 / 9); visible: t > 0 && t < 1
            x: de[0] + (a[0] - de[0]) * t - width / 2; y: de[1] + (a[1] - de[1]) * t - px(110) * Math.sin(Math.PI * t) - height / 2
            readonly property real k0: 0.66 * mazo.width / Math.max(1, width)      // (sale de dentro de la carta: no tapa la palomita que cae en su esquina)
            scale: k0 + (a[2] - k0) * t; rotation: 9 * Math.sin(Math.PI * t)
            Rectangle { anchors.fill: parent; anchors.margins: -px(3); radius: px(21); color: "#F2FFF8"; antialiasing: true; opacity: 0.85 }
            Item { anchors.fill: parent; layer.enabled: vuelo.visible; layer.effect: MultiEffect { maskEnabled: true; maskSource: formaV }
                Image { anchors.fill: parent; source: vuelo.que; fillMode: Image.PreserveAspectCrop; asynchronous: true } }
            Item { id: formaV; anchors.fill: parent; layer.enabled: vuelo.visible; visible: false; Rectangle { anchors.fill: parent; radius: px(18); antialiasing: true } }
        }
    }

    // la rueda, sobre el mazo y la ficha (solo la rueda: el arrastre y los clics siguen llegando a las portadas)
    MouseArea {
        visible: carrusel.visible
        x: lienzo.x; y: lienzo.y + px(80)
        width: bandejaCaja.x - px(20); height: lienzo.height - px(80)
        acceptedButtons: Qt.NoButton
        property real _acum: 0
        onWheel: function(ev) {
            _acum += ev.angleDelta.y !== 0 ? ev.angleDelta.y : -ev.angleDelta.x
            if (Math.abs(_acum) < 120) return
            var paso = _acum > 0 ? -1 : 1
            _acum = 0
            carrusel.ir(carrusel.currentIndex + paso)
        }
    }

    // soltar videos en cualquier parte de la pagina: se convierten en plantillas
    DropArea {
        id: soltar
        anchors.fill: parent
        onDropped: (drop) => { if (drop.hasUrls) { raiz.soltado(drop.urls); drop.accept() } }
    }
    Rectangle {
        anchors.fill: parent; anchors.margins: px(30)
        radius: px(40); color: "#E6090C0D"
        border.width: Math.max(1.5, px(4)); border.color: "#E2B04F"
        visible: opacity > 0.004
        opacity: soltar.containsDrag && raiz.lista.length > 0 ? 1 : 0       // (sin plantillas, ya se enciende su hueco)
        Behavior on opacity { NumberAnimation { duration: 200; easing.type: Easing.OutCubic } }
        // el video cae en su bandeja
        Item { anchors.centerIn: parent; width: px(260); height: px(330)
            Rectangle { y: px(236); width: parent.width; height: px(94); radius: px(26); antialiasing: true; color: "transparent"; border.width: Math.max(2, px(8)); border.color: "#E2B04F" }
            Rectangle { x: px(20); y: px(226); width: parent.width - px(40); height: px(56); color: "#0B0E0F" }      // (la boca, abierta)
            Image { anchors.horizontalCenter: parent.horizontalCenter; width: px(170); height: width; mipmap: true; source: "image://icono/pelicula/F4F5F5/96"; sourceSize: Qt.size(384, 384)
                y: px(118); SequentialAnimation on y { running: soltar.containsDrag && !raiz._quieto; loops: Animation.Infinite
                    NumberAnimation { from: 0; to: px(118); duration: 640; easing.type: Easing.OutBounce }
                    PauseAnimation { duration: 460 } NumberAnimation { to: 0; duration: 280; easing.type: Easing.InOutQuad } } } }
    }

    // ------------------------------------------------------------------ un efecto de todas las plantillas: su dibujo, que lo hace
    // una vez al encenderlo (el título sube, el destello estalla, una toma pasa sobre la otra), y su nombre
    component Efecto: Rectangle {
        id: ef
        property var opcion: ({})
        property bool v: !!opcion.si
        property real t: 1
        objectName: "opcion_" + (opcion.clave || "")
        height: px(112); radius: px(23); antialiasing: true
        color: v ? Qt.rgba(1, 1, 1, zonaE.containsMouse ? 0.13 : 0.095) : Qt.rgba(1, 1, 1, zonaE.containsMouse ? 0.06 : 0.025)
        Behavior on color { ColorAnimation { duration: 180 } }
        border.width: 1; border.color: Qt.rgba(1, 1, 1, v ? 0.42 : 0.09)
        Behavior on border.color { ColorAnimation { duration: 200 } }
        scale: zonaE.pressed ? 0.96 : 1
        Behavior on scale { NumberAnimation { duration: 130; easing.type: Easing.OutCubic } }
        function cambia() { v = !v; if (v && !raiz._quieto) hace.restart(); raiz.accion("opcion", { "clave": opcion.clave, "si": v }) }
        onOpcionChanged: v = !!opcion.si
        activeFocusOnTab: true
        Keys.onSpacePressed: cambia()
        Keys.onReturnPressed: cambia()
        Keys.onEnterPressed: cambia()
        Anillo { de: ef; aire: px(4); grosor: Math.max(1.5, px(3)) }
        Accessible.role: Accessible.CheckBox; Accessible.checked: v; Accessible.name: nomE.text
        NumberAnimation { id: hace; target: ef; property: "t"; from: 0; to: 1; duration: 720 }
        function sale(x) { x = Math.max(0, Math.min(1, x)) - 1; return 1 + x * x * x }
        readonly property color tinta: v ? "#E2B04F" : "#87929A"
        Item { id: escenaE; anchors.horizontalCenter: parent.horizontalCenter; y: px(18); width: px(58); height: px(42); opacity: ef.v ? 1 : 0.75
            // Título: el nombre sube a su sitio, bajo una línea
            Item { anchors.fill: parent; visible: ef.opcion.clave === "plantillas_texto"
                Item { width: parent.width; height: px(30); clip: true
                    Rectangle { x: px(6); width: px(46); height: px(9); radius: height / 2; antialiasing: true; color: ef.tinta; y: px(4) + px(30) * (1 - ef.sale(ef.t * 1.6)) }
                    Rectangle { x: px(15); width: px(28); height: px(6); radius: height / 2; antialiasing: true; color: ef.tinta; opacity: 0.7; y: px(20) + px(30) * (1 - ef.sale(ef.t * 1.6 - 0.35)) } }
                Rectangle { x: (parent.width - width) / 2; y: px(36); width: parent.width * ef.sale(ef.t * 2); height: Math.max(1.4, px(2.6)); color: ef.tinta; antialiasing: true } }
            // Destellos: estalla y se queda
            Item { anchors.fill: parent; visible: ef.opcion.clave === "plantillas_destellos"
                Repeater { model: [[29, 20, 40, 0], [8, 8, 17, 0.22], [50, 34, 15, 0.34]]
                    Image { readonly property real k: Math.max(0, Math.min(1, (ef.t - modelData[3]) * 2)) - 1
                        width: px(modelData[2]); height: width; x: px(modelData[0]) - width / 2; y: px(modelData[1]) - height / 2; mipmap: true; sourceSize: Qt.size(128, 128)
                        source: "image://icono/brillo/" + (ef.v ? "E2B04F" : "87929A") + "/32"; rotation: 80 * k; scale: Math.max(0, 1 + 2.6 * k * k * k + 1.6 * k * k) } } }
            // Transiciones: una toma pasa sobre la otra
            Item { anchors.fill: parent; visible: ef.opcion.clave === "plantillas_fundidos"; clip: true
                Rectangle { x: px(2); y: px(5); width: px(36); height: px(32); radius: px(6); antialiasing: true; color: ef.tinta; opacity: 0.38 }
                Rectangle { x: px(20) + px(44) * (1 - ef.sale(ef.t * 1.3)); y: px(5); width: px(36); height: px(32); radius: px(6); antialiasing: true; color: ef.tinta } } }
        Text { id: nomE; anchors.horizontalCenter: parent.horizontalCenter; y: px(72); width: Math.min(implicitWidth, parent.width - px(12)); fontSizeMode: Text.HorizontalFit; minimumPixelSize: px(14)
            text: qsTr(raiz.textoOpcion(ef.opcion)); color: ef.v ? "#F4F5F5" : "#9DAAAE"; font.family: raiz.familia; font.pixelSize: px(21) }
        MouseArea { id: zonaE; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: ef.cambia() }
    }

    // ------------------------------------------------------------------ boton pastilla
    // «blanco» (lo que se puede hacer ahora: blanco mate), «verde» (en uso), «contorno» (lo demas). Se aclara con el
    // raton, se hunde al apretar y vuelve; Tab llega y Enter o Espacio lo pulsan.
    component Pildora: Item {
        id: p
        property string texto: ""
        property string icono: ""
        property string tipo: "contorno"
        property bool mas: false                  // dibuja un «+» en vez de icono
        property bool activo: true
        property real alto: px(67)
        property real letra: px(23)
        property real ancho: 0
        signal clic()
        readonly property bool claro: tipo === "blanco"
        readonly property bool verde: tipo === "verde"
        readonly property string tintaHex: claro ? "0B0D0E" : (verde ? "5DD696" : "F1F5F6")
        width: ancho > 0 ? ancho : filaP.width + Math.round(alto * 0.9); height: alto
        scale: zonaP.pressed ? 0.96 : 1
        Behavior on scale { NumberAnimation { duration: zonaP.pressed ? 90 : 300
                                              easing.type: zonaP.pressed || raiz._quieto ? Easing.OutQuad : Easing.OutBack; easing.overshoot: 2.2 } }
        activeFocusOnTab: activo
        property bool _teclado: false
        onActiveFocusChanged: _teclado = activeFocus && !zonaP.pressed
        Keys.onReturnPressed: if (activo) clic()
        Keys.onEnterPressed: if (activo) clic()
        Keys.onSpacePressed: if (activo) clic()
        Rectangle { anchors.fill: parent; anchors.margins: -px(6); radius: height / 2; color: "transparent"; antialiasing: true
            border.width: Math.max(1, px(2)); border.color: "#FFFFFF"
            opacity: p.activeFocus && p._teclado ? 0.9 : 0
            Behavior on opacity { NumberAnimation { duration: 160; easing.type: Easing.OutCubic } } }
        Rectangle { anchors.fill: parent; radius: height / 2; antialiasing: true
            readonly property bool enc: zonaP.containsMouse && p.activo
            color: p.claro ? (enc ? "#FFFFFF" : "#F1F2F2")
                           : (p.verde ? Qt.rgba(93 / 255, 214 / 255, 150 / 255, enc ? 0.18 : 0.12) : Qt.rgba(1, 1, 1, enc ? 0.11 : 0.04))
            Behavior on color { ColorAnimation { duration: 180 } }
            border.width: p.claro ? 0 : 1
            border.color: p.verde ? Qt.rgba(93 / 255, 214 / 255, 150 / 255, 0.55) : Qt.rgba(1, 1, 1, enc ? 0.39 : 0.14)
            Behavior on border.color { ColorAnimation { duration: 180 } } }
        Row { id: filaP; anchors.centerIn: parent; spacing: Math.round(p.alto * 0.2)
            Image { visible: p.icono !== "" && !p.mas; anchors.verticalCenter: parent.verticalCenter
                width: Math.round(p.letra * 1.12); height: width
                source: p.icono === "" ? "" : "image://icono/" + p.icono + "/" + p.tintaHex + "/" + width
                sourceSize: Qt.size(width * 4, height * 4) }
            Item { visible: p.mas; anchors.verticalCenter: parent.verticalCenter; width: Math.round(p.letra * 0.9); height: width
                Rectangle { anchors.centerIn: parent; width: parent.width; height: Math.max(1.5, px(2)); radius: height / 2; color: "#" + p.tintaHex; antialiasing: true }
                Rectangle { anchors.centerIn: parent; width: Math.max(1.5, px(2)); height: parent.height; radius: width / 2; color: "#" + p.tintaHex; antialiasing: true } }
            Text { anchors.verticalCenter: parent.verticalCenter; text: p.texto; color: "#" + p.tintaHex
                font.family: raiz.familia; font.pixelSize: p.letra; font.weight: p.claro ? Font.DemiBold : Font.Medium
                Behavior on color { ColorAnimation { duration: 180 } } } }
        MouseArea { id: zonaP; anchors.fill: parent; hoverEnabled: true; enabled: p.activo
            cursorShape: Qt.PointingHandCursor
            onPressed: p._teclado = false
            onClicked: p.clic() }
    }

    // ------------------------------------------------------------------ boton redondo con su flecha (‹ ›)
    component Redondo: Item {
        id: rd
        property bool izquierda: false
        signal clic()
        width: px(61); height: width
        scale: zonaR.pressed ? 0.9 : 1
        Behavior on scale { NumberAnimation { duration: zonaR.pressed ? 80 : 280
                                              easing.type: zonaR.pressed || raiz._quieto ? Easing.OutQuad : Easing.OutBack; easing.overshoot: 2.4 } }
        Rectangle { anchors.fill: parent; radius: width / 2; antialiasing: true
            color: Qt.rgba(1, 1, 1, zonaR.containsMouse ? 0.13 : 0.04)
            border.width: 1; border.color: Qt.rgba(1, 1, 1, zonaR.containsMouse ? 0.44 : 0.14)
            Behavior on color { ColorAnimation { duration: 160 } }
            Behavior on border.color { ColorAnimation { duration: 160 } } }
        // la flecha: dos trazos que se juntan en la punta
        Item { anchors.centerIn: parent; width: px(10); height: px(20); rotation: rd.izquierda ? 0 : 180
            readonly property real largo: width * 1.4142 + grueso
            readonly property real grueso: Math.max(1.5, px(2.4))
            Rectangle { x: (parent.width - width) / 2; y: parent.height / 4 - height / 2 + parent.grueso * 0.18
                width: parent.largo; height: parent.grueso; radius: height / 2; rotation: -45; color: "#F1F5F6"; antialiasing: true }
            Rectangle { x: (parent.width - width) / 2; y: parent.height * 3 / 4 - height / 2 - parent.grueso * 0.18
                width: parent.largo; height: parent.grueso; radius: height / 2; rotation: 45; color: "#F1F5F6"; antialiasing: true } }
        MouseArea { id: zonaR; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor
            onClicked: rd.clic() }
    }

    // ------------------------------------------------------------------ una plantilla: portada 9:16
    // (1.9.33, la persona: «que NO se mueva con el mouse; más grande, con los bordes bien hechos y con animación al
    // seleccionarlo») Quieta bajo el raton. La foto va recortada con las esquinas REDONDAS de verdad (mascara: el clip
    // de QML recorta en cuadrado y las esquinas de la foto se salian del borde) y el borde es un filo limpio por encima.
    // Al elegirla: un pequeño salto, un aro que se abre y la palomita verde que rebota. «mini»: la de la bandeja (solo la foto).
    component Portada: Item {
        id: c
        property var dato: ({})
        property bool centro: false
        property bool usada: false
        property bool mini: false
        property real oscuro: 0          // las que esperan detras se oscurecen
        property real radio: px(33)
        signal tocar()
        signal pasar(int paso)           // arrastrada a un lado: la siguiente o la anterior

        // al elegirla (no al abrir la pagina): salto, aro y palomita
        property bool _lista: false
        Component.onCompleted: { _lista = true; puesta = usada }
        property bool puesta: false      // (mejora 3280) la palomita cae cuando la luz del borde pasa por ella; al quitarla, se va ya
        Timer { id: cae; interval: 300; onTriggered: c.puesta = c.usada }
        onUsadaChanged: {
            if (_lista && !raiz._quieto && !mini) { if (usada) elegida.restart(); else soltada.restart() }
            if (_lista && usada && centro && raiz._p3280 && raiz.ent >= 1 && !raiz._quieto) cae.restart(); else { cae.stop(); puesta = usada }
        }
        SequentialAnimation { id: elegida
            NumberAnimation { target: cuerpo; property: "scale"; to: 1.04; duration: 140; easing.type: Easing.OutQuad }
            NumberAnimation { target: cuerpo; property: "scale"; to: 1.0; duration: 420; easing.type: Easing.OutBack; easing.overshoot: 2.2 } }
        SequentialAnimation { id: soltada
            NumberAnimation { target: cuerpo; property: "scale"; to: 0.97; duration: 120; easing.type: Easing.OutQuad }
            NumberAnimation { target: cuerpo; property: "scale"; to: 1.0; duration: 300; easing.type: Easing.OutCubic } }

        Item {
            id: cuerpo
            anchors.fill: parent

            // la sombra suave debajo (separa las cartas del mazo)
            Rectangle { visible: !c.mini; anchors.fill: parent; anchors.margins: -px(2); anchors.topMargin: px(14)
                radius: c.radio + px(4); color: "black"; opacity: c.centro ? 0.42 : 0.3 }

            // el aro que se abre al elegirla
            Rectangle {
                id: aro
                visible: opacity > 0.004
                anchors.centerIn: parent
                width: parent.width; height: parent.height; radius: c.radio
                color: "transparent"; border.width: Math.max(1, px(3)); border.color: "#5DD696"
                opacity: 0
                ParallelAnimation { id: abre
                    NumberAnimation { target: aro; property: "scale"; from: 1.0; to: 1.08; duration: 620; easing.type: Easing.OutCubic }
                    NumberAnimation { target: aro; property: "opacity"; from: 0.85; to: 0; duration: 620; easing.type: Easing.OutQuad } }
                Connections { target: elegida; function onStarted() { if (!raiz._p3280) abre.restart() } }      // (con la 3280, la luz del borde)
            }

            // la foto, con las esquinas redondas de verdad
            Item {
                id: foto
                anchors.fill: parent
                layer.enabled: true
                layer.effect: MultiEffect { maskEnabled: true; maskSource: forma }
                Rectangle { anchors.fill: parent; color: "#121416" }
                Image {
                    anchors.fill: parent
                    source: c.dato.portada || ""
                    fillMode: Image.PreserveAspectCrop
                    asynchronous: true
                    sourceSize: c.mini ? Qt.size(90, 160) : undefined      // la de la bandeja: su copia chica, nitida
                    // (6-dic, MEDIDO) la del frente ya NO se acerca despacio: ese acercamiento de 6 s iba DENTRO de la capa
                    // de la mascara, que al rehacerse en cada cuadro pedia otro cuadro 5 ms despues: la pagina pintaba
                    // ~125 veces por segundo al pasar de carta y ~90 durante 6 s mas. La baraja elegida no lo llevaba.
                }
                Image {                      // sin portada: el icono
                    visible: !c.dato.portada
                    anchors.centerIn: parent; width: Math.round(Math.min(px(90), parent.width * 0.5)); height: width
                    source: "image://icono/pelicula/9DB0B6/" + width; sourceSize: Qt.size(width * 4, height * 4)
                }
            }
            // las de atras, mas oscuras (fuera de la mascara: dentro de la capa no se refrescaba)
            Rectangle { visible: c.oscuro > 0.004; anchors.fill: parent; radius: c.radio; antialiasing: true; color: "black"; opacity: c.oscuro }
            Item { id: forma; anchors.fill: parent; layer.enabled: true; visible: false
                Rectangle { anchors.fill: parent; radius: c.radio; antialiasing: true } }

            // el filo: una linea limpia encima
            Rectangle {
                anchors.fill: parent; radius: c.radio; color: "transparent"; antialiasing: true
                border.width: 1; border.color: Qt.rgba(1, 1, 1, c.mini ? 0.14 : 0.26)
            }

            // la palomita verde de las que estan en uso (tambien en las de atras)
            Rectangle {
                visible: !c.mini && opacity > 0.004
                x: parent.width - width - px(16); y: px(16)
                width: px(44); height: width; radius: width / 2; antialiasing: true
                color: "#5DD696"
                scale: c.puesta ? 1 : 0.4; opacity: (c.puesta ? 1 : 0) * Math.max(0, Math.min(1, (0.66 - c.oscuro) / 0.14)) * (1 - c.oscuro * 0.5)
                Behavior on opacity { enabled: c.oscuro < 0.004; NumberAnimation { duration: 160; easing.type: Easing.OutCubic } }
                Behavior on scale { NumberAnimation { duration: 380; easing.type: raiz._quieto ? Easing.OutCubic : Easing.OutBack; easing.overshoot: 2.6 } }
                Image { anchors.centerIn: parent; width: px(26); height: width
                    source: "image://icono/palomita/0B0D0E/" + width; sourceSize: Qt.size(width * 4, height * 4) }
            }
        }
        // clic = usarla (la del frente) o traerla al frente; (1-dic, 1.9.29, «con doble clic reproduce la plantilla»)
        // doble clic = su video en un popup; arrastrada a un lado = pasar de carta
        MouseArea { id: zona; anchors.fill: parent; enabled: !c.mini; hoverEnabled: true; cursorShape: Qt.PointingHandCursor
            property real _x0: 0
            property bool _arrastro: false
            onPressed: (m) => { _x0 = m.x; _arrastro = false }
            onReleased: (m) => { var dx = m.x - _x0
                if (Math.abs(dx) > px(70)) { _arrastro = true; c.pasar(dx < 0 ? 1 : -1) } }
            onClicked: if (!_arrastro) c.tocar()
            onDoubleClicked: raiz.accion("ver", c.dato.nombre) }
    }
}
