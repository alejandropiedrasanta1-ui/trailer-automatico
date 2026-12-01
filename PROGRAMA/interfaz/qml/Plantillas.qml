// (1.7, parte 4) Pagina Plantillas: las plantillas de video (Reels, TikTok, CapCut). (1.7.8, la persona: «aplica lo
// mismo para Plantilla», como el carrusel de Tráilers) Las portadas 9:16 en CARRUSEL: la del centro es la que se mira
// (clic en una de los lados, arrastrar o la rueda) y debajo dice su nombre, sus planos y «Usar en el tráiler» / «Usada».
// Se pueden usar VARIAS (cada una sale como un video mas): las usadas llevan su palomita aunque esten a un lado.
// (1.9.29) Ahora en ABANICO (propuesta 6), con el nombre, «En uso» y «Vista previa» arriba y las opciones abajo.
// Soltar un video encima = convertirlo en plantilla. Python (PaginaQML) pone d = {lista: [{nombre, portada, dur,
// planos}], marcadas, opciones: [{clave, texto, si}]} y hace accion("marcar"|"opcion"|"agregar").
import QtQuick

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
    implicitHeight: col.implicitHeight + px(30)

    Column {
        id: col
        width: Math.min(parent.width - px(120), px(1700))
        anchors.horizontalCenter: parent.horizontalCenter
        y: px(24)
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
            Rectangle {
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
            width: col.width; height: visible ? px(690) : 0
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

            readonly property real alto: px(500)                     // la portada del frente (281 x 500)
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
    component Portada: Item {
        id: c
        property var dato: ({})
        property bool centro: false
        property bool usada: false
        property real oscuro: 0          // (1.9.29) las del abanico se oscurecen hacia las orillas
        signal tocar()
        width: px(350); height: px(622)
        HoverHandler { id: hvP }

        Item {
            id: incl
            anchors.fill: parent
            // (1.7.8) se inclina hacia el raton (perspectiva) y vuelve suave al salir
            // (1.9.33, la persona: «al pasar el mouse en las plantillas verticales que se mueva con el mouse») mas
            // marcado y siguiendo al raton: se inclina mas, se corre un poco hacia el y la foto de dentro se mueve al
            // reves (profundidad). Solo mientras el raton esta encima; al salir vuelve con un resorte.
            readonly property real _mx: hvP.hovered && !_quieto ? hvP.point.position.x / Math.max(1, width) - 0.5 : 0   // -0,5 a 0,5
            readonly property real _my: hvP.hovered && !_quieto ? hvP.point.position.y / Math.max(1, height) - 0.5 : 0
            property real _ry: _mx * -22
            property real _rx: _my * 16
            property real _dx: _mx * px(26)
            property real _dy: _my * px(18)
            readonly property bool _quieto: typeof quieto !== "undefined" && quieto
            Behavior on _ry { NumberAnimation { duration: hvP.hovered ? 120 : 420; easing.type: hvP.hovered ? Easing.OutCubic : Easing.OutBack; easing.overshoot: 1.4 } }
            Behavior on _rx { NumberAnimation { duration: hvP.hovered ? 120 : 420; easing.type: hvP.hovered ? Easing.OutCubic : Easing.OutBack; easing.overshoot: 1.4 } }
            Behavior on _dx { NumberAnimation { duration: hvP.hovered ? 120 : 420; easing.type: Easing.OutCubic } }
            Behavior on _dy { NumberAnimation { duration: hvP.hovered ? 120 : 420; easing.type: Easing.OutCubic } }
            transform: [
                Translate { x: incl._dx; y: incl._dy },
                // (1.8.0) con el id: dentro de Rotation `_ry` a secas no existe (no se inclinaba nunca)
                Rotation { origin.x: incl.width / 2; origin.y: incl.height / 2; axis { x: 0; y: 1; z: 0 } angle: incl._ry },
                Rotation { origin.x: incl.width / 2; origin.y: incl.height / 2; axis { x: 1; y: 0; z: 0 } angle: incl._rx }
            ]
            y: zona.containsMouse && !c.centro ? -px(8) : 0
            Behavior on y { NumberAnimation { duration: 180; easing.type: Easing.OutCubic } }
            scale: zona.pressed ? 0.98 : 1
            Behavior on scale { NumberAnimation { duration: zona.pressed ? 90 : 300; easing.type: zona.pressed || (typeof quieto !== "undefined" && quieto) ? Easing.OutQuad : Easing.OutBack; easing.overshoot: 2.2 } }

            // el halo de la del centro (verde si se usa, dorado si solo se mira)
            Rectangle { anchors.fill: parent; anchors.margins: -px(14); radius: px(40); color: "transparent"
                border.width: px(14); border.color: c.usada ? "#FFFFFF" : "#E2B04F"
                opacity: c.centro ? 0.20 : 0; Behavior on opacity { NumberAnimation { duration: 240; easing.type: Easing.OutCubic } } }

            Rectangle {
                anchors.fill: parent
                radius: px(28)
                color: "#0B1A1F"
                clip: true
                border.width: c.usada ? px(5) : (c.centro ? px(3) : 1)
                border.color: c.usada ? "#FFFFFF" : (c.centro ? "#E2B04F" : Qt.rgba(1, 1, 1, 0.16))
                Behavior on border.color { ColorAnimation { duration: 200 } }
                Image {
                    anchors.fill: parent; anchors.margins: parent.border.width
                    source: c.dato.portada || ""
                    fillMode: Image.PreserveAspectCrop
                    asynchronous: true
                    // la del centro se acerca muy despacio (como si corriera el video); con el raton encima, un poco mas
                    // para que la foto pueda moverse al reves sin que se vean las orillas
                    scale: hvP.hovered && !incl._quieto ? 1.12 : (c.centro && !incl._quieto ? 1.06 : 1)     // (1.8.5) con movimiento reducido, quieta
                    Behavior on scale { NumberAnimation { duration: hvP.hovered ? 300 : 6000; easing.type: Easing.InOutSine } }
                    transform: Translate { x: -incl._mx * c.width * 0.08; y: -incl._my * c.height * 0.06
                        Behavior on x { NumberAnimation { duration: 140; easing.type: Easing.OutCubic } }
                        Behavior on y { NumberAnimation { duration: 140; easing.type: Easing.OutCubic } } }
                }
                // (1.7.8) el reflejo que cruza la portada siguiendo al cursor
                Rectangle {
                    width: parent.width * 0.5; height: parent.height * 2
                    y: -parent.height * 0.5; rotation: 22
                    x: (hvP.hovered ? hvP.point.position.x : -parent.width) - width / 2
                    Behavior on x { NumberAnimation { duration: 260; easing.type: Easing.OutCubic } }
                    opacity: hvP.hovered ? 1 : 0
                    Behavior on opacity { NumberAnimation { duration: 220; easing.type: Easing.OutCubic } }
                    gradient: Gradient { orientation: Gradient.Horizontal
                        GradientStop { position: 0.0; color: Qt.rgba(1, 1, 1, 0) }
                        GradientStop { position: 0.5; color: Qt.rgba(1, 1, 1, 0.16) }
                        GradientStop { position: 1.0; color: Qt.rgba(1, 1, 1, 0) } }
                }
                Rectangle { anchors.fill: parent; color: "black"; opacity: c.oscuro }
                // sin portada: el icono
                Image {
                    visible: !c.dato.portada
                    anchors.centerIn: parent; width: px(90); height: width
                    source: "image://icono/pelicula/9DB0B6/" + width; sourceSize: Qt.size(width * 4, height * 4)
                }
                Rectangle {
                    anchors.left: parent.left; anchors.right: parent.right; anchors.bottom: parent.bottom
                    height: parent.height * 0.35
                    gradient: Gradient { GradientStop { position: 0; color: "transparent" } GradientStop { position: 1; color: Qt.rgba(0, 0, 0, 0.7) } }
                }
                Text {
                    x: px(24); width: parent.width - px(48)
                    anchors.bottom: parent.bottom; anchors.bottomMargin: px(22)
                    text: raiz.nombreBonito(c.dato.nombre); elide: Text.ElideRight; color: "white"
                    font.family: raiz.familia; font.pixelSize: px(30); font.weight: Font.DemiBold; font.capitalization: Font.Capitalize
                    visible: false                         // (1.9.29, abanico) el nombre va arriba, en grande
                    Behavior on opacity { NumberAnimation { duration: 200; easing.type: Easing.OutCubic } }
                }
            }
            // la palomita de las usadas (tambien a los lados)
            Rectangle {
                x: parent.width - width - px(18); y: px(18)
                width: px(52); height: width; radius: width / 2
                color: "#FFFFFF"; border.width: px(3); border.color: "#04150D"
                scale: c.usada ? 1 : 0.6; opacity: c.usada ? 1 : 0
                Behavior on opacity { NumberAnimation { duration: 120; easing.type: Easing.OutCubic } }
                Behavior on scale { NumberAnimation { duration: 220; easing.type: Easing.OutBack; easing.overshoot: 1.6 } }
                Image { anchors.centerIn: parent; width: px(32); height: width
                    source: "image://icono/palomita/04150D/" + width; sourceSize: Qt.size(width * 4, height * 4) }
            }
        }
        // (1-dic, 1.9.29, la persona: «con doble clic reproduce la plantilla») doble clic = su video en un popup
        MouseArea { id: zona; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: c.tocar()
            onDoubleClicked: raiz.accion("ver", c.dato.nombre) }
    }
}
