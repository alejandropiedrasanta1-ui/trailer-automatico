// (1.7, parte 4) Pagina Tráilers: «Elige el estilo». (1.7.9, la persona eligio la propuesta B) La musica en PORTADAS
// en carrusel: la del centro es la elegida (clic en una de los lados, arrastrar o la rueda del raton), con su ▶ para
// oirla; un disco gira despacio solo en la elegida. La intro, en pastillas con sus 8 fotos latiendo a su ritmo.
// Python (PaginaQML) pone d = {estilos, estilo, intros, intro, speed_ramp} y hace accion("estilo"|"oir"|"intro"|
// "ver_intro", i) o accion("speed_ramp", si).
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
    // las listas solo se renuevan si cambian (si no, el Repeater rehace las tarjetas y repite su entrada)
    property var estilosL: []
    property var introsL: []
    property var propiasL: []
    property var largasL: []
    onDChanged: {
        if (JSON.stringify(d.propias || []) !== JSON.stringify(propiasL)) propiasL = d.propias || []
        if (JSON.stringify(d.largas || []) !== JSON.stringify(largasL)) largasL = d.largas || []
        if (JSON.stringify(d.estilos || []) !== JSON.stringify(estilosL)) estilosL = d.estilos || []
        if (JSON.stringify(d.intros || []) !== JSON.stringify(introsL)) introsL = d.intros || []
        carrusel.alDato()
    }
    function px(v) { return Math.round(v * escala) }
    // (1.8.4) con movimiento reducido entra solo fundiendose (sin deslizar); «entro» avisa a las piezas que
    // escalonan su entrada (antes se animaban al crearse la pagina, escondida, y nunca se veia)
    signal entro()
    onEntro: carrusel.alDato()          // (1.8.5) al mostrarse, la elegida al centro
    function entrar(dx) { var q = typeof quieto !== "undefined" && quieto
        opacity = 0; baja.x = q ? 0 : (dx || 0) * px(60); baja.y = (q || dx) ? 0 : px(14); entra.restart(); entro() }   // (1.7.8) dx: +1 entra desde la derecha (pestaña de mas adelante), -1 desde la izquierda
    transform: Translate { id: baja }
    ParallelAnimation { id: entra
        NumberAnimation { target: raiz; property: "opacity"; to: 1; duration: 200; easing.type: Easing.OutCubic }
        NumberAnimation { target: baja; property: "y"; to: 0; duration: 280; easing.type: Easing.OutQuint }
        NumberAnimation { target: baja; property: "x"; to: 0; duration: 300; easing.type: Easing.OutQuint } }

    implicitHeight: col.implicitHeight + px(60)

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
                                     "zoom": [7, 6, 5, 5, 5, 4, 4, 4] })
    readonly property var textosIntro: ({ "rampa": "Cada 5 cuadros", "acelera": "De lenta a rápida",
                                          "frena": "Ráfaga que se frena", "latido": "De dos en dos",
                                          "zoom": "Zoom continuo" })

    Column {
        id: col
        width: Math.min(parent.width - px(120), px(1700))
        anchors.horizontalCenter: parent.horizontalCenter
        y: px(36)
        spacing: px(14)

        Text { anchors.horizontalCenter: parent.horizontalCenter; text: "Elige el estilo"; color: "white"
            font.family: raiz.familia; font.pixelSize: px(72); font.weight: Font.Bold }
        Text { anchors.horizontalCenter: parent.horizontalCenter; color: "#9DB0B6"
            text: "La portada del centro es la elegida: haz clic en otra, arrástralas o usa la rueda. Con ▶ la escuchas."
            font.family: raiz.familia; font.pixelSize: px(30) }
        Item { width: 1; height: px(4) }

        // ---------------------------------------------------------------- (1.9.6) la plantilla del tráiler
        // La persona: «Plantilla 1 la que haces actualmente y Plantilla 2» (como el video «denis y iris»). d.plantilla =
        // 1 | 2, d.plantilla2 = si esta importada; accion("plantilla", n)
        Item { width: col.width; height: px(84)
            Seccion { anchors.verticalCenter: parent.verticalCenter; texto: "Plantilla"; icono: "claqueta" } }
        Row {
            id: filaPlantilla
            spacing: px(22)
            readonly property real ancho: (col.width - spacing) / 2
            Repeater {
                model: [["1", "Plantilla 1", "La de siempre: 1, 3, 15 y 30 min", "pelicula"],
                        ["2", "Plantilla 2", "Como «Denis e Iris»: 2:55 de cine, su música y sus fundidos", "claqueta"]]
                Rectangle {
                    id: tarjetaP
                    readonly property int n: parseInt(modelData[0])
                    readonly property bool elegida: (raiz.d.plantilla || 1) === n
                    readonly property bool hay: n === 1 || !!raiz.d.plantilla2
                    width: filaPlantilla.ancho; height: px(160); radius: px(28)
                    opacity: hay ? 1 : 0.4
                    color: elegida ? Qt.rgba(0.17, 0.82, 0.55, 0.16) : (zonaP.containsMouse ? Qt.rgba(1, 1, 1, 0.07)
                                                                                           : Qt.rgba(1, 1, 1, 0.04))
                    border.width: elegida ? px(4) : px(2)
                    border.color: elegida ? "#3BEE9F" : Qt.rgba(0.85, 0.69, 0.36, 0.45)
                    scale: zonaP.pressed ? 0.98 : 1
                    Behavior on color { ColorAnimation { duration: 220 } }
                    Behavior on border.color { ColorAnimation { duration: 220 } }
                    Behavior on scale { NumberAnimation { duration: 140; easing.type: Easing.OutCubic } }
                    // (30-nov, la persona: «la vista previa igual que Plantilla 1»; eligio «tarjeta con imagen y ▶»)
                    // d.vistas[n] = {portada, video}: la portada en 16:9 y un ▶ que abre su video (accion «ver_plantilla»)
                    readonly property var vista: (raiz.d.vistas || {})[modelData[0]] || ({})
                    readonly property bool conPortada: !!vista.portada
                    Row {
                        anchors.verticalCenter: parent.verticalCenter; x: px(18); spacing: px(24)
                        Item {
                            anchors.verticalCenter: parent.verticalCenter
                            width: tarjetaP.conPortada ? height * 16 / 9 : px(58); height: tarjetaP.conPortada ? tarjetaP.height - px(30) : px(58)
                            Image { anchors.centerIn: parent; visible: !tarjetaP.conPortada; width: px(58); height: width
                                source: "image://icono/" + modelData[3] + "/" + (tarjetaP.elegida ? "3BEE9F" : "E2B04F") + "/" + width
                                sourceSize: Qt.size(width * 4, height * 4) }
                            Rectangle {
                                id: marcoP
                                anchors.fill: parent; visible: tarjetaP.conPortada; radius: px(16); clip: true; color: "#0B0F12"
                                layer.enabled: visible; layer.smooth: true
                                Image { id: portadaP; anchors.fill: parent; source: tarjetaP.vista.portada || ""; asynchronous: true
                                    fillMode: Image.PreserveAspectCrop; sourceSize.width: width * 2
                                    opacity: status === Image.Ready ? 1 : 0
                                    Behavior on opacity { NumberAnimation { duration: 320; easing.type: Easing.OutCubic } } }
                            }
                        }
                        Column {
                            anchors.verticalCenter: parent.verticalCenter
                            Text { text: modelData[1]; color: "white"; font.family: raiz.familia; font.pixelSize: px(38)
                                font.weight: Font.Bold }
                            Text { text: tarjetaP.hay ? modelData[2] : "Falta importar el video de referencia"
                                color: "#9DB0B6"; font.family: raiz.familia; font.pixelSize: px(24); wrapMode: Text.WordWrap
                                maximumLineCount: 2; elide: Text.ElideRight
                                width: tarjetaP.width - (tarjetaP.conPortada ? (tarjetaP.height - px(30)) * 16 / 9 : px(58))
                                       - px(18 + 24 + 36) - (verP.visible ? verP.width + px(24) : 0) }
                        }
                    }
                    MouseArea { id: zonaP; anchors.fill: parent; hoverEnabled: true
                        cursorShape: tarjetaP.hay ? Qt.PointingHandCursor : Qt.ArrowCursor
                        onClicked: if (tarjetaP.hay && !tarjetaP.elegida) raiz.accion("plantilla", tarjetaP.n) }
                    // ▶ ver su video (como el de las intros: vidrio verde)
                    Rectangle {
                        id: verP
                        anchors.verticalCenter: parent.verticalCenter; x: parent.width - width - px(26)
                        width: px(72); height: width; radius: width / 2; color: "transparent"
                        visible: opacity > 0
                        opacity: tarjetaP.vista.video ? 1 : 0
                        Behavior on opacity { NumberAnimation { duration: 240; easing.type: Easing.OutCubic } }
                        Vidrio { anchors.fill: parent; radio: parent.radius; tinte: "#22C47E"; tinteA: 0.85; brillo: "#22C47E"; brilloA: 0.55; filo: 1.0; encima: zonaVer.containsMouse; apretado: zonaVer.pressed }
                        scale: zonaVer.pressed ? 0.9 : (zonaVer.containsMouse ? 1.06 : 1)
                        Behavior on scale { NumberAnimation { duration: zonaVer.pressed ? 90 : 260; easing.type: Easing.OutBack; easing.overshoot: 2.0 } }
                        Image { anchors.centerIn: parent; anchors.horizontalCenterOffset: px(3); width: px(32); height: width
                            source: "image://icono/play/04150D/" + width; sourceSize: Qt.size(width * 4, height * 4) }
                        MouseArea { id: zonaVer; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor
                            onClicked: raiz.accion("ver_plantilla", tarjetaP.n) }
                    }
                }
            }
        }

        // ---------------------------------------------------------------- (26-nov) TUS plantillas de tráiler
        // La persona: «en la página de Tráiler deja un apartado donde pueda subir mi plantilla y ya tú la armas
        // directamente». d.propias = [{nombre, dur, planos, portada, marcada}]; accion("plantilla_propia", nombre) la
        // marca o desmarca; accion("agregar_plantilla", 0) abre el selector de videos. Tambien se puede SOLTAR un video.
        Item { width: col.width; height: px(84)
            Seccion { anchors.verticalCenter: parent.verticalCenter; texto: "Tus plantillas de tráiler · 1 a 3 min"; icono: "claqueta" } }
        Text { width: col.width; wrapMode: Text.WordWrap; color: "#9DB0B6"
            text: "Sube un tráiler de 1 a 3 minutos que te guste: el programa lo analiza entero (cortes, cada plano, "
                  + "textos, cámara lenta) y arma tus tomas con su música. Las marcadas se arman junto con lo demás."
            font.family: raiz.familia; font.pixelSize: px(26) }
        Flow {
            id: filaPropias
            width: col.width; spacing: px(22)
            readonly property real ancho: Math.max(px(360), (col.width - spacing * 3) / 4)
            Repeater {
                model: raiz.propiasL
                Rectangle {
                    id: tarjetaT
                    readonly property bool marcada: !!modelData.marcada
                    width: filaPropias.ancho; height: width * 9 / 16 + px(86); radius: px(24)
                    color: marcada ? Qt.rgba(0.17, 0.82, 0.55, 0.16) : (zonaT.containsMouse ? Qt.rgba(1, 1, 1, 0.07)
                                                                                          : Qt.rgba(1, 1, 1, 0.04))
                    border.width: marcada ? px(4) : px(2)
                    border.color: marcada ? "#3BEE9F" : Qt.rgba(0.85, 0.69, 0.36, 0.45)
                    scale: zonaT.pressed ? 0.98 : 1
                    property bool lista: false                 // entra fundiendose
                    opacity: lista ? 1 : 0
                    Component.onCompleted: lista = true
                    Behavior on opacity { NumberAnimation { duration: 260; easing.type: Easing.OutCubic } }
                    Behavior on color { ColorAnimation { duration: 220 } }
                    Behavior on border.color { ColorAnimation { duration: 220 } }
                    Behavior on scale { NumberAnimation { duration: 140; easing.type: Easing.OutCubic } }
                    Rectangle {
                        id: marcoT
                        x: px(10); y: px(10); width: parent.width - px(20); height: width * 9 / 16
                        radius: px(16); color: "#101418"; clip: true
                        Image { anchors.fill: parent; source: modelData.portada || ""; asynchronous: true
                            fillMode: Image.PreserveAspectCrop; sourceSize.width: 640 }
                    }
                    Text { x: px(20); y: marcoT.y + marcoT.height + px(8); width: parent.width - px(40)
                        text: modelData.titulo || modelData.nombre; color: "white"; elide: Text.ElideRight
                        font.family: raiz.familia; font.pixelSize: px(28); font.weight: Font.Bold }
                    Text { x: px(20); y: marcoT.y + marcoT.height + px(44); width: parent.width - px(40)
                        text: modelData.detalle || ""; color: tarjetaT.marcada ? "#3BEE9F" : "#9DB0B6"
                        elide: Text.ElideRight; font.family: raiz.familia; font.pixelSize: px(22) }
                    MouseArea { id: zonaT; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor
                        onClicked: raiz.accion("plantilla_propia", modelData.nombre) }
                }
            }
            Rectangle {
                id: masT
                width: filaPropias.ancho; height: width * 9 / 16 + px(86); radius: px(24)
                color: zonaM.containsMouse ? Qt.rgba(1, 1, 1, 0.08) : Qt.rgba(1, 1, 1, 0.03)
                border.width: px(2); border.color: Qt.rgba(0.85, 0.69, 0.36, 0.55)
                scale: zonaM.pressed ? 0.98 : 1
                Behavior on color { ColorAnimation { duration: 220 } }
                Behavior on scale { NumberAnimation { duration: 140; easing.type: Easing.OutCubic } }
                Column {
                    anchors.centerIn: parent; spacing: px(10)
                    Text { anchors.horizontalCenter: parent.horizontalCenter; text: "+"; color: "#E2B04F"
                        font.family: raiz.familia; font.pixelSize: px(84); font.weight: Font.Light }
                    Text { anchors.horizontalCenter: parent.horizontalCenter; text: "Subir mi plantilla"; color: "white"
                        font.family: raiz.familia; font.pixelSize: px(30); font.weight: Font.Bold }
                    Text { anchors.horizontalCenter: parent.horizontalCenter; text: "o suelta aquí el video"
                        color: "#9DB0B6"; font.family: raiz.familia; font.pixelSize: px(22) }
                }
                MouseArea { id: zonaM; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor
                    onClicked: raiz.accion("agregar_plantilla", 0) }
            }
        }

        // ---------------------------------------------------------------- (30-nov) plantillas de 15 a 30 minutos
        // La persona: «las plantillas de tráilers son para armados de 1 a 3 minutos; crea otra sección de plantillas de
        // 15 a 30 minutos». d.largas = [{nombre, detalle, portada, marcada}]; accion("plantilla_larga", nombre) marca;
        // accion("agregar_larga", 0) sube (la duracion decide la seccion)
        Item { width: col.width; height: px(84)
            Seccion { anchors.verticalCenter: parent.verticalCenter; texto: "Plantillas de 15 a 30 minutos"; icono: "pelicula" } }
        Text { width: col.width; wrapMode: Text.WordWrap; color: "#9DB0B6"
            text: "Sube un video largo de 15 a 30 minutos editado como te gusta: se arma uno igual con tus tomas, su "
                  + "ritmo y su música. Las marcadas se arman junto con lo demás."
            font.family: raiz.familia; font.pixelSize: px(26) }
        Flow {
            id: filaLargas
            width: col.width; spacing: px(22)
            readonly property real ancho: Math.max(px(360), (col.width - spacing * 3) / 4)
            Repeater {
                model: raiz.largasL
                Rectangle {
                    id: tarjetaL
                    readonly property bool marcada: !!modelData.marcada
                    width: filaLargas.ancho; height: width * 9 / 16 + px(86); radius: px(24)
                    color: marcada ? Qt.rgba(0.17, 0.82, 0.55, 0.16) : (zonaL.containsMouse ? Qt.rgba(1, 1, 1, 0.07)
                                                                                          : Qt.rgba(1, 1, 1, 0.04))
                    border.width: marcada ? px(4) : px(2)
                    border.color: marcada ? "#3BEE9F" : Qt.rgba(0.85, 0.69, 0.36, 0.45)
                    scale: zonaL.pressed ? 0.98 : 1
                    property bool lista: false
                    opacity: lista ? 1 : 0
                    Component.onCompleted: lista = true
                    Behavior on opacity { NumberAnimation { duration: 260; easing.type: Easing.OutCubic } }
                    Behavior on color { ColorAnimation { duration: 220 } }
                    Behavior on border.color { ColorAnimation { duration: 220 } }
                    Behavior on scale { NumberAnimation { duration: 140; easing.type: Easing.OutCubic } }
                    Rectangle {
                        id: marcoL
                        x: px(10); y: px(10); width: parent.width - px(20); height: width * 9 / 16
                        radius: px(16); color: "#101418"; clip: true
                        Image { anchors.fill: parent; source: modelData.portada || ""; asynchronous: true
                            fillMode: Image.PreserveAspectCrop; sourceSize.width: 640 }
                    }
                    Text { x: px(20); y: marcoL.y + marcoL.height + px(8); width: parent.width - px(40)
                        text: modelData.titulo || modelData.nombre; color: "white"; elide: Text.ElideRight
                        font.family: raiz.familia; font.pixelSize: px(28); font.weight: Font.Bold }
                    Text { x: px(20); y: marcoL.y + marcoL.height + px(44); width: parent.width - px(40)
                        text: modelData.detalle || ""; color: tarjetaL.marcada ? "#3BEE9F" : "#9DB0B6"
                        elide: Text.ElideRight; font.family: raiz.familia; font.pixelSize: px(22) }
                    MouseArea { id: zonaL; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor
                        onClicked: raiz.accion("plantilla_larga", modelData.nombre) }
                }
            }
            Rectangle {
                width: filaLargas.ancho; height: width * 9 / 16 + px(86); radius: px(24)
                color: zonaML.containsMouse ? Qt.rgba(1, 1, 1, 0.08) : Qt.rgba(1, 1, 1, 0.03)
                border.width: px(2); border.color: Qt.rgba(0.85, 0.69, 0.36, 0.55)
                scale: zonaML.pressed ? 0.98 : 1
                Behavior on color { ColorAnimation { duration: 220 } }
                Behavior on scale { NumberAnimation { duration: 140; easing.type: Easing.OutCubic } }
                Column {
                    anchors.centerIn: parent; spacing: px(10)
                    Text { anchors.horizontalCenter: parent.horizontalCenter; text: "+"; color: "#E2B04F"
                        font.family: raiz.familia; font.pixelSize: px(84); font.weight: Font.Light }
                    Text { anchors.horizontalCenter: parent.horizontalCenter; text: "Subir plantilla larga"; color: "white"
                        font.family: raiz.familia; font.pixelSize: px(30); font.weight: Font.Bold }
                    Text { anchors.horizontalCenter: parent.horizontalCenter; text: "un video de 15 a 30 min"
                        color: "#9DB0B6"; font.family: raiz.familia; font.pixelSize: px(22) }
                }
                MouseArea { id: zonaML; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor
                    onClicked: raiz.accion("agregar_larga", 0) }
            }
        }

        Item { width: col.width; height: px(84)      // (1.7.9) misma altura que «TUS PLANTILLAS»
            Seccion { anchors.verticalCenter: parent.verticalCenter; texto: "Música"; icono: "nota" } }

        // ---------------------------------------------------------------- el carrusel de portadas
        PathView {
            id: carrusel
            width: col.width; height: px(530)
            model: raiz.estilosL
            pathItemCount: Math.min(5, Math.max(1, count))
            preferredHighlightBegin: 0.5; preferredHighlightEnd: 0.5
            highlightRangeMode: PathView.StrictlyEnforceRange
            highlightMoveDuration: 320
            interactive: count > 1
            clip: false
            property bool _sync: false
            // Python manda la elegida: el carrusel va a ella (sin volver a avisar)
            function alDato() {
                var e = raiz.d.estilo
                if (e === undefined || e < 0 || e >= count || moving || e === currentIndex) return
                _sync = true; currentIndex = e; _sync = false
            }
            function elegir(i) {
                if (i < 0 || i >= count) return
                if (i !== currentIndex) currentIndex = i
                if (i !== raiz.d.estilo) raiz.accion("estilo", i)
            }
            // (1.8.5) despues de que el PathView asiente el modelo nuevo (al cargarlo volvia a la primera, «Auto»,
            // y la elegida —Emotivo de fabrica— no quedaba al centro)
            onCountChanged: Qt.callLater(alDato)
            onMovementEnded: elegir(currentIndex)          // al soltar un arrastre: la que quedo al centro
            Keys.onLeftPressed: elegir((currentIndex - 1 + count) % count)
            Keys.onRightPressed: elegir((currentIndex + 1) % count)

            path: Path {
                startX: 0; startY: carrusel.height / 2
                PathAttribute { name: "esc"; value: 0.62 }
                PathAttribute { name: "opa"; value: 0.30 }
                PathAttribute { name: "capa"; value: 0 }
                PathLine { x: carrusel.width / 2; y: carrusel.height / 2 }
                PathAttribute { name: "esc"; value: 1.0 }
                PathAttribute { name: "opa"; value: 1.0 }
                PathAttribute { name: "capa"; value: 10 }
                PathLine { x: carrusel.width; y: carrusel.height / 2 }
                PathAttribute { name: "esc"; value: 0.62 }
                PathAttribute { name: "opa"; value: 0.30 }
                PathAttribute { name: "capa"; value: 0 }
            }
            delegate: Portada {
                nombre: modelData
                lado: { var n = carrusel.count; var d = (index - carrusel.currentIndex + n) % n; return d === 0 ? 0 : (d <= n / 2 ? 1 : -1) }
                elegida: PathView.isCurrentItem
                scale: PathView.esc === undefined ? 1 : PathView.esc
                opacity: PathView.opa === undefined ? 1 : PathView.opa
                z: PathView.capa === undefined ? 0 : PathView.capa
                onTocar: carrusel.elegir(index)
                onOir: { carrusel.elegir(index); raiz.accion("oir", index) }
            }
        }
        // los puntos: donde esta la elegida
        Row {
            anchors.horizontalCenter: parent.horizontalCenter
            spacing: px(12)
            Repeater {
                model: carrusel.count
                Rectangle {
                    height: px(12); radius: height / 2
                    width: index === carrusel.currentIndex ? px(44) : px(12)
                    color: index === carrusel.currentIndex ? "#3BEE9F" : Qt.rgba(1, 1, 1, 0.25)
                    Behavior on width { NumberAnimation { duration: 220; easing.type: Easing.OutCubic } }
                    Behavior on color { ColorAnimation { duration: 220 } }
                    MouseArea { anchors.fill: parent; anchors.margins: -px(8); cursorShape: Qt.PointingHandCursor
                        onClicked: carrusel.elegir(index) }
                }
            }
        }
        Item { width: 1; height: px(10) }

        // ---------------------------------------------------------------- la intro, en pastillas
        Item {
            width: col.width; height: px(64)
            Seccion { anchors.verticalCenter: parent.verticalCenter; texto: "Intro"; icono: "brillo" }
            // (1.9.1, la persona: «agrega la opción en Tráiler de speed ramp»; eligio «en los videos, pocas, en
            // momentos clave») a la derecha del rotulo: debajo de las pastillas quedaba fuera de la vista
            Row {
                anchors.right: parent.right; anchors.verticalCenter: parent.verticalCenter
                spacing: px(18)
                Image { anchors.verticalCenter: parent.verticalCenter; width: px(34); height: width
                    source: "image://icono/reloj/E2B04F/" + width; sourceSize: Qt.size(width * 4, height * 4) }
                Column {
                    anchors.verticalCenter: parent.verticalCenter
                    Text { text: "Speed ramp"; color: "white"; font.family: raiz.familia; font.pixelSize: px(30)
                        font.weight: Font.DemiBold }
                    Text { text: "Tomas de acción: rápido y cámara lenta en el golpe"; color: "#9DB0B6"
                        font.family: raiz.familia; font.pixelSize: px(22) }
                }
                Interruptor { anchors.verticalCenter: parent.verticalCenter; escala: raiz.escala; si: !!raiz.d.speed_ramp
                    onCambiado: (si) => raiz.accion("speed_ramp", si) }
            }
        }
        Row {
            id: filaIntros
            spacing: px(22)
            readonly property int cuantas: Math.max(4, raiz.introsL.length)      // (1.9.0) con «Zoom» son 5
            readonly property real ancho: (col.width - spacing * (cuantas - 1)) / cuantas
            Repeater {
                model: raiz.introsL
                Pastilla {
                    width: filaIntros.ancho; height: px(176)
                    readonly property string clave: modelData.toLowerCase()
                    titulo: modelData; descripcion: raiz.textosIntro[clave] || ""
                    elegida: raiz.d.intro === index
                    ritmo: raiz.ritmos[clave] || [5, 5, 5, 5, 5, 5, 5, 5]
                    retraso: Math.min(index, 4) * 40
                    onElegir: raiz.accion("intro", index)
                    onVer: raiz.accion("ver_intro", index)
                }
            }
        }
    }

    // la rueda, sobre todo el carrusel (solo la rueda: el arrastre y los clics siguen llegando a las portadas)
    MouseArea {
        x: col.x + carrusel.x; y: col.y + carrusel.y
        width: carrusel.width; height: carrusel.height
        acceptedButtons: Qt.NoButton
        property real _acum: 0
        onWheel: function(ev) {
            _acum += ev.angleDelta.y !== 0 ? ev.angleDelta.y : -ev.angleDelta.x
            if (Math.abs(_acum) < 120) return
            var paso = _acum > 0 ? -1 : 1
            _acum = 0
            carrusel.elegir((carrusel.currentIndex + paso + carrusel.count) % carrusel.count)
        }
    }

    // (26-nov) soltar un video en la pagina = subirlo como plantilla de tráiler
    DropArea {
        anchors.fill: parent
        onDropped: (drop) => { if (drop.hasUrls) { raiz.soltado(drop.urls); drop.accept() } }
    }

    component Seccion: Row {
        property string texto: ""
        property string icono: ""
        spacing: px(18)
        // (1.7.8, auditoria) rotulo de seccion: mas chico que los titulos, en versalitas doradas
        Image { anchors.verticalCenter: parent.verticalCenter; width: px(34); height: width
            source: "image://icono/" + parent.icono + "/E2B04F/" + width; sourceSize: Qt.size(width * 4, height * 4) }
        Text { anchors.verticalCenter: parent.verticalCenter; text: parent.texto; color: "#E2B04F"
            font.family: raiz.familia; font.pixelSize: px(30); font.weight: Font.DemiBold
            font.capitalization: Font.AllUppercase; font.letterSpacing: px(4) }
    }

    // ------------------------------------------------------------------ una portada de disco
    component Portada: Item {
        id: p
        property string nombre: ""
        property int lado: 0              // (1.7.9) -1 a la izquierda del centro, 1 a la derecha
        property bool elegida: false
        signal tocar()
        signal oir()
        readonly property var dato: raiz.info[p.nombre.toLowerCase()] || ["nota", "", "#2BD08C", "#0B4A3B"]
        width: px(400); height: px(500)
        HoverHandler { id: hvP }

        Item {
            id: cuerpo
            anchors.fill: parent
            // (1.7.8) se inclina hacia el raton (perspectiva) y vuelve suave al salir
            property real _ry: hvP.hovered && !_quieto ? (hvP.point.position.x / Math.max(1, width) - 0.5) * -14 : 0
            property real _rx: hvP.hovered && !_quieto ? (hvP.point.position.y / Math.max(1, height) - 0.5) * 10 : 0
            readonly property bool _quieto: typeof quieto !== "undefined" && quieto
            Behavior on _ry { NumberAnimation { duration: 220; easing.type: Easing.OutCubic } }
            Behavior on _rx { NumberAnimation { duration: 220; easing.type: Easing.OutCubic } }
            transform: [
                // (1.8.0) con el id: dentro de Rotation `_ry` a secas no existe (ReferenceError: no se inclinaba nunca)
                Rotation { origin.x: cuerpo.width / 2; origin.y: cuerpo.height / 2; axis { x: 0; y: 1; z: 0 } angle: cuerpo._ry },
                Rotation { origin.x: cuerpo.width / 2; origin.y: cuerpo.height / 2; axis { x: 1; y: 0; z: 0 } angle: cuerpo._rx }
            ]
            y: zona.containsMouse && !p.elegida ? -px(8) : 0
            Behavior on y { NumberAnimation { duration: 180; easing.type: Easing.OutCubic } }
            scale: zona.pressed ? 0.98 : 1
            Behavior on scale { NumberAnimation { duration: zona.pressed ? 90 : 300; easing.type: zona.pressed || (typeof quieto !== "undefined" && quieto) ? Easing.OutQuad : Easing.OutBack; easing.overshoot: 2.2 } }

            // el halo verde de la elegida
            Rectangle { anchors.fill: parent; anchors.margins: -px(14); radius: px(46); color: "transparent"
                border.width: px(14); border.color: "#22C47E"
                opacity: p.elegida ? 0.20 : 0; Behavior on opacity { NumberAnimation { duration: 240; easing.type: Easing.OutCubic } } }

            Rectangle {
                id: tapa
                anchors.fill: parent
                radius: px(32)
                clip: true
                border.width: p.elegida ? px(4) : 1
                border.color: p.elegida ? "#3BEE9F" : Qt.rgba(1, 1, 1, 0.18)
                Behavior on border.color { ColorAnimation { duration: 200 } }
                gradient: Gradient {
                    GradientStop { position: 0.0; color: p.dato[2] }
                    GradientStop { position: 1.0; color: p.dato[3] }
                }
                // el disco de vinilo que asoma: gira despacio solo en la elegida
                Item {
                    x: parent.width * 0.38; y: parent.height * 0.30
                    width: parent.width * 0.95; height: width
                    opacity: 0.22
                    Rectangle { anchors.fill: parent; radius: width / 2; color: "#0A0A0A" }
                    Repeater { model: 4
                        Rectangle { anchors.centerIn: parent; width: parent.width * (0.86 - index * 0.14); height: width
                            radius: width / 2; color: "transparent"; border.width: 1; border.color: Qt.rgba(1, 1, 1, 0.35) } }
                    Rectangle { anchors.centerIn: parent; width: parent.width * 0.30; height: width; radius: width / 2
                        color: p.dato[2] }
                    Rectangle { x: parent.width * 0.5 - width / 2; y: parent.height * 0.18; width: px(10); height: parent.height * 0.12
                        radius: width / 2; color: Qt.rgba(1, 1, 1, 0.6) }
                    // (1.9.12) en reposo se DETIENE donde va (paused) y sigue desde ahi: antes volvia a empezar de un salto
                    RotationAnimation on rotation { running: (p.elegida && p.visible) && (typeof quieto === "undefined" || !quieto); paused: running && !raiz.activa; loops: Animation.Infinite
                        from: 0; to: 360; duration: 14000 }
                }
                // el icono grande del estilo
                Image {
                    x: px(40); y: px(40); width: px(120); height: width
                    source: "image://icono/" + p.dato[0] + "/FFFFFF/" + width
                    sourceSize: Qt.size(width * 4, height * 4)
                    opacity: 0.95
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
                // sombra abajo para que el titulo se lea sobre cualquier color
                Rectangle {
                    anchors.left: parent.left; anchors.right: parent.right; anchors.bottom: parent.bottom
                    height: parent.height * 0.55
                    gradient: Gradient {
                        GradientStop { position: 0.0; color: Qt.rgba(0, 0, 0, 0) }
                        GradientStop { position: 1.0; color: Qt.rgba(0, 0, 0, 0.62) }
                    }
                }
                Text {
                    x: px(40); width: parent.width - px(80)
                    anchors.bottom: desc.top; anchors.bottomMargin: px(6)
                    text: p.nombre; color: "white"; elide: Text.ElideRight
                    horizontalAlignment: p.lado > 0 ? Text.AlignRight : Text.AlignLeft   // (1.7.9) lejos de la del centro
                    font.family: raiz.familia; font.pixelSize: px(52); font.weight: Font.Bold
                }
                Text {
                    id: desc
                    x: px(40); width: parent.width - px(80) - (p.elegida ? px(96) : 0)
                    anchors.bottom: parent.bottom; anchors.bottomMargin: px(40)
                    text: p.dato[1]; color: "#F2F2F2"; elide: Text.ElideRight; wrapMode: Text.WordWrap; maximumLineCount: 2
                    font.family: raiz.familia; font.pixelSize: px(28)
                    opacity: p.elegida ? 1 : 0
                    Behavior on opacity { NumberAnimation { duration: 200; easing.type: Easing.OutCubic } }
                }
            }
            // la palomita de la elegida
            Rectangle {
                x: parent.width - width - px(24); y: px(24)
                width: px(52); height: width; radius: width / 2      // (1.7.9) blanca: verde sobre verde no se veia
                color: "#FFFFFF"; border.width: 0
                scale: p.elegida ? 1 : 0.6; opacity: p.elegida ? 1 : 0
                Behavior on scale { NumberAnimation { duration: 220; easing.type: Easing.OutBack; easing.overshoot: 1.6 } }
                Behavior on opacity { NumberAnimation { duration: 120; easing.type: Easing.OutCubic } }
                Image { anchors.centerIn: parent; width: px(30); height: width
                    source: "image://icono/palomita/04150D/" + width; sourceSize: Qt.size(width * 4, height * 4) }
            }
        }
        MouseArea {
            id: zona
            anchors.fill: parent
            hoverEnabled: true
            cursorShape: Qt.PointingHandCursor
            onClicked: p.tocar()
            onDoubleClicked: p.oir()
        }
        // ▶ oir (solo en la elegida)
        Rectangle {
            id: oirB
            x: parent.width - width - px(28); y: parent.height - height - px(28)
            width: px(80); height: width; radius: width / 2
            color: "transparent"      // (1.7.8) vidrio liquido verde
            Vidrio { anchors.fill: parent; radio: parent.radius; tinte: "#22C47E"; tinteA: 0.85; brillo: "#22C47E"; brilloA: 0.55; filo: 1.0; encima: zonaOir.containsMouse; apretado: zonaOir.pressed }
            visible: opacity > 0
            opacity: p.elegida ? 1 : 0
            Behavior on opacity { NumberAnimation { duration: 200; easing.type: Easing.OutCubic } }
            scale: zonaOir.pressed ? 0.9 : 1
            Behavior on scale { NumberAnimation { duration: zonaOir.pressed ? 90 : 300; easing.type: zonaOir.pressed || (typeof quieto !== "undefined" && quieto) ? Easing.OutQuad : Easing.OutBack; easing.overshoot: 2.2 } }
            Image { anchors.centerIn: parent; anchors.horizontalCenterOffset: px(3); width: px(36); height: width
                source: "image://icono/play/04150D/" + width; sourceSize: Qt.size(width * 4, height * 4) }
            MouseArea { id: zonaOir; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor
                onClicked: p.oir() }
        }
    }

    // ------------------------------------------------------------------ una pastilla de intro
    component Pastilla: Item {
        id: o
        property string titulo: ""
        property string descripcion: ""
        property bool elegida: false
        property int retraso: 0
        property var ritmo: []
        signal elegir()
        signal ver()

        opacity: 0
        Component.onCompleted: aparece.start()
        // (1.8.4, auditoria) escalonadas CADA vez que se entra a la pagina (antes solo al crearse, escondida)
        transform: Translate { id: subeP; y: 0 }
        Connections { target: raiz; function onEntro() {
            var q = typeof quieto !== "undefined" && quieto
            o.opacity = 0; subeP.y = q ? 0 : px(10); aparece.restart() } }
        SequentialAnimation { id: aparece
            PauseAnimation { duration: o.retraso }
            ParallelAnimation {
                NumberAnimation { target: o; property: "opacity"; to: 1; duration: 220; easing.type: Easing.OutCubic }
                NumberAnimation { target: subeP; property: "y"; to: 0; duration: 260; easing.type: Easing.OutQuint } } }

        Rectangle {
            id: caja
            anchors.fill: parent
            radius: px(28)
            scale: zona.pressed ? 0.98 : 1
            Behavior on scale { NumberAnimation { duration: zona.pressed ? 90 : 300; easing.type: zona.pressed || (typeof quieto !== "undefined" && quieto) ? Easing.OutQuad : Easing.OutBack; easing.overshoot: 2.2 } }
            border.width: o.elegida ? px(4) : 1
            border.color: o.elegida ? "#3BEE9F" : (zona.containsMouse ? Qt.rgba(226 / 255, 176 / 255, 79 / 255, 0.6) : Qt.rgba(1, 1, 1, 0.12))
            Behavior on border.color { ColorAnimation { duration: 200 } }
            color: o.elegida ? Qt.rgba(24 / 255, 84 / 255, 66 / 255, 0.92) : Qt.rgba(14 / 255, 34 / 255, 40 / 255, 0.88)
            Behavior on color { ColorAnimation { duration: 200 } }

            // las 8 fotos latiendo a su ritmo (en la elegida o al pasar el raton)
            Row {
                id: fotos
                x: px(30); y: px(30)
                spacing: px(6)
                property int foco: 0
                Repeater {
                    model: 8
                    Rectangle {
                        width: px(20); height: px(36); radius: px(5)
                        color: index === fotos.foco ? (o.elegida ? "#3BEE9F" : "#E2B04F") : Qt.rgba(1, 1, 1, 0.14)
                        scale: index === fotos.foco ? 1.18 : 1
                        Behavior on scale { NumberAnimation { duration: 90; easing.type: Easing.OutCubic } }
                    }
                }
                Timer {
                    running: raiz.activa && o.ritmo.length > 0 && o.visible && (o.elegida || zona.containsMouse)   // (1.8.4) para escondida
                    repeat: true
                    interval: Math.max(60, (o.ritmo[fotos.foco] || 5) * 1000 / 24 * 2)
                    onTriggered: fotos.foco = (fotos.foco + 1) % 8
                }
            }
            Text {
                x: px(30); y: px(80)
                width: parent.width - px(60) - (oirI.opacity > 0 ? px(70) : 0)
                text: o.titulo; color: "white"; elide: Text.ElideRight
                font.family: raiz.familia; font.pixelSize: px(38); font.weight: Font.Bold
            }
            Text {
                x: px(30); y: px(80) + px(44)
                // (24-nov, VISTO: «Ráfaga que se fr…» al pasar el raton) va DEBAJO del boton ▶: no hay que hacerle sitio
                width: parent.width - px(60)
                text: o.descripcion; color: "#9DB0B6"; elide: Text.ElideRight
                font.family: raiz.familia; font.pixelSize: px(24)
            }
        }
        MouseArea {
            id: zona
            anchors.fill: parent
            hoverEnabled: true
            cursorShape: Qt.PointingHandCursor
            onClicked: o.elegir()
            onDoubleClicked: o.ver()
        }
        // ▶ ver la intro
        Rectangle {
            id: oirI
            x: parent.width - width - px(24); y: (parent.height - height) / 2
            width: px(58); height: width; radius: width / 2
            color: "transparent"      // (1.7.8) vidrio liquido
            Vidrio { anchors.fill: parent; radio: parent.radius; tinte: zonaVer.containsMouse ? "#22C47E" : "white"; tinteA: zonaVer.containsMouse ? 0.85 : 0.08; brillo: "#22C47E"; brilloA: zonaVer.containsMouse ? 0.45 : 0; encima: zonaVer.containsMouse; apretado: zonaVer.pressed }
            opacity: zona.containsMouse || zonaVer.containsMouse || o.elegida ? 1 : 0
            Behavior on opacity { NumberAnimation { duration: 200; easing.type: Easing.OutCubic } }
            Behavior on color { ColorAnimation { duration: 150 } }
            scale: zonaVer.pressed ? 0.9 : 1
            Behavior on scale { NumberAnimation { duration: zonaVer.pressed ? 90 : 300; easing.type: zonaVer.pressed || (typeof quieto !== "undefined" && quieto) ? Easing.OutQuad : Easing.OutBack; easing.overshoot: 2.2 } }
            Image { anchors.centerIn: parent; anchors.horizontalCenterOffset: px(2); width: px(26); height: width
                source: "image://icono/play/FFFFFF/" + width; sourceSize: Qt.size(width * 4, height * 4) }
            MouseArea { id: zonaVer; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor
                onClicked: o.ver() }
        }
    }
}
