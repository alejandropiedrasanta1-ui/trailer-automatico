// (1.7, parte 4) Pagina Plantillas: las plantillas de video (Reels, TikTok, CapCut). (1.7.8, la persona: «aplica lo
// mismo para Plantilla», como el carrusel de Tráilers) Las portadas 9:16 en CARRUSEL: la del centro es la que se mira
// (clic en una de los lados, arrastrar o la rueda) y debajo dice su nombre, sus planos y «Usar en el tráiler» / «Usada».
// Se pueden usar VARIAS (cada una sale como un video mas): las usadas llevan su palomita aunque esten a un lado.
// (1.9.29) Ahora en ABANICO (propuesta 6), con el nombre, «En uso» y «Vista previa» arriba y las opciones abajo.
// Soltar un video encima = convertirlo en plantilla. Python (PaginaQML) pone d = {lista: [{nombre, portada, dur,
// planos}], marcadas, opciones: [{clave, texto, si}]} y hace accion("marcar"|"opcion"|"agregar").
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
    // las listas solo se renuevan si cambian (si no, el carrusel rehace las portadas)
    property var listaL: []
    property var opcionesL: []
    onDChanged: {
        if (JSON.stringify(d.lista || []) !== JSON.stringify(listaL)) listaL = d.lista || []
        if (JSON.stringify(d.opciones || []) !== JSON.stringify(opcionesL)) opcionesL = d.opciones || []
    }
    function px(v) { return Math.round(v * escala) }
    // (1.8.4) con movimiento reducido entra solo fundiendose (sin deslizar); «entro» avisa a las piezas que
    // escalonan su entrada (antes se animaban al crearse la pagina, escondida, y nunca se veia)
    signal entro()
    onEntro: if (carrusel.visible) carrusel.forceActiveFocus()     // (1.8.5) las flechas mueven el carrusel
    function entrar(dx) { var q = typeof quieto !== "undefined" && quieto
        opacity = 0; baja.x = q ? 0 : (dx || 0) * px(60); baja.y = (q || dx) ? 0 : px(14); entra.restart(); entro() }   // (1.7.8) dx: +1 entra desde la derecha (pestaña de mas adelante), -1 desde la izquierda
    transform: Translate { id: baja }
    ParallelAnimation { id: entra
        NumberAnimation { target: raiz; property: "opacity"; to: 1; duration: 200; easing.type: Easing.OutCubic }
        NumberAnimation { target: baja; property: "y"; to: 0; duration: 280; easing.type: Easing.OutQuint }
        NumberAnimation { target: baja; property: "x"; to: 0; duration: 300; easing.type: Easing.OutQuint } }

    readonly property var lista: listaL
    readonly property var marcadas: d.marcadas || []
    function usada(i) { return i >= 0 && i < lista.length && marcadas.indexOf(lista[i].nombre) >= 0 }
    function nombreBonito(n) { return (n || "").replace(/_/g, " ") }
    // (1.9.29) «PLANTILLA 1» -> «Plantilla 1» (solo si viene todo en mayusculas; «Boda de Ana» queda igual)
    function nombreTitulo(n) { var t = nombreBonito(n)
        return t === t.toUpperCase() ? t.toLowerCase().replace(/(^|\s)\S/g, function (m) { return m.toUpperCase() }) : t }
    // (1.9.29, abanico) el ritmo por cortes por segundo y las opciones en corto, con su icono
    function ritmo(p) { var c = (p.planos || 0) / Math.max(1, p.dur || 0)
        return c > 0.75 ? "ritmo rápido" : (c > 0.45 ? "ritmo medio" : "ritmo tranquilo") }
    function iconoOpcion(k) { return k === "plantillas_texto" ? "texto" : (k === "plantillas_destellos" ? "brillo" : "video") }
    function textoOpcion(o) { return ({ "plantillas_texto": "Título", "plantillas_destellos": "Destellos",
                                        "plantillas_fundidos": "Transiciones" })[o.clave] || o.texto }
    implicitHeight: col.y + col.implicitHeight + px(6)
    // (1.9.33, la persona: «mejora la adaptabilidad en pantallas: no se adapta bien y se entrecorta») lo que se ve de la
    // pagina a lo alto (Python, barra_qml.PaginaQML._alto): las portadas se achican para caber enteras
    property int altoZona: 0

    Column {
        id: col
        width: Math.min(parent.width - px(120), px(1700))
        anchors.horizontalCenter: parent.horizontalCenter
        // (1.9.37, «adaptabilidad para muchos tamaños») en una ventana alta (pantalla vertical) todo quedaba pegado
        // arriba con media ventana vacia: va al centro (un poco arriba). El alto de las portadas NO depende de esto
        // (usa los 24 fijos), asi no hay un bucle entre los dos
        y: Math.max(px(24), raiz.altoZona > 0 ? Math.round((raiz.altoZona - implicitHeight - px(30)) * 0.45) : 0)
        spacing: px(14)
        // la plantilla del frente del abanico
        readonly property var actual: raiz.lista[carrusel.currentIndex] || ({})

        // arriba: XV | Boda a la izquierda, el rotulo al centro y cuantas se usan a la derecha
        Item {
            width: col.width; height: px(70)
            Rectangle {
                id: cats
                anchors.left: parent.left; anchors.verticalCenter: parent.verticalCenter
                readonly property var lista: raiz.d.categorias || []
                readonly property int cual: Math.max(0, lista.map(function (c) { return c.clave }).indexOf(raiz.d.categoria || "boda"))
                readonly property real anchoP: px(210)
                width: lista.length * anchoP + px(12); height: px(66)
                visible: lista.length > 1
                radius: height / 2
                color: Qt.rgba(1, 1, 1, 0.05); border.width: 1; border.color: Qt.rgba(1, 1, 1, 0.14)
                Rectangle {
                    x: px(6) + cats.cual * cats.anchoP; y: px(6)
                    width: cats.anchoP; height: parent.height - px(12); radius: height / 2
                    Behavior on x { NumberAnimation { duration: 320; easing.type: Easing.OutQuint } }
                    gradient: Gradient {
                        GradientStop { position: 0; color: "#FFFFFF" }
                        GradientStop { position: 1; color: "#E6EAEC" }
                    }
                }
                Row {
                    x: px(6); anchors.verticalCenter: parent.verticalCenter
                    Repeater {
                        model: cats.lista
                        Item {
                            width: cats.anchoP; height: cats.height - px(12)
                            readonly property bool sel: index === cats.cual
                            Text {
                                anchors.centerIn: parent
                                text: modelData.texto + (modelData.n ? "  " + modelData.n : "")
                                color: parent.sel ? "#04150D" : (zonaCat.containsMouse ? "#FFFFFF" : "#C9D6DA")
                                font.family: raiz.familia; font.pixelSize: px(28)
                                font.weight: parent.sel ? Font.Bold : Font.DemiBold
                                Behavior on color { ColorAnimation { duration: 200 } }
                            }
                            MouseArea { id: zonaCat; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor
                                onClicked: raiz.accion("categoria", modelData.clave) }
                        }
                    }
                }
            }
            Text { anchors.centerIn: parent; text: "Videos verticales"; color: "#E2B04F"
                font.family: raiz.familia; font.pixelSize: px(28); font.weight: Font.DemiBold
                font.capitalization: Font.AllUppercase; font.letterSpacing: px(8) }
            // (1.9.42, la persona: «en vertical agrega la opción de seleccionar todo o deseleccionar») a la izquierda
            // de «N en uso»: marca todas las de esta categoría, o las quita si ya están todas
            Rectangle {
                id: todasB
                readonly property bool todas: raiz.lista.length > 0 && raiz.lista.every(function (c) { return raiz.marcadas.indexOf(c.nombre) >= 0 })
                anchors.right: usoB.visible ? usoB.left : parent.right; anchors.rightMargin: usoB.visible ? px(14) : 0
                anchors.verticalCenter: parent.verticalCenter
                visible: raiz.lista.length > 1
                height: px(56); width: filaTodas.implicitWidth + px(44); radius: height / 2
                color: zTodas.containsMouse ? Qt.rgba(0.89, 0.69, 0.31, 0.18) : Qt.rgba(1, 1, 1, 0.05)
                border.width: 1; border.color: zTodas.containsMouse ? "#E2B04F" : Qt.rgba(1, 1, 1, 0.22)
                Behavior on color { ColorAnimation { duration: 180 } }
                Behavior on border.color { ColorAnimation { duration: 180 } }
                scale: zTodas.pressed ? 0.95 : 1
                Behavior on scale { NumberAnimation { duration: zTodas.pressed ? 80 : 260; easing.type: zTodas.pressed ? Easing.OutQuad : Easing.OutBack } }
                Row { id: filaTodas; anchors.centerIn: parent; spacing: px(10)
                    Image { anchors.verticalCenter: parent.verticalCenter; width: px(26); height: width
                        source: "image://icono/" + (todasB.todas ? "x" : "check") + "/FFFFFF/" + width; sourceSize: Qt.size(width * 4, height * 4) }
                    Text { anchors.verticalCenter: parent.verticalCenter; color: "#FFFFFF"
                        text: todasB.todas ? "Quitar todas" : "Seleccionar todas"
                        font.family: raiz.familia; font.pixelSize: px(26); font.weight: Font.DemiBold } }
                MouseArea { id: zTodas; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor
                    onClicked: raiz.accion("todas", !todasB.todas) }
            }
            Rectangle {
                id: usoB
                anchors.right: parent.right; anchors.verticalCenter: parent.verticalCenter
                visible: raiz.marcadas.length > 0
                height: px(56); width: filaUso.implicitWidth + px(40); radius: height / 2
                color: Qt.rgba(1, 1, 1, 0.08); border.width: 1; border.color: Qt.rgba(1, 1, 1, 0.35)
                Row { id: filaUso; anchors.centerIn: parent; spacing: px(10)
                    Image { anchors.verticalCenter: parent.verticalCenter; width: px(28); height: width
                        source: "image://icono/palomita/FFFFFF/" + width; sourceSize: Qt.size(width * 4, height * 4) }
                    Text { anchors.verticalCenter: parent.verticalCenter; color: "#FFFFFF"
                        text: raiz.marcadas.length + " en uso"; font.family: raiz.familia; font.pixelSize: px(27); font.weight: Font.DemiBold } }
            }
        }

        // la del frente: su nombre grande, lo que dura, sus planos, su ritmo y sus dos botones
        Text {
            visible: raiz.lista.length > 0
            anchors.horizontalCenter: parent.horizontalCenter
            width: Math.min(implicitWidth, col.width * 0.8); elide: Text.ElideRight
            text: raiz.nombreTitulo(col.actual.nombre); color: "white"
            font.family: raiz.familia; font.pixelSize: px(80); font.weight: Font.Bold; font.capitalization: Font.Capitalize
        }
        Text {
            visible: raiz.lista.length > 0
            anchors.horizontalCenter: parent.horizontalCenter
            text: Math.round(col.actual.dur || 0) + " s · " + (col.actual.planos || 0) + " planos · " + raiz.ritmo(col.actual)
            color: "#9DB0B6"; font.family: raiz.familia; font.pixelSize: px(32)
        }
        Row {
            visible: raiz.lista.length > 0
            anchors.horizontalCenter: parent.horizontalCenter
            spacing: px(20)
            Boton {
                escala: raiz.escala; familia: raiz.familia
                principal: raiz.usada(carrusel.currentIndex)
                icono: raiz.usada(carrusel.currentIndex) ? "palomita" : "check"
                texto: raiz.usada(carrusel.currentIndex) ? "En uso" : "Usar en el video"
                onClic: raiz.accion("marcar", col.actual.nombre || "")
            }
            Boton {
                escala: raiz.escala; familia: raiz.familia
                icono: "play"; texto: "Vista previa"
                onClic: raiz.accion("ver", col.actual.nombre || "")
            }
        }
        // (2-dic, la persona: «coloca abajo poner captions, ya que algunas plantillas no tienen y quisiera poner»)
        // debajo, «Poner captions» por plantilla (accion «captions»: estado «captions_plantillas»; al armar,
        // armar_ref.captions_propios). La que ya trae los suyos lo dice, sin poder pulsarse.
        Item {
            id: filaCap
            visible: raiz.lista.length > 0
            anchors.horizontalCenter: parent.horizontalCenter
            width: botonCap.implicitWidth; height: botonCap.implicitHeight
            readonly property string mirada: col.actual.nombre || ""
            onMiradaChanged: entradaCap.restart()
            transform: Translate { id: deslizCap }
            ParallelAnimation { id: entradaCap
                SequentialAnimation { PropertyAction { target: filaCap; property: "opacity"; value: 0 }
                    PauseAnimation { duration: 90 }
                    NumberAnimation { target: filaCap; property: "opacity"; to: 1; duration: 320; easing.type: Easing.OutCubic } }
                SequentialAnimation { PropertyAction { target: deslizCap; property: "y"; value: raiz.px(12) }
                    PauseAnimation { duration: 90 }
                    NumberAnimation { target: deslizCap; property: "y"; to: 0; duration: 420; easing.type: Easing.OutQuint } } }
            Boton {
                id: botonCap
                anchors.fill: parent
                escala: raiz.escala; familia: raiz.familia
                readonly property bool trae: !!col.actual.trae_captions
                readonly property bool puestos: (raiz.d.captions || []).indexOf(col.actual.nombre) >= 0
                activo: !trae
                principal: !trae && puestos
                icono: trae || puestos ? "palomita" : "texto"
                texto: trae ? "Trae sus captions" : (puestos ? "Con captions" : "Poner captions")
                onClic: if (!trae) raiz.accion("captions", col.actual.nombre || "")
            }
        }

        // ---------------------------------------------------------------- sin plantillas: la invitacion a soltar
        Rectangle {
            id: zonaVacia
            visible: raiz.lista.length === 0
            width: col.width; height: px(520)
            radius: px(32); color: soltar.containsDrag ? Qt.rgba(1, 1, 1, 0.06) : Qt.rgba(1, 1, 1, 0.02)
            Behavior on color { ColorAnimation { duration: 220 } }
            border.width: px(3); border.color: soltar.containsDrag ? "#FFFFFF" : Qt.rgba(1, 1, 1, 0.10 + 0.08 * zonaVacia.resp)
            Behavior on border.color { ColorAnimation { duration: 200 } }
            // (1.8.4) el borde respira despacio mientras espera; al arrastrar un video encima, la zona crece con resorte
            readonly property bool _quieto: typeof quieto !== "undefined" && quieto
            property real resp: 0
            SequentialAnimation on resp { loops: Animation.Infinite; running: raiz.activa && zonaVacia.visible && !zonaVacia._quieto
                NumberAnimation { to: 1; duration: 1800; easing.type: Easing.InOutSine }
                NumberAnimation { to: 0; duration: 1800; easing.type: Easing.InOutSine } }
            scale: soltar.containsDrag && !_quieto ? 1.015 : 1
            Behavior on scale { SpringAnimation { spring: 3.5; damping: 0.32; epsilon: 0.0005 } }
            Column {
                anchors.centerIn: parent
                spacing: px(22)
                Image { anchors.horizontalCenter: parent.horizontalCenter; width: px(100); height: width
                    source: "image://icono/pelicula/" + (soltar.containsDrag ? "FFFFFF" : "9DB0B6") + "/" + width
                    sourceSize: Qt.size(width * 4, height * 4)
                    // (1.8.4) flota con Translate: animar «y» dentro de una Column choca con la Column (se quedaba quieta)
                    transform: Translate { id: flota; y: 0 }
                    SequentialAnimation { loops: Animation.Infinite; running: raiz.activa && zonaVacia.visible && !zonaVacia._quieto
                        NumberAnimation { target: flota; property: "y"; to: -px(10); duration: 1400; easing.type: Easing.InOutSine }
                        NumberAnimation { target: flota; property: "y"; to: 0; duration: 1400; easing.type: Easing.InOutSine } } }
                Text { anchors.horizontalCenter: parent.horizontalCenter; color: "#F1F5F6"
                    text: "Suelta aquí un video"; font.family: raiz.familia; font.pixelSize: px(40); font.weight: Font.DemiBold }
                Text { anchors.horizontalCenter: parent.horizontalCenter; color: "#9DB0B6"
                    text: "Reel, TikTok o CapCut: se copian sus cortes y su música"
                    font.family: raiz.familia; font.pixelSize: px(30) }
            }
        }

        // ---------------------------------------------------------------- el ABANICO de portadas 9:16
        // (1-dic, 1.9.29, la persona eligio la propuesta 6 «Abanico» de 10) las portadas abiertas como cartas en un
        // arco: la del frente arriba, derecha y grande; las demas bajan, se inclinan hacia afuera y se oscurecen.
        // Mismo manejo que el carrusel de antes: clic en una de los lados, arrastrar, la rueda o las flechas.
        PathView {
            id: carrusel
            objectName: "carrusel"
            visible: raiz.lista.length > 0
            width: col.width; height: visible ? Math.round(alto * 1.33) : 0
            focus: true
            activeFocusOnTab: true
            model: raiz.lista
            // siempre impar a la vista (la del frente al centro); con pocas, el arco se encoge para no separarlas
            pathItemCount: count >= 7 ? 7 : (count === 2 ? 2 : Math.max(1, count % 2 ? count : count - 1))
            preferredHighlightBegin: 0.5; preferredHighlightEnd: 0.5
            highlightRangeMode: PathView.StrictlyEnforceRange
            highlightMoveDuration: 420
            interactive: count > 1
            function ir(i) { forceActiveFocus(); if (i >= 0 && i < count && i !== currentIndex) currentIndex = i }
            Keys.onLeftPressed: ir((currentIndex - 1 + count) % count)
            Keys.onRightPressed: ir((currentIndex + 1) % count)
            Keys.onReturnPressed: raiz.accion("marcar", (raiz.lista[currentIndex] || {}).nombre || "")
            Keys.onEnterPressed: raiz.accion("marcar", (raiz.lista[currentIndex] || {}).nombre || "")
            Keys.onSpacePressed: raiz.accion("marcar", (raiz.lista[currentIndex] || {}).nombre || "")

            // la portada del frente: hasta 371 x 660 (1.9.33, mas grande), menos si la ventana es baja (que quepa entera
            // con las opciones de abajo); nunca menos de 360
            readonly property real alto: raiz.altoZona > 0
                ? Math.max(px(360), Math.min(px(660), (raiz.altoZona - px(24) - y - px(68) - px(60)) / 1.33))
                : px(660)
            readonly property real k: Math.min(1, pathItemCount / 7)  // con menos portadas, menos arco
            readonly property real medio: (width / 2 - px(60)) * k
            readonly property real yC: alto / 2 + px(20)
            readonly property real yE: yC + px(175) * k
            readonly property real giro: 18 * k
            path: Path {
                startX: carrusel.width / 2 - carrusel.medio; startY: carrusel.yE
                PathAttribute { name: "esc"; value: 0.84 }
                PathAttribute { name: "giro"; value: -carrusel.giro }
                PathAttribute { name: "osc"; value: 0.55 }
                PathAttribute { name: "capa"; value: 0 }
                PathQuad { x: carrusel.width / 2; y: carrusel.yC
                    controlX: carrusel.width / 2 - carrusel.medio * 0.46; controlY: carrusel.yC }
                PathAttribute { name: "esc"; value: 1.0 }
                PathAttribute { name: "giro"; value: 0 }
                PathAttribute { name: "osc"; value: 0 }
                PathAttribute { name: "capa"; value: 10 }
                PathQuad { x: carrusel.width / 2 + carrusel.medio; y: carrusel.yE
                    controlX: carrusel.width / 2 + carrusel.medio * 0.46; controlY: carrusel.yC }
                PathAttribute { name: "esc"; value: 0.84 }
                PathAttribute { name: "giro"; value: carrusel.giro }
                PathAttribute { name: "osc"; value: 0.55 }
                PathAttribute { name: "capa"; value: 0 }
            }
            delegate: Portada {
                dato: modelData
                width: Math.round(carrusel.alto * 9 / 16); height: carrusel.alto
                centro: PathView.isCurrentItem
                usada: raiz.marcadas.indexOf(modelData.nombre) >= 0
                scale: PathView.esc === undefined ? 1 : PathView.esc
                rotation: PathView.giro === undefined ? 0 : PathView.giro
                oscuro: PathView.osc === undefined ? 0 : PathView.osc
                z: PathView.capa === undefined ? 0 : PathView.capa
                onTocar: { carrusel.forceActiveFocus(); if (centro) raiz.accion("marcar", modelData.nombre); else carrusel.ir(index) }
            }
        }

        // abajo, en pastillas: las opciones (para todas las plantillas) y «Agregar plantilla»
        Row {
            anchors.horizontalCenter: parent.horizontalCenter
            spacing: px(16)
            Repeater {
                model: raiz.lista.length > 0 ? raiz.opcionesL : []      // sin plantillas las opciones aun no sirven
                Rectangle {
                    height: px(68); width: filaO.implicitWidth + px(44); radius: height / 2
                    color: Qt.rgba(1, 1, 1, 0.05); border.width: 1; border.color: Qt.rgba(1, 1, 1, 0.10)
                    Row { id: filaO; anchors.centerIn: parent; spacing: px(14)
                        Image { anchors.verticalCenter: parent.verticalCenter; width: px(30); height: width
                            source: "image://icono/" + raiz.iconoOpcion(modelData.clave) + "/9DB0B6/" + width
                            sourceSize: Qt.size(width * 4, height * 4) }
                        Text { anchors.verticalCenter: parent.verticalCenter; text: raiz.textoOpcion(modelData)
                            color: "#E5ECEE"; font.family: raiz.familia; font.pixelSize: px(28) }
                        Interruptor { anchors.verticalCenter: parent.verticalCenter; escala: raiz.escala * 0.72; si: modelData.si
                            onCambiado: (si) => raiz.accion("opcion", { "clave": modelData.clave, "si": si }) }
                    }
                }
            }
            Rectangle {
                id: agregar
                height: px(68); width: filaA.implicitWidth + px(48); radius: height / 2
                color: zonaA.containsMouse ? Qt.rgba(1, 1, 1, 0.10) : Qt.rgba(1, 1, 1, 0.05)
                Behavior on color { ColorAnimation { duration: 160 } }
                border.width: 1; border.color: Qt.rgba(1, 1, 1, zonaA.containsMouse ? 0.22 : 0.10)
                scale: zonaA.pressed ? 0.96 : 1
                Behavior on scale { NumberAnimation { duration: 140; easing.type: Easing.OutCubic } }
                Row { id: filaA; anchors.centerIn: parent; spacing: px(12)
                    Image { anchors.verticalCenter: parent.verticalCenter; width: px(30); height: width
                        source: "image://icono/carpeta/F1F5F6/" + width; sourceSize: Qt.size(width * 4, height * 4) }
                    Text { anchors.verticalCenter: parent.verticalCenter; text: "Agregar plantilla"; color: "#F1F5F6"
                        font.family: raiz.familia; font.pixelSize: px(28); font.weight: Font.DemiBold } }
                MouseArea { id: zonaA; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor
                    onClicked: raiz.accion("agregar", 0) }
            }
        }
    }

    // la rueda, sobre el carrusel (solo la rueda: el arrastre y los clics siguen llegando a las portadas)
    MouseArea {
        visible: carrusel.visible
        x: col.x + carrusel.x; y: col.y + carrusel.y
        width: carrusel.width; height: carrusel.height
        acceptedButtons: Qt.NoButton
        property real _acum: 0
        onWheel: function(ev) {
            _acum += ev.angleDelta.y !== 0 ? ev.angleDelta.y : -ev.angleDelta.x
            if (Math.abs(_acum) < 120) return
            var paso = _acum > 0 ? -1 : 1
            _acum = 0
            carrusel.ir((carrusel.currentIndex + paso + carrusel.count) % carrusel.count)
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
        border.width: px(4); border.color: "#FFFFFF"
        opacity: soltar.containsDrag ? 1 : 0
        Behavior on opacity { NumberAnimation { duration: 200; easing.type: Easing.OutCubic } }
        Text { anchors.centerIn: parent; text: "Suelta para convertirlo en plantilla"; color: "white"
            font.family: raiz.familia; font.pixelSize: px(48); font.weight: Font.Bold }
    }

    component Seccion: Row {
        property string texto: ""
        property string icono: ""
        spacing: px(18)
        Image { anchors.verticalCenter: parent.verticalCenter; width: px(34); height: width
            source: "image://icono/" + parent.icono + "/E2B04F/" + width; sourceSize: Qt.size(width * 4, height * 4) }
        Text { anchors.verticalCenter: parent.verticalCenter; text: parent.texto; color: "#E2B04F"
            font.family: raiz.familia; font.pixelSize: px(30); font.weight: Font.DemiBold
            font.capitalization: Font.AllUppercase; font.letterSpacing: px(4) }
    }

    // ------------------------------------------------------------------ una plantilla: portada 9:16
    // (1.9.33, la persona: «que NO se mueva con el mouse; más grande, con los bordes bien hechos y con animación al
    // seleccionarlo») Quieta bajo el raton (solo sube un poco la de los lados). La foto va recortada con las esquinas
    // REDONDAS de verdad (mascara: el clip de QML recorta en cuadrado y las esquinas de la foto se salian del borde) y el
    // borde es una linea limpia por encima. Al elegirla: un pequeño salto, un aro que se abre y la palomita que rebota.
    component Portada: Item {
        id: c
        property var dato: ({})
        property bool centro: false
        property bool usada: false
        property real oscuro: 0          // (1.9.29) las del abanico se oscurecen hacia las orillas
        signal tocar()
        width: px(350); height: px(622)
        readonly property bool _quieto: typeof quieto !== "undefined" && quieto
        readonly property real radio: px(30)

        // al elegirla (no al abrir la pagina): salto, aro y palomita
        property bool _lista: false
        Component.onCompleted: _lista = true
        onUsadaChanged: if (_lista && !_quieto) { if (usada) elegida.restart(); else soltada.restart() }
        SequentialAnimation { id: elegida
            NumberAnimation { target: cuerpo; property: "scale"; to: 1.06; duration: 140; easing.type: Easing.OutQuad }
            NumberAnimation { target: cuerpo; property: "scale"; to: 1.0; duration: 420; easing.type: Easing.OutBack; easing.overshoot: 2.2 } }
        SequentialAnimation { id: soltada
            NumberAnimation { target: cuerpo; property: "scale"; to: 0.96; duration: 120; easing.type: Easing.OutQuad }
            NumberAnimation { target: cuerpo; property: "scale"; to: 1.0; duration: 300; easing.type: Easing.OutCubic } }

        Item {
            id: cuerpo
            anchors.fill: parent
            y: zona.containsMouse && !c.centro ? -px(10) : 0
            Behavior on y { NumberAnimation { duration: 200; easing.type: Easing.OutCubic } }

            // la sombra suave debajo
            Rectangle { anchors.fill: parent; anchors.margins: -px(2); anchors.topMargin: px(16)
                radius: c.radio + px(4); color: "black"; opacity: c.centro ? 0.45 : 0.25 }

            // el aro que se abre al elegirla
            Rectangle {
                id: aro
                anchors.centerIn: parent
                width: parent.width; height: parent.height; radius: c.radio
                color: "transparent"; border.width: px(3); border.color: "#FFFFFF"
                opacity: 0
                ParallelAnimation { id: abre
                    NumberAnimation { target: aro; property: "scale"; from: 1.0; to: 1.10; duration: 620; easing.type: Easing.OutCubic }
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
                    // la del centro se acerca muy despacio (como si corriera el video)
                    scale: c.centro && !c._quieto ? 1.05 : 1
                    Behavior on scale { NumberAnimation { duration: 6000; easing.type: Easing.InOutSine } }
                }
                Image {                      // sin portada: el icono
                    visible: !c.dato.portada
                    anchors.centerIn: parent; width: px(90); height: width
                    source: "image://icono/pelicula/9DB0B6/" + width; sourceSize: Qt.size(width * 4, height * 4)
                }
            }
            // las de los lados, mas oscuras (fuera de la mascara: dentro de la capa no se refrescaba)
            Rectangle { anchors.fill: parent; radius: c.radio; antialiasing: true; color: "black"; opacity: c.oscuro }
            Item { id: forma; anchors.fill: parent; layer.enabled: true; visible: false
                Rectangle { anchors.fill: parent; radius: c.radio; antialiasing: true } }

            // el borde: una linea limpia encima (blanca si se usa, dorada si solo se mira, tenue en las demas)
            Rectangle {
                anchors.fill: parent; radius: c.radio; color: "transparent"; antialiasing: true
                border.width: c.usada ? px(4) : (c.centro ? px(3) : 1)
                border.color: c.usada ? "#FFFFFF" : (c.centro ? "#E2B04F" : Qt.rgba(1, 1, 1, 0.16))
                Behavior on border.color { ColorAnimation { duration: 220 } }
            }

            // la palomita de las usadas (tambien a los lados)
            Rectangle {
                x: parent.width - width - px(20); y: px(20)
                width: px(54); height: width; radius: width / 2
                color: "#FFFFFF"
                scale: c.usada ? 1 : 0.4; opacity: c.usada ? 1 : 0
                Behavior on opacity { NumberAnimation { duration: 160; easing.type: Easing.OutCubic } }
                Behavior on scale { NumberAnimation { duration: 380; easing.type: Easing.OutBack; easing.overshoot: 2.6 } }
                Image { anchors.centerIn: parent; width: px(32); height: width
                    source: "image://icono/palomita/0B0D0E/" + width; sourceSize: Qt.size(width * 4, height * 4) }
            }
        }
        // (1-dic, 1.9.29, la persona: «con doble clic reproduce la plantilla») doble clic = su video en un popup
        MouseArea { id: zona; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: c.tocar()
            onDoubleClicked: raiz.accion("ver", c.dato.nombre) }
    }
}
