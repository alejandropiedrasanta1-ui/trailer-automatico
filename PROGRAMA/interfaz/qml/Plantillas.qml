// (1.7, parte 4) Pagina Plantillas (pestaña «Vertical»): las plantillas de video (Reels, TikTok, CapCut). Se pueden usar
// VARIAS (cada una sale como un video mas). Soltar un video encima = convertirlo en plantilla.
// (6-dic, la persona eligio la propuesta 4 «Baraja» de 5: «La propuesta 4 me gustó para vertical») Tres columnas:
//   izquierda  Boda | XV años; el rotulo, el nombre de la del frente en grande y fino, «s · planos · ritmo», la linea
//              «así corta» (una marca por corte de la plantilla) y En uso / Usar en el video, Vista previa, Poner captions
//   centro     el MAZO de portadas 9:16 que se pasa carta a carta (flechas ‹ 08 / 14 ›, teclado, rueda, arrastrar o clic
//              en una de atras); las que estan en uso llevan su palomita verde
//   derecha    la bandeja «EN TU EVENTO»: cuantos videos verticales salen y cuanto duran, la lista de las que estan en
//              uso (× = quitarla, clic = verla en el mazo), «Todas», «EN TODAS» (Título, Destellos, Transiciones) y
//              «Agregar plantilla»
// Python (PaginaQML) pone d = {lista: [{nombre, portada, dur, planos, cortes: [0-1], trae_captions}], marcadas, captions,
// opciones: [{clave, texto, si}], categoria, categorias: [{clave, texto, n}]} y hace accion("marcar" | "todas" | "opcion"
// | "agregar" | "categoria" | "ver" | "captions"). Antes: carrusel (1.7.8) y abanico (1.9.29).
import QtQuick
import QtQuick.Effects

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
    }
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
    function entrar(dx) { var q = raiz._quieto
        opacity = 0; baja.x = q ? 0 : (dx || 0) * px(60); baja.y = (q || dx) ? 0 : px(14); entra.restart()
        if (q) { ent = 1; ent2 = 1 } else { entA.restart(); ent2A.restart() }
        entro() }   // (1.7.8) dx: +1 entra desde la derecha (pestaña de mas adelante), -1 desde la izquierda
    transform: Translate { id: baja }
    ParallelAnimation { id: entra
        NumberAnimation { target: raiz; property: "opacity"; to: 1; duration: 200; easing.type: Easing.OutCubic }
        NumberAnimation { target: baja; property: "y"; to: 0; duration: 280; easing.type: Easing.OutQuint }
        NumberAnimation { target: baja; property: "x"; to: 0; duration: 300; easing.type: Easing.OutQuint } }
    // la entrada escalonada de las piezas sale de UN reloj (ent: la pagina; ent2: lo de la categoria que se ve, que
    // vuelve a entrar al cambiar de Boda a XV): cada pieza toma su tramo con fase(desde ms, dura ms)
    property real ent: 1
    property real ent2: 1
    NumberAnimation { id: entA; target: raiz; property: "ent"; from: 0; to: 1; duration: 1300 }
    NumberAnimation { id: ent2A; target: raiz; property: "ent2"; from: 0; to: 1; duration: 1300 }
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
    // (1.9.29) el ritmo por cortes por segundo
    function ritmo(p) { var c = (p.planos || 0) / Math.max(1, p.dur || 0)
        return c > 0.75 ? "ritmo rápido" : (c > 0.45 ? "ritmo medio" : "ritmo tranquilo") }
    // (mejora 2833, VISTO: «25 s» al lado de su portada, que dice «24 S»: 24,5 redondeado de dos maneras)
    function detalle(p) { return Math.round((p.dur || 0) - (_p2833 ? 0.01 : 0)) + " s · " + (p.planos || 0) + " planos · " + ritmo(p) }
    function dos(n) { return (n < 10 ? "0" : "") + n }
    function minseg(s) { s = Math.round(s); return s < 60 ? s + " s" : Math.floor(s / 60) + " min " + dos(s % 60) + " s" }
    function iconoOpcion(k) { return k === "plantillas_texto" ? "texto" : (k === "plantillas_destellos" ? "brillo" : "video") }
    function textoOpcion(o) { return ({ "plantillas_texto": "Título", "plantillas_destellos": "Destellos",
                                        "plantillas_fundidos": "Transiciones" })[o.clave] || o.texto }

    // ------------------------------------------------------------------ la bandeja: las que estan en uso, en su orden
    // (un ListModel que se pone al dia por diferencias: asi la que entra y la que sale se animan y las demas se corren)
    ListModel { id: bandeja }
    property int enUso: 0
    property real segundos: 0
    // (21-dic, mejora 2518) el VERTICAL 1 min del programa (interruptor de la bandeja) también cuenta en «EN TU EVENTO»;
    // enUso sigue siendo solo las plantillas (lo usa «Todas»)
    readonly property bool v1min: !!d.vertical1min
    readonly property int totalVideos: enUso + (v1min ? 1 : 0)
    readonly property real totalSeg: segundos + (v1min ? 60 : 0)
    property string _nombres: ""
    function sincBandeja(deCero) {
        // (al crearse la pagina los avisos llegan antes que «lista» y «marcadas»: se leen de su origen)
        var lista = listaL || [], marcadas = d.marcadas || []
        var quiero = [], s = 0, i, j, q, habia = bandeja.count
        for (i = 0; i < lista.length; i++) if (marcadas.indexOf(lista[i].nombre) >= 0) { quiero.push(i); s += (lista[i].dur || 0) }
        if (deCero) bandeja.clear()
        for (j = bandeja.count - 1; j >= 0; j--) {
            var n = bandeja.get(j).nombre, esta = false
            for (q = 0; q < quiero.length; q++) if (lista[quiero[q]].nombre === n) { esta = true; break }
            if (!esta) bandeja.remove(j)
        }
        var nueva = -1
        for (q = 0; q < quiero.length; q++) {
            var it = lista[quiero[q]]
            var fila = { "nombre": it.nombre || "", "portada": it.portada || "", "dur": it.dur || 0, "planos": it.planos || 0, "idx": quiero[q] }
            if (q < bandeja.count && bandeja.get(q).nombre === fila.nombre) bandeja.set(q, fila)
            else { bandeja.insert(q, fila); nueva = q }
        }
        if (bandeja.count !== quiero.length) {             // el orden cambio: de cero
            bandeja.clear()
            for (q = 0; q < quiero.length; q++) { var t = lista[quiero[q]]
                bandeja.append({ "nombre": t.nombre || "", "portada": t.portada || "", "dur": t.dur || 0, "planos": t.planos || 0, "idx": quiero[q] }) }
        } else if (nueva >= 0 && !deCero && habia > 0 && quiero.length === habia + 1) {     // la que la persona acaba de marcar, a la vista
            var cual = nueva
            Qt.callLater(function () { if (cual < bandeja.count) filas.positionViewAtIndex(cual, ListView.Contain) })
        }
        segundos = s
        enUso = quiero.length
    }
    onMarcadasChanged: sincBandeja(false)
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
        sincBandeja(otra)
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
        readonly property real mazoX: px(640) + Math.max(0, Math.round((bandejaCaja.x - px(34) - px(640) - mazo.width - px(168)) / 2))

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
            x: 0; y: px(148)
            width: lienzo.mazoX - px(40); height: px(720)
            Text { text: qsTr("VIDEOS VERTICALES"); color: "#E2B04F"
                font.family: raiz.familia; font.pixelSize: px(17); font.weight: Font.DemiBold; font.letterSpacing: px(5)
                opacity: raiz.fase(120, 600) }
            // el nombre, lo que dura y sus cortes: al pasar de carta se deslizan con ella (uno sale hacia arriba y el otro llega)
            Repeater {
                model: raiz.lista
                Item {
                    id: ficha
                    readonly property real dd: index - carrusel.foco
                    width: izq.width; height: px(260)
                    y: px(22) + Math.round(dd * px(51))
                    opacity: Math.max(0, 1 - Math.abs(dd) * 2.4) * raiz.fase2(100, 600)
                    visible: opacity > 0.004
                    Text {
                        x: -px(6); width: parent.width; height: px(150)
                        text: raiz.nombreTitulo(modelData.nombre); color: "#FFFFFF"
                        verticalAlignment: Text.AlignVCenter
                        font.family: raiz.familia; font.pixelSize: px(128); font.weight: Font.Light; font.letterSpacing: -px(2.5)
                        fontSizeMode: Text.HorizontalFit; minimumPixelSize: px(54); elide: Text.ElideRight
                    }
                    Text { y: px(159); width: parent.width; elide: Text.ElideRight
                        text: raiz.detalle(modelData); color: "#9DB0B6"
                        font.family: raiz.familia; font.pixelSize: px(27) }
                    // «así corta»: una linea fina con una marca por cada corte de la plantilla; se dibuja de izquierda a derecha
                    Item {
                        id: cortes
                        y: px(208); width: Math.min(px(435), parent.width); height: px(18)
                        readonly property real k: raiz.fase2(380, 800)
                        Rectangle { y: Math.round(parent.height / 2); width: parent.width * cortes.k; height: 1; color: Qt.rgba(1, 1, 1, 0.22) }
                        Repeater {
                            model: ficha.visible ? (modelData.cortes || []) : []
                            Rectangle { x: Math.round(modelData * cortes.width); y: px(3); width: Math.max(1, px(2)); height: cortes.height - px(5)
                                radius: width / 2; color: "#F1F5F6"; opacity: modelData <= cortes.k ? 0.85 : 0; antialiasing: true }
                        }
                    }
                    Text { y: px(233); visible: (modelData.cortes || []).length > 0
                        text: qsTr("así corta"); color: "#A6B0B4"; opacity: cortes.k
                        font.family: raiz.familia; font.pixelSize: px(16); font.letterSpacing: px(1.5) }
                }
            }
            Column {
                id: botones
                y: px(335); spacing: px(18)
                readonly property bool us: raiz.usada(carrusel.currentIndex)
                Pildora {
                    objectName: "botonUsar"
                    ancho: px(320)
                    texto: botones.us ? "En uso" : "Usar en el video"; icono: botones.us ? "palomita" : "check"
                    tipo: botones.us ? "verde" : "blanco"
                    opacity: raiz.fase(240, 600)
                    onClic: raiz.accion("marcar", lienzo.actual.nombre || "")
                }
                Pildora {
                    objectName: "botonVer"
                    ancho: px(320)
                    texto: "Vista previa"; icono: "play"
                    opacity: raiz.fase(330, 600)
                    onClic: raiz.accion("ver", lienzo.actual.nombre || "")
                }
                // (2-dic, la persona: «coloca abajo poner captions, ya que algunas plantillas no tienen y quisiera poner»)
                // «Poner captions» por plantilla (accion «captions»: estado «captions_plantillas»; al armar,
                // armar_ref.captions_propios). La que ya trae los suyos lo dice, sin poder pulsarse.
                Pildora {
                    id: botonCap
                    objectName: "botonCap"
                    ancho: px(320)
                    readonly property bool trae: !!lienzo.actual.trae_captions
                    readonly property bool puestos: (raiz.d.captions || []).indexOf(lienzo.actual.nombre) >= 0
                    readonly property string mirada: lienzo.actual.nombre || ""
                    onMiradaChanged: if (!raiz._quieto && raiz.ent >= 1) entradaCap.restart()
                    activo: !trae
                    tipo: !trae && puestos ? "verde" : "contorno"
                    icono: trae || puestos ? "palomita" : "texto"
                    texto: trae ? "Trae sus captions" : (puestos ? "Con captions" : "Poner captions")
                    property real asoma: 1
                    opacity: raiz.fase(420, 600) * asoma * (trae ? 0.55 : 1)
                    NumberAnimation { id: entradaCap; target: botonCap; property: "asoma"; from: 0.25; to: 1; duration: 380; easing.type: Easing.OutCubic }
                    onClic: if (!trae) raiz.accion("captions", lienzo.actual.nombre || "")
                }
            }
        }

        // ---------------------------------------------------------------- sin plantillas: la invitacion a soltar
        Rectangle {
            id: zonaVacia
            visible: raiz.lista.length === 0
            x: 0; y: px(110); width: bandejaCaja.x - px(40); height: px(700)
            radius: px(32); color: soltar.containsDrag ? Qt.rgba(1, 1, 1, 0.06) : Qt.rgba(1, 1, 1, 0.02)
            Behavior on color { ColorAnimation { duration: 220 } }
            border.width: Math.max(1, px(3)); border.color: soltar.containsDrag ? "#FFFFFF" : Qt.rgba(1, 1, 1, 0.10 + 0.08 * zonaVacia.resp)
            Behavior on border.color { ColorAnimation { duration: 200 } }
            opacity: raiz.fase(160, 700)
            // (1.8.4) el borde respira despacio mientras espera; al arrastrar un video encima, la zona crece con resorte
            property real resp: 0
            SequentialAnimation on resp { loops: Animation.Infinite; running: raiz.activa && zonaVacia.visible && !raiz._quieto
                NumberAnimation { to: 1; duration: 1800; easing.type: Easing.InOutSine }
                NumberAnimation { to: 0; duration: 1800; easing.type: Easing.InOutSine } }
            scale: soltar.containsDrag && !raiz._quieto ? 1.015 : 1
            Behavior on scale { SpringAnimation { spring: 3.5; damping: 0.32; epsilon: 0.0005 } }
            Column {
                anchors.centerIn: parent
                spacing: px(22)
                Image { anchors.horizontalCenter: parent.horizontalCenter; width: px(100); height: width
                    source: "image://icono/pelicula/" + (soltar.containsDrag ? "FFFFFF" : "9DB0B6") + "/" + width
                    sourceSize: Qt.size(width * 4, height * 4)
                    // (1.8.4) flota con Translate: animar «y» dentro de una Column choca con la Column (se quedaba quieta)
                    transform: Translate { id: flota; y: 0 }
                    SequentialAnimation { loops: Animation.Infinite; running: raiz.activa && zonaVacia.visible && !raiz._quieto
                        NumberAnimation { target: flota; property: "y"; to: -px(10); duration: 1400; easing.type: Easing.InOutSine }
                        NumberAnimation { target: flota; property: "y"; to: 0; duration: 1400; easing.type: Easing.InOutSine } } }
                Text { anchors.horizontalCenter: parent.horizontalCenter; color: "#F1F5F6"
                    // (23-dic, mejora 2834) mientras el programa hace sus plantillas, lo dice (y cuál va)
                    text: raiz.d.prepara ? qsTr("Preparando tus plantillas") : qsTr("Suelta aquí un video"); font.family: raiz.familia; font.pixelSize: px(40); font.weight: Font.DemiBold }
                Text { anchors.horizontalCenter: parent.horizontalCenter; color: "#9DB0B6"
                    text: raiz.d.prepara ? raiz.d.prepara : qsTr("Reel, TikTok o CapCut: se copian sus cortes y su música")
                    width: Math.min(implicitWidth, zonaVacia.width - px(80)); elide: Text.ElideRight
                    font.family: raiz.familia; font.pixelSize: px(30) }
            }
        }

        // ---------------------------------------------------------------- centro: el MAZO de portadas 9:16
        // La del frente, derecha y entera; las que esperan, detras: corridas a la derecha, un poco giradas, mas chicas y
        // oscuras (se ven 3); la que ya paso sale por la izquierda girando y se desvanece. «foco» va de una carta a la
        // otra por tiempo: de el salen la posicion de todas y la ficha de la izquierda.
        Item {
            id: carrusel
            objectName: "carrusel"
            visible: raiz.lista.length > 0
            x: lienzo.mazoX; y: px(28)
            width: mazo.width + px(168); height: px(900)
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
                width: px(448); height: px(796)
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
                        x: Math.round(atras * px(56) - ida * px(270) + px(115) * (1 - e))
                        y: Math.round(atras * px(5) + ida * px(38))
                        rotation: atras * 4.2 - ida * 13
                        scale: 1 - atras * 0.055
                        transformOrigin: Item.Bottom
                        oscuro: Math.min(0.72, atras * 0.26)
                        opacity: (dd > 3.4 ? 0 : (dd > 2.6 ? (3.4 - dd) / 0.8 : 1)) * Math.max(0, 1 - ida * 1.7) * e
                        visible: opacity > 0.004
                        onTocar: { carrusel.enfocar(); if (centro) raiz.accion("marcar", modelData.nombre); else carrusel.ir(index) }
                        onPasar: (paso) => carrusel.ir(carrusel.currentIndex + paso)
                    }
                }
            }
            // pasar: ‹ 08 / 14 ›
            Row {
                id: pasa
                visible: carrusel.count > 1
                x: Math.round(mazo.width / 2 - width / 2); y: px(839); spacing: px(23)
                opacity: raiz.fase(520, 600)
                Redondo { objectName: "flechaIzq"; izquierda: true; onClic: carrusel.ir(carrusel.currentIndex - 1) }
                Text { anchors.verticalCenter: parent.verticalCenter; width: px(133); horizontalAlignment: Text.AlignHCenter
                    text: raiz.dos(carrusel.currentIndex + 1) + "  /  " + raiz.dos(carrusel.count); color: "#9DB0B6"
                    font.family: raiz.familia; font.pixelSize: px(20); font.letterSpacing: px(2.5) }
                Redondo { objectName: "flechaDer"; onClic: carrusel.ir(carrusel.currentIndex + 1) }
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

        // ---------------------------------------------------------------- derecha: la bandeja «EN TU EVENTO»
        Rectangle {
            id: bandejaCaja
            x: lienzo.width - width; y: 0
            width: px(527); height: raiz.lista.length > 0 ? lienzo.height : px(330)
            radius: px(38); antialiasing: true
            color: Qt.rgba(1, 1, 1, 0.028); border.width: 1; border.color: Qt.rgba(1, 1, 1, 0.09)
            opacity: raiz.fase(140, 800)
            transform: Translate { x: px(64) * (1 - raiz.fase(140, 800)) }

            Text { x: px(38); y: px(36); text: qsTr("EN TU EVENTO"); color: "#E2B04F"
                font.family: raiz.familia; font.pixelSize: px(17); font.weight: Font.DemiBold; font.letterSpacing: px(5) }
            Row {
                x: px(38); y: px(64); spacing: px(15)
                Text { id: cuantos; text: raiz.totalVideos; color: "#FFFFFF"
                    font.family: raiz.familia; font.pixelSize: px(79); font.weight: Font.Light
                    transformOrigin: Item.Bottom
                    // el numero da un pequeño salto cuando cambia
                    SequentialAnimation { id: salta
                        NumberAnimation { target: cuantos; property: "scale"; to: 1.16; duration: 110; easing.type: Easing.OutQuad }
                        NumberAnimation { target: cuantos; property: "scale"; to: 1; duration: 420; easing.type: Easing.OutBack; easing.overshoot: 2.2 } }
                    Connections { target: raiz; function onTotalVideosChanged() { if (!raiz._quieto && raiz.ent >= 1) salta.restart() } } }
                Column { anchors.bottom: cuantos.bottom; anchors.bottomMargin: px(17); spacing: px(1)
                    Text { text: raiz.totalVideos === 1 ? "video vertical" : "videos verticales"; color: "#E5ECEE"
                        font.family: raiz.familia; font.pixelSize: px(24) }
                    Text { text: raiz.totalVideos > 0 ? raiz.minseg(raiz.totalSeg) + " en total" : "ninguna en uso"; color: "#A6B0B4"
                        font.family: raiz.familia; font.pixelSize: px(19) } }
            }
            // (1.9.42, la persona: «en vertical agrega la opción de seleccionar todo o deseleccionar») marca todas las de
            // esta categoria, o las quita si ya estan todas
            Pildora {
                id: todasB
                objectName: "todasB"
                readonly property bool todas: raiz.lista.length > 0 && raiz.enUso === raiz.lista.length
                visible: raiz.lista.length > 1
                anchors.right: parent.right; anchors.rightMargin: px(31); y: px(31)
                alto: px(46); letra: px(18)
                texto: todas ? "Ninguna" : "Todas"; icono: todas ? "x" : "check"
                onClic: raiz.accion("todas", !todas)
            }

            // las que estan en uso (si no caben, la lista se desplaza por dentro: la pagina no)
            ListView {
                id: filas
                visible: raiz.lista.length > 0
                x: px(28); y: px(187); width: parent.width - px(56)
                height: Math.max(0, pie.y - y - px(26))
                clip: true
                spacing: px(13)
                model: bandeja
                boundsBehavior: Flickable.StopAtBounds
                interactive: contentHeight > height
                add: Transition { ParallelAnimation {
                    NumberAnimation { property: "opacity"; from: 0; to: 1; duration: 320; easing.type: Easing.OutCubic }
                    NumberAnimation { property: "x"; from: raiz._quieto ? 0 : px(50); to: 0; duration: 440; easing.type: Easing.OutQuint } } }
                remove: Transition { ParallelAnimation {
                    NumberAnimation { property: "opacity"; to: 0; duration: 180; easing.type: Easing.OutCubic }
                    NumberAnimation { property: "x"; to: raiz._quieto ? 0 : px(36); duration: 180; easing.type: Easing.OutCubic } } }
                displaced: Transition {
                    NumberAnimation { properties: "x,y"; duration: 340; easing.type: Easing.OutQuint }
                    NumberAnimation { property: "opacity"; to: 1; duration: 200 } }
                delegate: Item {
                    id: fila
                    width: filas.width; height: px(92)
                    readonly property bool mirada: model.idx === carrusel.currentIndex
                    Rectangle { anchors.fill: parent; radius: px(23); antialiasing: true
                        color: Qt.rgba(1, 1, 1, fila.mirada ? 0.085 : (zonaFila.containsMouse ? 0.06 : 0.035))
                        Behavior on color { ColorAnimation { duration: 180 } } }
                    Portada { x: px(13); y: px(10); width: px(40); height: px(72); radio: px(9); mini: true
                        dato: ({ "portada": model.portada, "nombre": model.nombre }) }
                    Text { x: px(74); y: px(16); width: parent.width - x - px(62); elide: Text.ElideRight
                        text: raiz.nombreTitulo(model.nombre); color: "#F1F5F6"
                        font.family: raiz.familia; font.pixelSize: px(23); font.weight: Font.Medium }
                    Text { x: px(74); y: px(50); width: parent.width - x - px(62); elide: Text.ElideRight
                        text: raiz.detalle(model); color: "#A6B0B4"
                        font.family: raiz.familia; font.pixelSize: px(18) }
                    MouseArea { id: zonaFila; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor
                        onClicked: carrusel.ir(model.idx) }
                    // la × : quitarla del evento
                    Rectangle { id: quitar
                        objectName: "quitar"
                        anchors.right: parent.right; anchors.rightMargin: px(12); anchors.verticalCenter: parent.verticalCenter
                        width: px(44); height: width; radius: width / 2; antialiasing: true
                        color: Qt.rgba(1, 1, 1, zonaX.containsMouse ? 0.12 : 0)
                        Behavior on color { ColorAnimation { duration: 160 } }
                        scale: zonaX.pressed ? 0.88 : 1
                        Behavior on scale { NumberAnimation { duration: 140; easing.type: Easing.OutCubic } }
                        Image { anchors.centerIn: parent; width: px(18); height: width; opacity: zonaX.containsMouse ? 1 : 0.6
                            source: "image://icono/x/C9D6DA/" + width; sourceSize: Qt.size(width * 4, height * 4) }
                        MouseArea { id: zonaX; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor
                            onClicked: raiz.accion("marcar", model.nombre) } }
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
            Text { visible: raiz.lista.length > 0 && raiz.enUso === 0
                x: px(38); y: px(200); width: parent.width - px(76); wrapMode: Text.WordWrap
                text: qsTr("Marca las plantillas que quieras: cada una sale como un video más."); color: "#A6B0B4"; lineHeight: 1.25
                font.family: raiz.familia; font.pixelSize: px(22) }

            // abajo: las opciones (para todas las plantillas) y «Agregar plantilla»
            Column {
                id: pie
                x: px(38); width: parent.width - px(76)
                y: parent.height - height - px(30)
                spacing: 0
                // (21-dic, mejora 2518; la persona: «SALE UNA PLANTILLA VERTICAL Y NO ESCOGÍ NINGUNA») el VERTICAL 1 min
                // del programa, A LA VISTA: antes se elegía en un popup que ya no se abre y quedaba marcado sin verse
                Item { visible: raiz.d.vertical1min !== undefined; width: pie.width; height: px(51)
                    Image { anchors.verticalCenter: parent.verticalCenter; width: px(26); height: width
                        source: "image://icono/celular/9DB0B6/" + width; sourceSize: Qt.size(width * 4, height * 4) }
                    Text { x: px(44); width: parent.width - x - px(96); elide: Text.ElideRight
                        anchors.verticalCenter: parent.verticalCenter; text: qsTr("Video de 1 min en vertical")
                        color: "#E5ECEE"; font.family: raiz.familia; font.pixelSize: px(22) }
                    Interruptor { objectName: "vertical1min"
                        anchors.right: parent.right; anchors.verticalCenter: parent.verticalCenter
                        escala: raiz.f * 0.64; si: raiz.v1min
                        onCambiado: (si) => raiz.accion("vertical1min", si) } }
                Item { visible: raiz.lista.length > 0; width: parent.width; height: px(28)      // sin plantillas las opciones aun no sirven
                    Rectangle { width: parent.width; height: 1; color: Qt.rgba(1, 1, 1, 0.08) } }
                Text { visible: raiz.lista.length > 0 && raiz.opcionesL.length > 0; height: px(41)
                    text: qsTr("EN TODAS"); color: "#A6B0B4"
                    font.family: raiz.familia; font.pixelSize: px(17); font.letterSpacing: px(4) }
                Repeater {
                    model: raiz.lista.length > 0 ? raiz.opcionesL : []
                    Item {
                        width: pie.width; height: px(51)
                        Image { anchors.verticalCenter: parent.verticalCenter; width: px(26); height: width
                            source: "image://icono/" + raiz.iconoOpcion(modelData.clave) + "/9DB0B6/" + width
                            sourceSize: Qt.size(width * 4, height * 4) }
                        Text { x: px(44); anchors.verticalCenter: parent.verticalCenter; text: raiz.textoOpcion(modelData)
                            color: "#E5ECEE"; font.family: raiz.familia; font.pixelSize: px(22) }
                        Interruptor { objectName: "opcion_" + modelData.clave
                            anchors.right: parent.right; anchors.verticalCenter: parent.verticalCenter
                            escala: raiz.f * 0.64; si: modelData.si
                            onCambiado: (si) => raiz.accion("opcion", { "clave": modelData.clave, "si": si }) }
                    }
                }
                Item { width: 1; height: px(14) }
                Pildora { objectName: "agregar"; ancho: pie.width; alto: px(59); letra: px(21); mas: true; texto: "Agregar plantilla"
                    onClic: raiz.accion("agregar", 0) }
            }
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
        radius: px(40); color: Qt.rgba(1, 1, 1, 0.10)
        border.width: Math.max(1, px(4)); border.color: "#FFFFFF"
        visible: opacity > 0.004
        opacity: soltar.containsDrag ? 1 : 0
        Behavior on opacity { NumberAnimation { duration: 200; easing.type: Easing.OutCubic } }
        Text { anchors.centerIn: parent; text: qsTr("Suelta para convertirlo en plantilla"); color: "white"
            font.family: raiz.familia; font.pixelSize: px(48); font.weight: Font.Bold }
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
        Component.onCompleted: _lista = true
        onUsadaChanged: if (_lista && !raiz._quieto && !mini) { if (usada) elegida.restart(); else soltada.restart() }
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
                Connections { target: elegida; function onStarted() { abre.restart() } }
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
                scale: c.usada ? 1 : 0.4; opacity: (c.usada ? 1 : 0) * Math.max(0, Math.min(1, (0.66 - c.oscuro) / 0.14)) * (1 - c.oscuro * 0.5)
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
