// (1.7, la persona: «QML / Qt Quick por partes») La barra del Inicio: el nombre | Vertical | Horizontal.
// Python (barra_qml.py) pone nombre, tam y radio, y escucha las señales nombreClic / plantillasClic / trailerClic /
// empezarClic.
// (1.9.32, 1-dic, la persona eligio la propuesta 3 de 10 de la sala de espera, «Fichas con su cuenta»: «elegantes y
// modernas, no tan IA») Una pastilla oscura y plana: a la izquierda el nombre; a la derecha Vertical y Horizontal como
// pastillas de contorno (encendidas: contorno blanco y lo que llevan; apagadas: tenues) y, en la sala de espera,
// «Empezar» blanco mate (conEmpezar). Sin vidrio, sin destellos y sin el foco que seguia al raton.
import QtQuick

Item {
    id: raiz
    property string nombre: "Pon el nombre"
    property string ayudaNombre: ""
    property string familia: "Segoe UI"
    property int tam: 18            // letra (px de piezas.px(36))
    property int radio: 20          // (ya no se usa: la barra es una pastilla entera)
    property int icono: 23
    // (1.8.5, la persona: «puedo seleccionar los dos, plantillas y tráiler») cada uno se ENCIENDE cuando esta elegido
    // y dice que lleva
    property bool plantillasOn: false
    property string plantillasDetalle: ""
    property bool trailerOn: true
    property string trailerDetalle: ""
    property bool conEmpezar: false // (1.9.32) en la sala de espera: «Empezar» dentro de la barra
    property bool activa: true      // (1.9.12) barra_qml la pone: ventana en uso
    signal nombreClic()
    signal plantillasClic()
    signal trailerClic()
    signal empezarClic()

    readonly property bool _quieto: typeof quieto !== "undefined" && quieto
    readonly property int alto: Math.round(height * 0.74)       // las pastillas de dentro
    // (15-dic, «pule más las animaciones y la interfaz») mejoras 1031 (el nombre cruza) y 1034 («Empezar» nace en su sitio)
    readonly property bool _p31: typeof pulido !== "undefined" && !!pulido.m1031
    readonly property bool _p34: typeof pulido !== "undefined" && !!pulido.m1034
    readonly property bool _p1036: typeof pulido !== "undefined" && !!pulido.m1036
    readonly property bool _p2832: typeof pulido !== "undefined" && !!pulido.m2832
    readonly property bool _p3280: typeof pulido !== "undefined" && !!pulido.m3280
    property bool _abierta: false                // (los primeros segundos el Inicio ya tiene su entrada: las cifras no saltan encima)
    Timer { interval: 3500; running: true; onTriggered: raiz._abierta = true }
    property bool contando: false   // (mejora 1035) Python: la sala aún cuenta lo que trae cada carpeta
    readonly property bool _espera: contando && typeof pulido !== "undefined" && !!pulido.m1035
    property int invitarN: 0        // (mejora 1036) barra_qml.invitar() lo sube al entrar al Inicio
    onInvitarNChanged: if (_p1036 && !_quieto && activa && zonaNombre.invita) { invitaL.restart() }

    // entra subiendo y aclarandose
    opacity: 0
    transform: Translate { id: subir; y: 14 }
    Component.onCompleted: entrada.start()
    // (24-dic, mejora 2930) al volver al Inicio, llega con las demás piezas (trailer_xv._llega_inicio): espera ms escondida
    function entrar(espera) {
        if (_quieto) return
        entrada.stop(); raiz.opacity = 0; subir.y = 14; aguarda.duration = espera; entrada.restart()
    }
    SequentialAnimation {
        id: entrada
        PauseAnimation { id: aguarda; duration: 0 }
        ParallelAnimation {
            NumberAnimation { target: raiz; property: "opacity"; to: 1; duration: 240; easing.type: Easing.OutCubic }
            NumberAnimation { target: subir; property: "y"; to: 0; duration: 320; easing.type: Easing.OutQuint }
        }
    }

    Rectangle {
        id: fondo
        anchors.fill: parent
        radius: height / 2
        color: Qt.rgba(16 / 255, 17 / 255, 18 / 255, 0.62)
        border.width: 1; border.color: Qt.rgba(1, 1, 1, 0.09)
    }

    // ---------------------------------------------------------------- el nombre
    Item {
        id: zonaNombre
        anchors.left: parent.left; anchors.right: botones.left; anchors.rightMargin: raiz.tam
        height: parent.height
        readonly property bool invita: raiz.nombre.indexOf("Pon ") === 0
        // (23-dic, mejora 2832) la barra entera con el teclado: Tab pasa por el nombre, Vertical, Horizontal y «Empezar»
        activeFocusOnTab: raiz._p2832
        Keys.onReturnPressed: raiz.nombreClic()
        Keys.onEnterPressed: raiz.nombreClic()
        Keys.onSpacePressed: raiz.nombreClic()
        Anillo { de: zonaNombre; aire: -Math.round(raiz.height * 0.13); grosor: Math.max(2, raiz.tam * 0.12) }
        Rectangle {
            anchors.fill: parent; anchors.margins: Math.round(raiz.height * 0.13); radius: height / 2
            color: "white"; opacity: zN.containsMouse ? 0.05 : 0
            Behavior on opacity { NumberAnimation { duration: 200; easing.type: Easing.OutCubic } }
        }
        Row {
            x: raiz.tam * 1.6; anchors.verticalCenter: parent.verticalCenter
            spacing: raiz.tam * 0.7
            scale: zN.pressed ? 0.97 : 1
            Behavior on scale { NumberAnimation { duration: 140; easing.type: Easing.OutCubic } }
            Image { id: lapiz; anchors.verticalCenter: parent.verticalCenter; width: raiz.icono * 0.8; height: width
                source: "image://icono/lapiz/E2B04F/" + Math.round(width); sourceSize: Qt.size(width * 4, height * 4); smooth: true
                // (15-dic, mejora 1036) con «Pon el nombre», al entrar al Inicio el lápiz gira 8° y vuelve UNA vez (dice
                // «escribe aquí» sin bucles); con «quieto» o con nombre, nada
                transformOrigin: Item.BottomLeft
                SequentialAnimation { id: invitaL
                    NumberAnimation { target: lapiz; property: "rotation"; to: -8; duration: 170; easing.type: Easing.OutCubic }
                    NumberAnimation { target: lapiz; property: "rotation"; to: 0; duration: 420; easing.type: Easing.OutBack; easing.overshoot: 2.4 } }
            }
            Text {
                id: tNombre
                anchors.verticalCenter: parent.verticalCenter
                // (15-dic, mejora 1031) al cambiar el nombre (otro evento soltado o lo escribe la persona) el de antes
                // sube y se apaga (110 ms) y el nuevo entra desde abajo (220 ms); sin la mejora o con «quieto», en seco
                readonly property string base: qsTr(raiz.nombre)
                property string visto: ""
                property bool invitaVisto: false
                Component.onCompleted: { visto = base; invitaVisto = zonaNombre.invita }
                onBaseChanged: {
                    if (!raiz._p31 || visto === "" || raiz._quieto || !raiz.activa) {
                        cruceN.stop(); opacity = 1; subeN.y = 0; visto = base; invitaVisto = zonaNombre.invita
                    } else cruceN.restart()
                }
                transform: Translate { id: subeN; y: 0 }
                SequentialAnimation { id: cruceN
                    ParallelAnimation {
                        NumberAnimation { target: tNombre; property: "opacity"; to: 0; duration: 110; easing.type: Easing.OutQuad }
                        NumberAnimation { target: subeN; property: "y"; to: -Math.round(raiz.tam * 0.3); duration: 110; easing.type: Easing.OutQuad } }
                    ScriptAction { script: { tNombre.visto = tNombre.base; tNombre.invitaVisto = zonaNombre.invita; subeN.y = Math.round(raiz.tam * 0.35) } }
                    ParallelAnimation {
                        NumberAnimation { target: tNombre; property: "opacity"; to: 1; duration: 200; easing.type: Easing.OutCubic }
                        NumberAnimation { target: subeN; property: "y"; to: 0; duration: 240; easing.type: Easing.OutQuint } }
                }
                readonly property bool _invita: raiz._p31 ? invitaVisto : zonaNombre.invita
                text: raiz._p31 ? visto : base
                color: _invita ? "#8E9A9E" : "#F1F5F6"
                font.family: raiz.familia; font.pixelSize: raiz.tam
                font.weight: _invita ? Font.Normal : Font.DemiBold
                elide: Text.ElideRight
                width: Math.min(implicitWidth, zonaNombre.width - raiz.tam * 4)
            }
        }
        MouseArea { id: zN; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: raiz.nombreClic() }
    }

    // ---------------------------------------------------------------- Vertical, Horizontal y Empezar
    // (15-dic, mejora 2204, revisar_qml: «Behavior on width en un Item dentro de Row», vigente 17 de animaciones) el
    // hueco de «Empezar» ya no va DENTRO de la fila: al abrirse, la fila se re-acomodaba en cada cuadro (y pedía otro
    // cuadro más). Ahora va aparte, pegado a la derecha, y la fila entera se corre con su margen: se ve igual
    readonly property bool _p2204: typeof pulido !== "undefined" && !!pulido.m2204
    readonly property int _margenDer: Math.round((raiz.height - raiz.alto) / 2)
    Row {
        id: botones
        anchors.right: parent.right
        anchors.rightMargin: raiz._margenDer + (raiz._p2204 && hueco.visible ? hueco.width + spacing : 0)
        anchors.verticalCenter: parent.verticalCenter
        spacing: Math.round(raiz.tam * 0.45)
        Pastilla {
            texto: "Vertical"; iconoNombre: "claqueta"
            encendida: raiz.plantillasOn; detalle: raiz.plantillasDetalle
            onClic: raiz.plantillasClic()
        }
        Pastilla {
            texto: "Horizontal"; iconoNombre: "play"
            encendida: raiz.trailerOn; detalle: raiz.trailerDetalle
            onClic: raiz.trailerClic()
        }
    }
        // «Empezar»: entra abriendose a lo ancho (y se va cerrandose) cuando hay sala de espera. Sin la mejora 2204 va
        // dentro de la fila, como antes (parent: botones)
        Item {
            id: hueco
            parent: raiz._p2204 ? raiz : botones
            anchors.right: raiz._p2204 ? raiz.right : undefined
            anchors.rightMargin: raiz._margenDer
            anchors.verticalCenter: raiz._p2204 ? raiz.verticalCenter : undefined
            height: raiz.alto
            width: raiz.conEmpezar ? empezar.implicitWidth : 0
            visible: width > 1
            // (15-dic, mejora 1034) antes el botón entero se asomaba recortado por un borde recto (el «clip» del hueco
            // le cortaba la punta redonda) y el texto pasaba de lado. Ahora es una píldora que CRECE desde su sitio (la
            // punta derecha quieta, las dos puntas redondas siempre), el texto se enciende cuando ya cabe y, ya abierta,
            // da UN latido suave para que se vea. Sin la mejora, como antes; con «quieto», sin latido
            clip: !raiz._p34
            Behavior on width { NumberAnimation { duration: raiz._quieto ? 0 : (raiz._p34 ? 360 : 320); easing.type: Easing.OutCubic } }
            Connections {
                target: raiz
                function onConEmpezarChanged() {
                    if (raiz.conEmpezar && raiz._p34 && !raiz._quieto && raiz.activa) { latidoE.restart(); if (raiz._p3280) filoE.da(420) }
                    else { latidoE.stop(); empezar.latidoS = 1 }
                }
            }
            SequentialAnimation { id: latidoE
                PauseAnimation { duration: 520 }
                NumberAnimation { target: empezar; property: "latidoS"; to: 1.05; duration: 220; easing.type: Easing.InOutQuad }
                NumberAnimation { target: empezar; property: "latidoS"; to: 1; duration: 420; easing.type: Easing.OutBack; easing.overshoot: 1.6 } }
            // (29-dic, mejora 3280) listo para empezar: una luz le da la vuelta al abrirse y, mientras espera, otra cada 7 s
            Filo { id: filoE; anchors.fill: empezar; radio: height / 2; vivo: raiz.activa && raiz.conEmpezar; aire: Math.max(4, raiz._margenDer + 2); linea: Math.max(2, raiz.tam * 0.12); dura: 900
                scale: empezar.scale * empezar.latidoS; visible: raiz._p3280 }
            Timer { interval: 7000; repeat: true; running: raiz._p3280 && raiz.conEmpezar && raiz.activa && !raiz._quieto && !raiz._espera; onTriggered: filoE.da() }
            Rectangle {
                id: empezar
                implicitWidth: filaE.implicitWidth + raiz.tam * 2.6
                activeFocusOnTab: raiz._p2832 && raiz.conEmpezar
                Keys.onReturnPressed: if (!raiz._espera) raiz.empezarClic()
                Keys.onEnterPressed: if (!raiz._espera) raiz.empezarClic()
                Keys.onSpacePressed: if (!raiz._espera) raiz.empezarClic()
                Anillo { de: empezar; aire: -Math.max(3, raiz.tam * 0.24); grosor: Math.max(2, raiz.tam * 0.12); color2: "#0B0D0E" }
                property real latidoS: 1
                anchors.right: raiz._p34 ? parent.right : undefined
                width: raiz._p34 ? hueco.width : implicitWidth; height: parent.height; radius: height / 2
                color: zE.containsMouse ? "#FFFFFF" : "#F4F5F5"
                opacity: raiz._p34 ? Math.min(1, hueco.width / Math.max(1, height)) : (raiz.conEmpezar ? 1 : 0)
                Behavior on opacity { enabled: !raiz._p34; NumberAnimation { duration: 240; easing.type: Easing.OutCubic } }
                scale: zE.pressed ? 0.96 : 1
                Behavior on scale { NumberAnimation { duration: zE.pressed ? 90 : 260; easing.type: Easing.OutBack; easing.overshoot: 2.0 } }
                transform: Scale { origin.x: empezar.width / 2; origin.y: empezar.height / 2; xScale: empezar.latidoS; yScale: empezar.latidoS }
                Row {
                    id: filaE
                    // (mejora 1034) el texto queda en su sitio final (a la derecha) y se enciende al caber
                    anchors.centerIn: raiz._p34 ? undefined : parent
                    anchors.right: raiz._p34 ? parent.right : undefined
                    anchors.rightMargin: Math.round(raiz.tam * 1.3)
                    anchors.verticalCenter: raiz._p34 ? parent.verticalCenter : undefined
                    opacity: raiz._p34 ? Math.max(0, Math.min(1, (hueco.width - filaE.implicitWidth - raiz.tam * 1.3) / Math.max(1, raiz.tam * 1.3))) : 1
                    spacing: raiz.tam * 0.55
                    Item { anchors.verticalCenter: parent.verticalCenter; width: raiz.icono * 0.62; height: width
                        Image { anchors.fill: parent; visible: !raiz._espera
                            source: "image://icono/play/0B0D0E/" + Math.round(width); sourceSize: Qt.size(width * 4, height * 4); smooth: true }
                        // (15-dic, mejora 1035) mientras la sala cuenta lo que trae cada carpeta: un arco que gira en el
                        // sitio del play (y el clic no arma). Gira solo a la vista; con «quieto», quieto
                        Canvas { id: arcoE; anchors.fill: parent; visible: raiz._espera
                            onPaint: { var c = getContext("2d"); c.reset(); c.lineWidth = Math.max(1.5, width * 0.14)
                                c.lineCap = "round"; c.strokeStyle = "#0B0D0E"; c.beginPath()
                                c.arc(width / 2, height / 2, width * 0.36, -Math.PI / 2, Math.PI); c.stroke() }
                            onWidthChanged: requestPaint()
                            RotationAnimator on rotation { from: 0; to: 360; duration: 900; loops: Animation.Infinite
                                running: raiz._espera && raiz.activa && !raiz._quieto && hueco.visible } }
                    }
                    Text { anchors.verticalCenter: parent.verticalCenter; text: qsTr("Empezar"); color: "#0B0D0E"
                        font.family: raiz.familia; font.pixelSize: Math.round(raiz.tam * 1.02); font.weight: Font.DemiBold }
                }
                MouseArea { id: zE; anchors.fill: parent; hoverEnabled: true
                    cursorShape: raiz._espera ? Qt.BusyCursor : Qt.PointingHandCursor
                    onClicked: if (!raiz._espera) raiz.empezarClic() }
            }
        }

    // ------------------------------------------------------------------ una pastilla de formato (encendida o no)
    component Pastilla: Rectangle {
        id: p
        property string texto: ""
        property string iconoNombre: ""
        property string detalle: ""
        property bool encendida: false
        // los minutos de cada video (o cuántas plantillas); con otras palabras en medio (el nombre de una plantilla), el texto
        readonly property var cifras: /^[\d:.,\s]*$/.test(detalle.replace(/\b(min|y|elegidas?|solo|vertical|only|and|chosen)\b|·/gi, "")) ? (detalle.match(/\d+(:\d\d)?/g) || []) : []
        signal clic()
        activeFocusOnTab: raiz._p2832
        Keys.onReturnPressed: p.clic()
        Keys.onEnterPressed: p.clic()
        Keys.onSpacePressed: p.clic()
        Anillo { de: p; aire: -Math.max(3, raiz.tam * 0.24); grosor: Math.max(2, raiz.tam * 0.12) }
        height: raiz.alto
        width: fila.implicitWidth + raiz.tam * 2.2
        radius: height / 2
        color: zona.containsMouse ? Qt.rgba(1, 1, 1, 0.07) : (p.encendida ? Qt.rgba(1, 1, 1, 0.04) : "transparent")
        Behavior on color { ColorAnimation { duration: 200 } }
        border.width: 1
        border.color: p.encendida ? Qt.rgba(1, 1, 1, 0.62) : Qt.rgba(1, 1, 1, zona.containsMouse ? 0.22 : 0.10)
        Behavior on border.color { ColorAnimation { duration: 220 } }
        scale: zona.pressed ? 0.96 : 1
        Behavior on scale { NumberAnimation { duration: zona.pressed ? 90 : 260; easing.type: Easing.OutBack; easing.overshoot: 2.0 } }
        Row {
            id: fila
            anchors.centerIn: parent; spacing: raiz.tam * 0.55
            Image { anchors.verticalCenter: parent.verticalCenter; width: raiz.icono * 0.62; height: width
                opacity: p.encendida ? 1 : 0.55
                source: "image://icono/" + p.iconoNombre + "/F1F5F6/" + Math.round(width); sourceSize: Qt.size(width * 4, height * 4); smooth: true }
            Text { anchors.verticalCenter: parent.verticalCenter; text: p.texto
                color: p.encendida ? "#FFFFFF" : "#8E9A9E"
                Behavior on color { ColorAnimation { duration: 200 } }
                font.family: raiz.familia; font.pixelSize: Math.round(raiz.tam * 0.92); font.weight: p.encendida ? Font.DemiBold : Font.Normal }
            Text { anchors.verticalCenter: parent.verticalCenter; visible: p.encendida && p.detalle !== "" && p.cifras.length === 0; text: qsTr(p.detalle)
                color: "#9DA9AD"; font.family: raiz.familia; font.pixelSize: Math.round(raiz.tam * 0.66) }
            // (24-dic, la persona: «menos texto») lo que sale, en fichas: «1 3 15 30» y no «1 min, 3 min, 15 min y 30 min»
            Row {
                anchors.verticalCenter: parent.verticalCenter; spacing: Math.round(raiz.tam * 0.26)
                visible: p.encendida && p.cifras.length > 0
                Repeater {
                    model: p.cifras
                    Rectangle {
                        height: Math.round(raiz.tam * 1.18); width: Math.max(height, cf.implicitWidth + raiz.tam * 0.56); radius: height / 2
                        color: Qt.rgba(1, 1, 1, 0.11)
                        // (29-dic, mejora 3280) al cambiar lo que va a salir, las cifras nacen una tras otra
                        Component.onCompleted: if (raiz._p3280 && raiz._abierta && raiz.activa && !raiz._quieto) { scale = 0; nace.start() }
                        SequentialAnimation on scale { id: nace; running: false
                            PauseAnimation { duration: 40 + 60 * index }
                            NumberAnimation { from: 0; to: 1; duration: 320; easing.type: Easing.OutBack; easing.overshoot: 2.4 } }
                        Text { id: cf; anchors.centerIn: parent; text: modelData; color: "#D5DDDF"; font.features: ({ "tnum": 1 })
                            font.family: raiz.familia; font.pixelSize: Math.round(raiz.tam * 0.68); font.weight: Font.DemiBold }
                    }
                }
            }
        }
        MouseArea { id: zona; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: p.clic() }
        Pista { texto: p.encendida && p.cifras.length > 0 ? p.detalle : ""; letra: raiz.familia; tam: Math.round(raiz.tam * 0.78) }
    }
}
