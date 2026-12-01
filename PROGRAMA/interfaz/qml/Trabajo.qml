// (1.7, la persona: «QML por partes: pantalla de trabajo») Mientras trabaja. (1-dic, 1.9.28, la persona: «mejora la
// animación de los armados: que sea toda la página de ese armado con animaciones y procesos») LA PAGINA ENTERA:
//   arriba   el orbe con el avance total, lo que hace ahora, «Lleva 2:31 · Listo a las 16:40 · 8,8 GB» y «Cancelar»
//   centro   el ESCENARIO del paso que corre, animado: analizar (las tomas pasan bajo un escaner), la IA (un visor que
//            salta de toma en toma y una onda de sonido), armar (una linea de tiempo que se llena de clips con los
//            colores de cada momento), renderizar (la pelicula pasa por la lente y cuenta el %), masterizar (medidores
//            hasta -14 LUFS), revisar (hoja de contactos que se va palomeando) y el final (palomita con ondas)
//   abajo    la fila de pasos y cada version en su tarjeta (con muchas, mas columnas: nunca se sale de la pagina)
// Python (barra_qml.TrabajoQML) pone `pasos`, `versiones`, `eta`, `cancelarTexto`, `cancelarActivo`, `ahora`, `inicio`,
// `progreso`, `fotos` (miniaturas reales del material), `final` y `finalTexto`; escucha `cancelarClic`. Todo se mueve
// por tiempo en la tarjeta grafica y solo lo que se ve (cada escena corre mientras es la de su paso).
import QtQuick
import QtQuick.Shapes

Item {
    id: raiz
    property real escala: 0.6
    property string familia: "Segoe UI"
    property var pasos: []            // [{clave, nombre, estado, detalle, tiempo, pct, desde}]
    property var versiones: []        // [{etq, estado, texto, pct, detalle}]
    property string eta: ""
    property string cancelarTexto: "Cancelar"
    property bool cancelarActivo: true
    property string ahora: ""
    property double inicio: 0
    property double ahoraMs: Date.now()
    property real progreso: 0         // 0-1, el avance de todo
    property var fotos: []            // ["file:///…jpg"] miniaturas del material (si no hay, tarjetas de color)
    property string final: ""         // "" trabajando · "ok" · "aviso" · "error"
    property string finalTexto: ""
    signal cancelarClic()
    function px(v) { return Math.round(v * escala) }
    readonly property bool quieto_: typeof quieto !== "undefined" && quieto
    readonly property bool vivo: raiz.visible && !quieto_
    function reloj(ms) {
        var s = Math.max(0, Math.floor(ms / 1000)), h = Math.floor(s / 3600), m = Math.floor((s % 3600) / 60), x = s % 60
        return (h > 0 ? h + ":" + (m < 10 ? "0" : "") + m : "" + m) + ":" + (x < 10 ? "0" : "") + x
    }
    Timer {
        interval: 1000; repeat: true; triggeredOnStart: true
        running: raiz.inicio > 0 && raiz.visible
        onTriggered: raiz.ahoraMs = Date.now()
    }

    // (1.7.8) las filas se ACTUALIZAN en su sitio (ListModel.set): con la lista directa todo se rehacia y nada se animaba
    ListModel { id: mPasos }
    ListModel { id: mVers }
    function _norm(o, campos) { var r = {}; for (var k in campos) r[k] = (o && o[k] !== undefined && o[k] !== null) ? o[k] : campos[k]; return r }
    function _sync(m, l, campos) {
        l = l || []
        if (m.count !== l.length) { m.clear(); for (var i = 0; i < l.length; i++) m.append(_norm(l[i], campos)) }
        else for (var j = 0; j < l.length; j++) m.set(j, _norm(l[j], campos))
    }
    onPasosChanged: _sync(mPasos, pasos, { "clave": "", "nombre": "", "estado": "pendiente", "detalle": "",
                                           "tiempo": "", "pct": -1.0, "desde": 0.0 })
    onVersionesChanged: _sync(mVers, versiones, { "etq": "", "estado": "cola", "texto": "", "pct": 0.0, "detalle": "" })

    readonly property color oro: "#E2B04F"
    readonly property color verde: "#22C47E"
    readonly property color verdeVivo: "#3BEE9F"
    readonly property color tenue: "#9DB0B6"
    // los colores de cada momento (como el media pool): maquillaje morado, iglesia verde, fiesta rosa
    readonly property var momentos: ["#9B7BF2", "#2FBF71", "#E46FA8", "#E2B04F"]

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
    readonly property var titulos: ({ "analizar": "Mirando tu material", "ia": "La IA revisa cada toma",
                                      "armar": "Armando en DaVinci", "render": "Renderizando tus videos",
                                      "master": "Masterizando el audio", "revisar": "Revisión final" })
    readonly property string tituloAhora: final === "ok" ? "¡Tus videos están listos!"
                                          : final === "aviso" ? "Listo, revisa los videos"
                                          : final === "error" ? (finalTexto || "Se detuvo")
                                          : (titulos[escena] || "Trabajando")
    function nombreVersion(etq) {
        etq = etq || ""
        if (/\dmin$/.test(etq)) return etq.replace("min", " min").replace("VERTICAL", "Vertical")
        return etq.charAt(0) + etq.slice(1).toLowerCase()
    }

    implicitHeight: px(1180)          // lo minimo con que se ve bien; Python la estira a toda la pagina

    // al empezar a trabajar todo aparece subiendo, por partes (Python llama entrar())
    function entrar() {
        raiz.opacity = 0; baja.y = quieto_ ? 0 : px(18)
        cabeza.opacity = 0; centro.opacity = 0; abajo.opacity = 0
        entra.restart()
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

    // un reloj comun para las escenas: 0 -> 1 cada 6 s (cada escena lo usa a su ritmo)
    property real t: 0
    NumberAnimation on t { running: raiz.vivo; loops: Animation.Infinite; from: 0; to: 1; duration: 6000 }

    // ================================================================== CABEZA: orbe, titulo, ahora, reloj, cancelar
    Item {
        id: cabeza
        width: parent.width
        height: px(250)

        // ---- el orbe con el avance de todo
        Item {
            id: orbe
            width: px(240); height: width
            anchors.verticalCenter: parent.verticalCenter
            x: px(6)
            property real visto: raiz.final === "ok" || raiz.final === "aviso" ? 1 : raiz.progreso
            Behavior on visto { NumberAnimation { duration: 900; easing.type: Easing.OutCubic } }
            readonly property color tono: raiz.final === "error" ? "#E5534B" : visto >= 0.999 ? raiz.verdeVivo : raiz.oro

            // el resplandor de dentro (late)
            Rectangle {
                anchors.centerIn: parent
                width: parent.width * 0.74; height: width; radius: width / 2
                gradient: Gradient {
                    GradientStop { position: 0; color: Qt.rgba(34 / 255, 196 / 255, 126 / 255, 0.30) }
                    GradientStop { position: 1; color: Qt.rgba(8 / 255, 30 / 255, 26 / 255, 0.85) }
                }
                border.width: 1; border.color: Qt.rgba(1, 1, 1, 0.10)
                property real pulso: 1
                scale: pulso
                SequentialAnimation on pulso {
                    running: raiz.vivo && raiz.final === ""; loops: Animation.Infinite
                    NumberAnimation { to: 1.04; duration: 1100; easing.type: Easing.InOutSine }
                    NumberAnimation { to: 0.98; duration: 1100; easing.type: Easing.InOutSine }
                }
            }
            // la pista y el arco del avance
            Shape {
                anchors.fill: parent
                ShapePath {
                    strokeColor: Qt.rgba(150 / 255, 165 / 255, 175 / 255, 0.22); strokeWidth: raiz.px(12)
                    fillColor: "transparent"; capStyle: ShapePath.RoundCap
                    PathAngleArc { centerX: orbe.width / 2; centerY: orbe.height / 2
                        radiusX: orbe.width / 2 - raiz.px(14); radiusY: radiusX; startAngle: 0; sweepAngle: 360 }
                }
                ShapePath {
                    strokeColor: orbe.tono; strokeWidth: raiz.px(12)
                    fillColor: "transparent"; capStyle: ShapePath.RoundCap
                    PathAngleArc { centerX: orbe.width / 2; centerY: orbe.height / 2
                        radiusX: orbe.width / 2 - raiz.px(14); radiusY: radiusX
                        startAngle: -90; sweepAngle: 360 * Math.max(0.004, Math.min(1, orbe.visto)) }
                }
            }
            // la chispa en la punta del arco
            Rectangle {
                readonly property real ang: (-90 + 360 * Math.max(0.004, Math.min(1, orbe.visto))) * Math.PI / 180
                readonly property real rr: orbe.width / 2 - raiz.px(14)
                width: raiz.px(22); height: width; radius: width / 2
                x: orbe.width / 2 + rr * Math.cos(ang) - width / 2
                y: orbe.height / 2 + rr * Math.sin(ang) - height / 2
                color: "#FFF4D6"
                visible: raiz.final === ""
                opacity: 0.85 + 0.15 * Math.sin(raiz.t * Math.PI * 12)
            }
            // los puntos de fuera giran despacio
            Item {
                anchors.fill: parent
                RotationAnimation on rotation { running: raiz.vivo && raiz.final === ""; loops: Animation.Infinite
                    from: 0; to: 360; duration: 24000 }
                Repeater {
                    model: 24
                    Rectangle {
                        readonly property real a: index / 24 * 2 * Math.PI
                        width: raiz.px(index % 6 === 0 ? 7 : 4); height: width; radius: width / 2
                        x: orbe.width / 2 + (orbe.width / 2 - raiz.px(2)) * Math.cos(a) - width / 2
                        y: orbe.height / 2 + (orbe.height / 2 - raiz.px(2)) * Math.sin(a) - height / 2
                        color: index % 6 === 0 ? raiz.oro : Qt.rgba(1, 1, 1, 0.28)
                    }
                }
            }
            Text {
                anchors.centerIn: parent
                anchors.verticalCenterOffset: -raiz.px(6)
                text: Math.round(Math.min(1, orbe.visto) * 100) + "%"
                color: "#F7FAFA"
                font.family: raiz.familia; font.pixelSize: raiz.px(64); font.weight: Font.Bold
            }
            Text {
                anchors.horizontalCenter: parent.horizontalCenter
                y: parent.height / 2 + raiz.px(34)
                text: raiz.final === "" ? "de todo" : raiz.final === "error" ? "detenido" : "terminado"
                color: raiz.tenue; font.family: raiz.familia; font.pixelSize: raiz.px(24)
            }
        }

        // ---- el titulo del paso, lo que hace ahora y el reloj
        Column {
            id: textos
            x: orbe.x + orbe.width + px(54)
            width: cabeza.width - x - botonCancelar.width - px(40)
            anchors.verticalCenter: parent.verticalCenter
            spacing: px(14)
            Text {
                id: titulo
                width: parent.width; elide: Text.ElideRight
                text: raiz.tituloAhora
                color: raiz.final === "error" ? "#FF8A80" : raiz.final !== "" ? "#4ADE9A" : "#F7FAFA"
                font.family: raiz.familia; font.pixelSize: px(66); font.weight: Font.Bold
                onTextChanged: if (!raiz.quieto_) cambiaTitulo.restart()
                transform: Translate { id: tituloY; y: 0 }
                ParallelAnimation {
                    id: cambiaTitulo
                    NumberAnimation { target: titulo; property: "opacity"; from: 0; to: 1; duration: 320; easing.type: Easing.OutCubic }
                    NumberAnimation { target: tituloY; property: "y"; from: raiz.px(16); to: 0; duration: 380; easing.type: Easing.OutQuint }
                }
            }
            Row {
                spacing: px(16)
                opacity: raiz.ahora && raiz.final === "" ? 1 : 0
                Behavior on opacity { NumberAnimation { duration: 250; easing.type: Easing.OutCubic } }
                Rectangle {
                    id: latido
                    anchors.verticalCenter: parent.verticalCenter
                    width: px(14); height: width; radius: width / 2
                    color: raiz.oro
                    SequentialAnimation on opacity {
                        running: raiz.vivo && raiz.inicio > 0; loops: Animation.Infinite
                        NumberAnimation { to: 0.25; duration: 700; easing.type: Easing.InOutSine }
                        NumberAnimation { to: 1.0; duration: 700; easing.type: Easing.InOutSine }
                    }
                }
                Text {
                    width: Math.min(implicitWidth, textos.width - px(40)); elide: Text.ElideRight
                    text: raiz.ahora
                    color: "#DDE6E8"; font.family: raiz.familia; font.pixelSize: px(32)
                    onTextChanged: if (!raiz.quieto_) entraAhora.restart()
                    NumberAnimation on opacity { id: entraAhora; running: false; from: 0.3; to: 1; duration: 260
                                                 easing.type: Easing.OutCubic }
                }
            }
            Row {
                spacing: px(16)
                Image {
                    anchors.verticalCenter: parent.verticalCenter
                    width: px(40); height: width
                    source: "image://icono/reloj/E2B04F/" + width
                    sourceSize: Qt.size(width * 4, height * 4)
                }
                Text {
                    anchors.verticalCenter: parent.verticalCenter
                    width: Math.min(implicitWidth, textos.width - px(60)); elide: Text.ElideRight
                    // «Lleva 12:34 · Listo a las 21:05 · 8,8 GB»: el reloj cuenta cada segundo
                    text: (raiz.inicio > 0 ? "Lleva <b>" + raiz.reloj(raiz.ahoraMs - raiz.inicio) + "</b>"
                           + (raiz.eta ? "  ·  " : "") : "") + raiz.eta
                    textFormat: Text.RichText
                    color: "#F1F5F6"; font.family: raiz.familia; font.pixelSize: px(32)
                }
            }
        }

        // ---- «Cancelar»
        Rectangle {
            id: botonCancelar
            anchors.right: parent.right; anchors.rightMargin: px(6)
            anchors.verticalCenter: parent.verticalCenter
            width: textoCancelar.implicitWidth + px(80); height: px(84)
            radius: height / 2
            color: "transparent"
            visible: raiz.final === "" || raiz.cancelarActivo
            Vidrio { anchors.fill: parent; radio: parent.radius; tinteA: 0.07; encima: zonaC.containsMouse && raiz.cancelarActivo; apretado: zonaC.pressed }
            opacity: raiz.cancelarActivo ? 1 : 0.55
            scale: zonaC.pressed ? 0.96 : 1
            Behavior on scale { NumberAnimation { duration: zonaC.pressed ? 90 : 300; easing.type: zonaC.pressed || raiz.quieto_ ? Easing.OutQuad : Easing.OutBack; easing.overshoot: 2.2 } }
            Text { id: textoCancelar; anchors.centerIn: parent; text: raiz.cancelarTexto
                color: "#F1F5F6"; font.family: raiz.familia; font.pixelSize: px(32); font.weight: Font.DemiBold }
            MouseArea { id: zonaC; anchors.fill: parent; hoverEnabled: true
                enabled: raiz.cancelarActivo; cursorShape: Qt.PointingHandCursor
                onClicked: raiz.cancelarClic() }
        }
    }

    // ================================================================== ABAJO: los pasos y las versiones
    Item {
        id: abajo
        width: parent.width
        anchors.bottom: parent.bottom
        height: filaPasos.height + px(24) + rejilla.height

        // ---- la fila de pasos (compacta)
        Item {
            id: filaPasos
            width: parent.width
            height: px(176)
            readonly property int n: raiz.pasos.length
            readonly property real margen: px(90)
            readonly property real r: px(23)
            function xDe(i) { return margen + (width - 2 * margen) * i / Math.max(1, n - 1) }
            Repeater {
                model: Math.max(0, filaPasos.n - 1)
                Item {
                    readonly property string a: raiz.pasos[index].estado
                    readonly property string b: raiz.pasos[index + 1].estado
                    x: filaPasos.xDe(index) + filaPasos.r
                    y: filaPasos.r + px(4) - height / 2
                    width: filaPasos.xDe(index + 1) - filaPasos.xDe(index) - 2 * filaPasos.r
                    height: px(4)
                    Rectangle {
                        anchors.fill: parent; radius: height / 2
                        color: a === "hecho" ? raiz.verde : Qt.rgba(150 / 255, 165 / 255, 175 / 255, 0.43)
                        gradient: (a === "hecho" && b === "activo") ? haciaOro : null
                        Behavior on color { ColorAnimation { duration: 400 } }
                    }
                    Gradient { id: haciaOro; orientation: Gradient.Horizontal
                        GradientStop { position: 0; color: raiz.verde }
                        GradientStop { position: 1; color: raiz.oro } }
                    Rectangle {               // una luz corre por la linea hacia el paso activo (por fraccion del tramo)
                        visible: a === "hecho" && b === "activo"
                        width: px(30); height: width; radius: width / 2
                        y: (parent.height - height) / 2
                        gradient: Gradient { orientation: Gradient.Horizontal
                            GradientStop { position: 0; color: Qt.rgba(1, 0.95, 0.8, 0) }
                            GradientStop { position: 0.5; color: Qt.rgba(1, 0.95, 0.8, 0.95) }
                            GradientStop { position: 1; color: Qt.rgba(1, 0.95, 0.8, 0) } }
                        property real f: 0
                        x: -px(15) + f * parent.width
                        NumberAnimation on f { running: parent.visible && raiz.vivo; loops: Animation.Infinite
                            from: 0; to: 1; duration: 1400; easing.type: Easing.InOutSine }
                    }
                }
            }
            Repeater {
                model: mPasos
                Item {
                    id: paso
                    readonly property string e: model.estado
                    x: filaPasos.xDe(index) - width / 2
                    width: px(220); height: filaPasos.height
                    Rectangle {
                        id: halo
                        width: filaPasos.r * 3.4; height: width; radius: width / 2
                        x: (paso.width - width) / 2; y: filaPasos.r + px(4) - height / 2
                        color: paso.e === "activo" ? raiz.oro : paso.e === "hecho" ? raiz.verde : "transparent"
                        Behavior on color { ColorAnimation { duration: 300; easing.type: Easing.OutCubic } }
                        opacity: paso.e === "activo" ? 0.22 : paso.e === "hecho" ? 0.14 : 0
                        Behavior on opacity { NumberAnimation { duration: 300; easing.type: Easing.OutCubic } }
                        property real pulso: 1
                        scale: paso.e === "activo" && !raiz.quieto_ ? pulso : 1
                        Behavior on scale { enabled: paso.e !== "activo"; NumberAnimation { duration: 240; easing.type: Easing.OutCubic } }
                        SequentialAnimation on pulso {
                            running: paso.e === "activo" && raiz.vivo; loops: Animation.Infinite
                            NumberAnimation { to: 1.15; duration: 780; easing.type: Easing.InOutSine }
                            NumberAnimation { to: 0.92; duration: 780; easing.type: Easing.InOutSine }
                        }
                    }
                    Rectangle {
                        id: onda
                        width: filaPasos.r * 2; height: width; radius: width / 2
                        x: (paso.width - width) / 2; y: filaPasos.r + px(4) - height / 2
                        color: "transparent"; border.color: "#36F0A0"; border.width: px(4)
                        opacity: 0
                        ParallelAnimation {
                            id: ondaAnim
                            NumberAnimation { target: onda; property: "scale"; from: 1; to: 2.3; duration: 700; easing.type: Easing.OutCubic }
                            NumberAnimation { target: onda; property: "opacity"; from: 0.85; to: 0; duration: 700; easing.type: Easing.OutQuad }
                        }
                    }
                    onEChanged: if (e === "hecho" && !raiz.quieto_) { ondaAnim.restart(); pop.restart() }
                    Rectangle {
                        id: circulo
                        width: filaPasos.r * 2; height: width; radius: width / 2
                        x: (paso.width - width) / 2; y: px(4)
                        color: paso.e === "hecho" ? raiz.verde : paso.e === "activo" ? "#1C180C"
                             : paso.e === "error" ? "#3A1414" : "transparent"
                        border.width: paso.e === "hecho" ? 0 : px(4)
                        border.color: paso.e === "activo" ? (model.pct >= 0 ? Qt.rgba(0.886, 0.69, 0.31, 0.34) : raiz.oro)
                                    : paso.e === "error" ? "#E5534B"
                                    : Qt.rgba(150 / 255, 165 / 255, 175 / 255, paso.e === "saltado" ? 0.25 : 0.55)
                        Behavior on color { ColorAnimation { duration: 300 } }
                        SequentialAnimation on scale {
                            id: pop; running: false
                            NumberAnimation { to: 1.25; duration: 160; easing.type: Easing.OutQuad }
                            NumberAnimation { to: 1.0; duration: 260; easing.type: Easing.OutBack; easing.overshoot: 1.6 }
                        }
                        Image {
                            anchors.centerIn: parent
                            visible: paso.e === "hecho"
                            width: parent.width * 0.62; height: width
                            source: "image://icono/check/FFFFFF/" + Math.round(width)
                            sourceSize: Qt.size(width * 4, height * 4)
                        }
                        Text {
                            anchors.centerIn: parent
                            visible: paso.e === "error"
                            text: "!"; color: "#FF8A80"; font.family: raiz.familia; font.pixelSize: px(30); font.bold: true
                        }
                    }
                    Shape {                   // el arco que gira alrededor del activo
                        opacity: paso.e === "activo" ? 1 : 0
                        Behavior on opacity { NumberAnimation { duration: 200; easing.type: Easing.OutCubic } }
                        visible: opacity > 0.01
                        width: filaPasos.r * 2.8; height: width
                        x: (paso.width - width) / 2; y: filaPasos.r + px(4) - height / 2
                        RotationAnimation on rotation { running: paso.e === "activo" && raiz.vivo; loops: Animation.Infinite; from: 0; to: 360; duration: 1600 }
                        ShapePath {
                            strokeColor: Qt.rgba(1, 0.92, 0.7, 0.9); strokeWidth: px(3); fillColor: "transparent"
                            capStyle: ShapePath.RoundCap
                            PathAngleArc { centerX: filaPasos.r * 1.4; centerY: filaPasos.r * 1.4
                                radiusX: filaPasos.r * 1.36; radiusY: filaPasos.r * 1.36; startAngle: 0; sweepAngle: 80 }
                        }
                    }
                    Shape {                   // el avance del paso que corre: un aro que se llena (si hay cuenta)
                        id: aro
                        readonly property real meta: paso.e === "activo" && model.pct >= 0 ? model.pct : 0
                        property real visto: meta
                        Behavior on visto { NumberAnimation { duration: 700; easing.type: Easing.OutCubic } }
                        opacity: paso.e === "activo" && model.pct >= 0 ? 1 : 0
                        Behavior on opacity { NumberAnimation { duration: 250; easing.type: Easing.OutCubic } }
                        visible: opacity > 0.01
                        width: filaPasos.r * 2; height: width
                        x: (paso.width - width) / 2; y: px(4)
                        ShapePath {
                            strokeColor: "#FFE3A0"; strokeWidth: px(4); fillColor: "transparent"
                            capStyle: ShapePath.RoundCap
                            PathAngleArc { centerX: filaPasos.r; centerY: filaPasos.r
                                radiusX: filaPasos.r - px(2); radiusY: filaPasos.r - px(2)
                                startAngle: -90; sweepAngle: 360 * Math.max(0.002, Math.min(1, aro.visto)) }
                        }
                    }
                    Text {
                        id: nombrePaso
                        anchors.horizontalCenter: parent.horizontalCenter
                        y: filaPasos.r * 2 + px(20)
                        text: model.nombre
                        font.family: raiz.familia; font.pixelSize: px(30); font.weight: Font.Medium
                        color: paso.e === "activo" ? "#F3D58C" : paso.e === "hecho" ? "#E6EEF0"
                             : paso.e === "error" ? "#FF8A80" : raiz.tenue
                        Behavior on color { ColorAnimation { duration: 300 } }
                    }
                    Text {
                        id: detallePaso
                        anchors.horizontalCenter: parent.horizontalCenter
                        width: paso.width - px(8); horizontalAlignment: Text.AlignHCenter; elide: Text.ElideRight
                        y: nombrePaso.y + px(40)
                        text: model.detalle
                        font.family: raiz.familia; font.pixelSize: px(24); font.weight: Font.DemiBold
                        color: paso.e === "activo" ? "#E9C77A" : paso.e === "error" ? "#FF8A80" : "#B9C6C9"
                        opacity: text ? 1 : 0
                        Behavior on opacity { NumberAnimation { duration: 260; easing.type: Easing.OutCubic } }
                    }
                    Text {
                        anchors.horizontalCenter: parent.horizontalCenter
                        y: detallePaso.y + px(32)
                        text: paso.e === "activo" && model.desde > 0 ? raiz.reloj(raiz.ahoraMs - model.desde) : model.tiempo
                        font.family: raiz.familia; font.pixelSize: px(22)
                        color: raiz.tenue
                        opacity: text ? 0.95 : 0
                        Behavior on opacity { NumberAnimation { duration: 260; easing.type: Easing.OutCubic } }
                    }
                }
            }
        }

        // ---- cada version en su tarjeta (columnas segun cuantas: nunca se salen de la pagina)
        Grid {
            id: rejilla
            y: filaPasos.height + px(24)
            width: parent.width
            readonly property int n: Math.max(1, mVers.count)
            columns: n <= 4 ? n : n <= 6 ? 3 : n <= 8 ? 4 : n <= 12 ? 6 : 7
            readonly property real altoT: n > 8 ? px(112) : px(132)
            readonly property real hueco: n > 8 ? px(14) : px(20)
            readonly property real anchoT: (width - (columns - 1) * hueco) / columns
            columnSpacing: hueco; rowSpacing: hueco
            Repeater {
                model: mVers
                TarjetaVersion { width: rejilla.anchoT; height: rejilla.altoT; dato: model; orden: index; compacta: rejilla.n > 8 }
            }
        }
    }

    // ================================================================== CENTRO: el escenario del paso que corre
    Rectangle {
        id: centro
        y: cabeza.height + px(24)
        width: parent.width
        height: Math.max(px(200), abajo.y - y - px(30))
        radius: px(34)
        clip: true
        border.width: 1
        border.color: Qt.rgba(1, 1, 1, 0.10)
        gradient: Gradient {
            GradientStop { position: 0; color: Qt.rgba(18 / 255, 40 / 255, 46 / 255, 0.78) }
            GradientStop { position: 1; color: Qt.rgba(6 / 255, 18 / 255, 22 / 255, 0.86) }
        }
        // el nombre de la escena y su detalle, abajo a la izquierda
        Text {
            z: 5
            x: px(36); anchors.bottom: parent.bottom; anchors.bottomMargin: px(26)
            text: raiz.final !== "" || raiz.escena === "render" ? "" : raiz.detalleActivo
            color: "#F3D58C"; font.family: raiz.familia; font.pixelSize: px(30); font.weight: Font.DemiBold
            style: Text.Outline; styleColor: Qt.rgba(0, 0, 0, 0.35)
        }

        EscenaTomas { anchors.fill: parent; clave: "analizar" }
        EscenaIA { anchors.fill: parent; clave: "ia" }
        EscenaArmar { anchors.fill: parent; clave: "armar" }
        EscenaRender { anchors.fill: parent; clave: "render" }
        EscenaMaster { anchors.fill: parent; clave: "master" }
        EscenaRevisar { anchors.fill: parent; clave: "revisar" }
        EscenaFinal { anchors.fill: parent; clave: "final" }
    }

    // ------------------------------------------------------------------ piezas de las escenas
    // cada escena entra fundiendose y subiendo cuando es la del paso que corre; fuera de ella no corre nada
    component Escena: Item {
        property string clave: ""
        readonly property bool activa: raiz.escena === clave
        readonly property bool corre: activa && raiz.vivo
        opacity: activa ? 1 : 0
        visible: opacity > 0.01
        Behavior on opacity { NumberAnimation { duration: 450; easing.type: Easing.OutCubic } }
        transform: Translate { y: activa ? 0 : raiz.px(26)
            Behavior on y { NumberAnimation { duration: 520; easing.type: Easing.OutQuint } } }
    }

    // una toma: la miniatura real (o una tarjeta del color de su momento)
    component Toma: Rectangle {
        property int i: 0
        radius: raiz.px(14)
        clip: true
        color: Qt.darker(raiz.momentos[i % raiz.momentos.length], 2.6)
        border.width: 1; border.color: Qt.rgba(1, 1, 1, 0.10)
        Rectangle {
            anchors.fill: parent; visible: !foto.visible
            gradient: Gradient {
                GradientStop { position: 0; color: Qt.rgba(1, 1, 1, 0.10) }
                GradientStop { position: 1; color: Qt.rgba(0, 0, 0, 0.25) }
            }
        }
        Image {
            id: foto
            anchors.fill: parent
            visible: raiz.fotos.length > 0 && status === Image.Ready
            source: raiz.fotos.length > 0 ? raiz.fotos[parent.i % raiz.fotos.length] : ""
            fillMode: Image.PreserveAspectCrop
            asynchronous: true; cache: true
            sourceSize.width: raiz.px(320)
        }
    }

    // ---- ANALIZAR: una rejilla de tomas y un escaner que la recorre; lo ya visto queda palomeado
    component EscenaTomas: Escena {
        id: es
        readonly property int cols: 8
        readonly property int filas: Math.max(1, Math.min(3, Math.floor((height - raiz.px(110)) / raiz.px(170))))
        readonly property real hueco: raiz.px(16)
        readonly property real tw: (width - raiz.px(72) - (cols - 1) * hueco) / cols
        readonly property real th: Math.min(tw * 9 / 16, (height - raiz.px(110) - (filas - 1) * hueco) / filas)
        property real f: 0
        NumberAnimation on f { running: es.corre; loops: Animation.Infinite; from: -0.1; to: 1.15; duration: 3600; easing.type: Easing.InOutSine }
        Item {
            id: rej
            x: raiz.px(36); y: (es.height - height) / 2 - raiz.px(20)
            width: es.width - raiz.px(72); height: es.filas * es.th + (es.filas - 1) * es.hueco
            Repeater {
                model: es.cols * es.filas
                Toma {
                    i: index * 3 + Math.floor(index / es.cols)
                    readonly property int c: index % es.cols
                    readonly property bool vista: es.f * rej.width > x + width / 2
                    x: c * (es.tw + es.hueco); y: Math.floor(index / es.cols) * (es.th + es.hueco)
                    width: es.tw; height: es.th
                    border.width: vista ? raiz.px(3) : 1
                    border.color: vista ? raiz.verdeVivo : Qt.rgba(1, 1, 1, 0.10)
                    scale: vista ? 1 : 0.94
                    opacity: vista ? 1 : 0.55
                    Behavior on scale { NumberAnimation { duration: 320; easing.type: Easing.OutBack; easing.overshoot: 1.4 } }
                    Behavior on opacity { NumberAnimation { duration: 320; easing.type: Easing.OutCubic } }
                    Rectangle {
                        anchors.right: parent.right; anchors.top: parent.top; anchors.margins: raiz.px(8)
                        width: raiz.px(30); height: width; radius: width / 2
                        color: raiz.verde
                        scale: parent.vista ? 1 : 0
                        Behavior on scale { NumberAnimation { duration: 260; easing.type: Easing.OutBack; easing.overshoot: 1.8 } }
                        Image { anchors.centerIn: parent; width: parent.width * 0.64; height: width
                            source: "image://icono/check/FFFFFF/" + Math.round(width); sourceSize: Qt.size(width * 4, height * 4) }
                    }
                }
            }
            // el escaner: una franja de luz que pasa
            Rectangle {
                x: es.f * rej.width - width / 2
                y: -raiz.px(18); height: rej.height + raiz.px(36)
                width: raiz.px(140)
                gradient: Gradient { orientation: Gradient.Horizontal
                    GradientStop { position: 0; color: Qt.rgba(59 / 255, 238 / 255, 159 / 255, 0) }
                    GradientStop { position: 0.5; color: Qt.rgba(59 / 255, 238 / 255, 159 / 255, 0.22) }
                    GradientStop { position: 1; color: Qt.rgba(59 / 255, 238 / 255, 159 / 255, 0) } }
                Rectangle { anchors.horizontalCenter: parent.horizontalCenter; width: raiz.px(3); height: parent.height
                    color: Qt.rgba(160 / 255, 1, 210 / 255, 0.9) }
            }
        }
    }

    // ---- LA IA: un visor salta de toma en toma y dice lo que ve; abajo, la onda del sonido que escucha
    component EscenaIA: Escena {
        id: ei
        readonly property var etiquetas: ["Caras", "Sonrisas", "Votos", "Abrazo", "Aplausos", "Baile", "Anillos", "Brindis"]
        readonly property int cols: 6
        readonly property real hueco: raiz.px(16)
        readonly property real tw: (width - raiz.px(72) - (cols - 1) * hueco) / cols
        readonly property real th: Math.max(raiz.px(50), Math.min(tw * 9 / 16, (height - raiz.px(200)) / 2 - hueco))
        property int cual: 0
        Timer { interval: 900; repeat: true; running: ei.corre; onTriggered: ei.cual = (ei.cual * 7 + 5) % (ei.cols * 2) }
        Item {
            id: rejIA
            x: raiz.px(36); y: raiz.px(34)
            width: ei.width - raiz.px(72); height: 2 * ei.th + ei.hueco
            Repeater {
                model: ei.cols * 2
                Toma {
                    i: index * 5 + 2
                    x: (index % ei.cols) * (ei.tw + ei.hueco); y: Math.floor(index / ei.cols) * (ei.th + ei.hueco)
                    width: ei.tw; height: ei.th
                    opacity: index === ei.cual ? 1 : 0.45
                    Behavior on opacity { NumberAnimation { duration: 300; easing.type: Easing.OutCubic } }
                }
            }
            // el visor (esquinas doradas) va a la toma que mira
            Item {
                id: visor
                readonly property real tx: (ei.cual % ei.cols) * (ei.tw + ei.hueco)
                readonly property real ty: Math.floor(ei.cual / ei.cols) * (ei.th + ei.hueco)
                x: tx - raiz.px(8); y: ty - raiz.px(8)
                width: ei.tw + raiz.px(16); height: ei.th + raiz.px(16)
                Behavior on x { NumberAnimation { duration: 520; easing.type: Easing.OutQuint } }
                Behavior on y { NumberAnimation { duration: 520; easing.type: Easing.OutQuint } }
                Repeater {
                    model: 4
                    Item {
                        readonly property bool der: index % 2 === 1
                        readonly property bool baj: index > 1
                        x: der ? visor.width - width : 0; y: baj ? visor.height - height : 0
                        width: raiz.px(34); height: width
                        Rectangle { x: parent.der ? parent.width - width : 0; y: parent.baj ? parent.height - height : 0
                            width: parent.width; height: raiz.px(5); radius: height / 2; color: raiz.oro }
                        Rectangle { x: parent.der ? parent.width - width : 0; y: parent.baj ? parent.height - height : 0
                            width: raiz.px(5); height: parent.height; radius: width / 2; color: raiz.oro }
                    }
                }
                Rectangle {          // lo que vio
                    anchors.horizontalCenter: parent.horizontalCenter
                    y: parent.height + raiz.px(8)
                    width: etq.implicitWidth + raiz.px(32); height: raiz.px(44); radius: height / 2
                    color: Qt.rgba(226 / 255, 176 / 255, 79 / 255, 0.92)
                    Text { id: etq; anchors.centerIn: parent; text: ei.etiquetas[ei.cual % ei.etiquetas.length]
                        color: "#1B1405"; font.family: raiz.familia; font.pixelSize: raiz.px(24); font.weight: Font.Bold }
                    scale: 1
                    SequentialAnimation on scale { id: popEtq; running: false
                        NumberAnimation { to: 1.15; duration: 140; easing.type: Easing.OutQuad }
                        NumberAnimation { to: 1.0; duration: 240; easing.type: Easing.OutBack; easing.overshoot: 1.6 } }
                    Connections { target: ei; function onCualChanged() { if (!raiz.quieto_) popEtq.restart() } }
                }
            }
        }
        // la onda del sonido (el oido escucha)
        Row {
            anchors.horizontalCenter: parent.horizontalCenter
            anchors.bottom: parent.bottom; anchors.bottomMargin: raiz.px(34)
            spacing: raiz.px(7)
            Repeater {
                model: 56
                Rectangle {
                    readonly property real fase: index * 0.37
                    width: raiz.px(8); radius: width / 2
                    anchors.verticalCenter: parent.verticalCenter
                    height: raiz.px(10) + raiz.px(70) * Math.abs(Math.sin(raiz.t * Math.PI * 14 + fase) * Math.sin(raiz.t * Math.PI * 4 + fase * 0.5))
                    color: index % 9 === 0 ? raiz.oro : Qt.rgba(59 / 255, 238 / 255, 159 / 255, 0.75)
                }
            }
        }
    }

    // ---- ARMAR: una linea de tiempo de DaVinci que se llena de clips (colores de cada momento) y el cabezal
    component EscenaArmar: Escena {
        id: ea
        readonly property real izq: raiz.px(130)
        readonly property real ancho: width - izq - raiz.px(40)
        readonly property real pista: Math.min(raiz.px(90), (height - raiz.px(160)) / 3.2)
        readonly property var pistas: ["V2", "V1", "A1"]
        readonly property int nClips: 14
        // posicion de cada clip (fija): anchos que suman la linea
        function anchoClip(i) { return 0.045 + ((i * 37) % 11) / 11 * 0.07 }
        function inicioClip(i) { var s = 0; for (var k = 0; k < i; k++) s += anchoClip(k); return s }
        readonly property real total: inicioClip(nClips)
        property real f: 0
        SequentialAnimation on f { running: ea.corre; loops: Animation.Infinite
            NumberAnimation { from: 0; to: 1; duration: 5200; easing.type: Easing.Linear }
            PauseAnimation { duration: 900 } }
        Item {
            id: linea
            x: ea.izq; y: raiz.px(60)
            width: ea.ancho; height: ea.pista * 3 + raiz.px(30)
            // la regla
            Repeater {
                model: 25
                Rectangle { x: index / 24 * linea.width; y: -raiz.px(26); width: 1; height: index % 4 === 0 ? raiz.px(18) : raiz.px(9)
                    color: Qt.rgba(1, 1, 1, 0.35) }
            }
            // las pistas
            Repeater {
                model: 3
                Rectangle {
                    y: index * (ea.pista + raiz.px(12)); width: linea.width; height: ea.pista; radius: raiz.px(10)
                    color: Qt.rgba(1, 1, 1, 0.04); border.width: 1; border.color: Qt.rgba(1, 1, 1, 0.06)
                    Text { x: -ea.izq + raiz.px(36); anchors.verticalCenter: parent.verticalCenter
                        text: ea.pistas[index]; color: raiz.tenue; font.family: raiz.familia; font.pixelSize: raiz.px(28); font.weight: Font.DemiBold }
                }
            }
            // los clips de video (V1) entran uno tras otro desde la derecha y se encajan
            Repeater {
                model: ea.nClips
                Rectangle {
                    readonly property real p: Math.max(0, Math.min(1, ea.f * (ea.nClips + 2) - index))
                    readonly property real destino: ea.inicioClip(index) / ea.total * linea.width
                    x: destino + (1 - p) * raiz.px(260)
                    y: ea.pista + raiz.px(12) + raiz.px(4)
                    width: ea.anchoClip(index) / ea.total * linea.width - raiz.px(4); height: ea.pista - raiz.px(8)
                    radius: raiz.px(8)
                    opacity: p
                    color: raiz.momentos[Math.floor(index / 5) % 3]
                    border.width: 1; border.color: Qt.rgba(1, 1, 1, 0.25)
                    Rectangle { anchors.left: parent.left; anchors.right: parent.right; height: parent.height * 0.42
                        radius: parent.radius; color: Qt.rgba(1, 1, 1, 0.16) }
                }
            }
            // textos y fotos (V2): algunos, cortos
            Repeater {
                model: 5
                Rectangle {
                    readonly property int k: index * 3 + 1
                    readonly property real p: Math.max(0, Math.min(1, ea.f * (ea.nClips + 2) - k - 0.5))
                    x: ea.inicioClip(k) / ea.total * linea.width + (1 - p) * raiz.px(200)
                    y: raiz.px(4)
                    width: ea.anchoClip(k) / ea.total * linea.width * 0.8; height: ea.pista - raiz.px(8)
                    radius: raiz.px(8); opacity: p
                    color: Qt.rgba(226 / 255, 176 / 255, 79 / 255, 0.85)
                    Text { anchors.centerIn: parent; text: "T"; color: "#1B1405"; font.family: raiz.familia
                        font.pixelSize: raiz.px(26); font.weight: Font.Bold }
                }
            }
            // el audio (A1): una onda que crece con lo armado
            Row {
                y: 2 * (ea.pista + raiz.px(12)) + raiz.px(6)
                height: ea.pista - raiz.px(12)
                spacing: raiz.px(3)
                Repeater {
                    model: Math.floor(linea.width / raiz.px(9))
                    Rectangle {
                        readonly property real xx: index * raiz.px(9) / linea.width
                        width: raiz.px(6); radius: width / 2
                        anchors.verticalCenter: parent.verticalCenter
                        height: xx < ea.f * 1.05 ? (parent.height * (0.25 + 0.75 * Math.abs(Math.sin(index * 0.61) * Math.cos(index * 0.23)))) : raiz.px(3)
                        color: Qt.rgba(59 / 255, 238 / 255, 159 / 255, xx < ea.f * 1.05 ? 0.8 : 0.2)
                        Behavior on height { NumberAnimation { duration: 260; easing.type: Easing.OutCubic } }
                    }
                }
            }
            // el cabezal
            Rectangle {
                x: Math.min(1, ea.f) * linea.width; y: -raiz.px(30)
                width: raiz.px(3); height: linea.height + raiz.px(30)
                color: "#FF5F57"
                Rectangle { anchors.horizontalCenter: parent.horizontalCenter; y: 0; width: raiz.px(20); height: raiz.px(16)
                    radius: raiz.px(4); color: "#FF5F57" }
            }
        }
    }

    // ---- RENDERIZAR: la pelicula pasa por la lente; a la derecha, el video que sale y su %
    component EscenaRender: Escena {
        id: er
        readonly property real cuadro: Math.min(raiz.px(250), (height - raiz.px(120)) * 16 / 9 * 0.55)
        readonly property real alto: cuadro * 9 / 16
        property real f: 0
        NumberAnimation on f { running: er.corre; loops: Animation.Infinite; from: 0; to: 1; duration: 2400 }
        Item {
            id: cinta
            x: raiz.px(36); width: er.width * 0.62 - raiz.px(36)
            anchors.verticalCenter: parent.verticalCenter
            height: er.alto + raiz.px(56)
            clip: true
            Rectangle { anchors.fill: parent; radius: raiz.px(14); color: Qt.rgba(0, 0, 0, 0.45) }
            // perforaciones
            Repeater {
                model: 2
                Row {
                    y: index === 0 ? raiz.px(8) : cinta.height - raiz.px(20)
                    x: -er.f * raiz.px(44)
                    spacing: raiz.px(22)
                    Repeater { model: Math.ceil(cinta.width / raiz.px(44)) + 2
                        Rectangle { width: raiz.px(22); height: raiz.px(12); radius: raiz.px(3); color: Qt.rgba(1, 1, 1, 0.22) } }
                }
            }
            Row {
                y: raiz.px(28)
                x: -er.f * (er.cuadro + raiz.px(14))
                spacing: raiz.px(14)
                Repeater {
                    model: Math.ceil(cinta.width / (er.cuadro + raiz.px(14))) + 2
                    Toma { i: index * 2 + 1; width: er.cuadro; height: er.alto; radius: raiz.px(6) }
                }
            }
            // la lente: lo que pasa por ella sale terminado (mas brillo)
            Rectangle {
                anchors.horizontalCenter: parent.horizontalCenter
                y: raiz.px(18); width: er.cuadro + raiz.px(24); height: er.alto + raiz.px(20)
                color: "transparent"; radius: raiz.px(10)
                border.width: raiz.px(4); border.color: raiz.verdeVivo
                Rectangle { anchors.fill: parent; anchors.margins: raiz.px(4); radius: parent.radius
                    color: Qt.rgba(59 / 255, 238 / 255, 159 / 255, 0.10 + 0.06 * Math.sin(raiz.t * Math.PI * 20)) }
            }
        }
        Column {
            x: er.width * 0.64; width: er.width * 0.34
            anchors.verticalCenter: parent.verticalCenter
            spacing: raiz.px(10)
            Text { text: raiz.versionRender ? raiz.nombreVersion(raiz.versionRender.etq) : "Preparando el render"
                width: parent.width; elide: Text.ElideRight
                color: "#F1F5F6"; font.family: raiz.familia; font.pixelSize: Math.min(raiz.px(44), er.height * 0.14); font.weight: Font.Bold }
            Text {
                property real visto: raiz.versionRender ? (raiz.versionRender.pct || 0) : 0
                Behavior on visto { NumberAnimation { duration: 900; easing.type: Easing.OutCubic } }
                text: Math.round(visto * 100) + "%"
                color: raiz.verdeVivo; font.family: raiz.familia; font.pixelSize: Math.min(raiz.px(110), er.height * 0.34); font.weight: Font.Bold
            }
            Text { text: raiz.versionRender && raiz.versionRender.detalle ? raiz.versionRender.detalle : "H.265 · audio a -14 LUFS"
                width: parent.width; elide: Text.ElideRight
                color: raiz.tenue; font.family: raiz.familia; font.pixelSize: Math.min(raiz.px(28), er.height * 0.1) }
        }
    }

    // ---- MASTERIZAR: dos medidores que bailan y la aguja que se asienta en -14 LUFS
    component EscenaMaster: Escena {
        id: em
        Row {
            anchors.centerIn: parent
            spacing: raiz.px(70)
            Row {
                spacing: raiz.px(22)
                anchors.verticalCenter: parent.verticalCenter
                Repeater {
                    model: 2
                    Item {
                        width: raiz.px(46); height: Math.min(raiz.px(320), em.height - raiz.px(90))
                        Rectangle { anchors.fill: parent; radius: raiz.px(10); color: Qt.rgba(1, 1, 1, 0.06) }
                        Rectangle {
                            anchors.bottom: parent.bottom; width: parent.width; radius: raiz.px(10)
                            height: parent.height * (0.55 + 0.33 * Math.abs(Math.sin(raiz.t * Math.PI * (index ? 17 : 13) + index)))
                            gradient: Gradient {
                                GradientStop { position: 0; color: "#E5534B" }
                                GradientStop { position: 0.18; color: "#E2B04F" }
                                GradientStop { position: 0.45; color: raiz.verdeVivo }
                                GradientStop { position: 1; color: "#16B06E" }
                            }
                        }
                        Text { anchors.horizontalCenter: parent.horizontalCenter; anchors.top: parent.bottom; anchors.topMargin: raiz.px(10)
                            text: index ? "R" : "L"; color: raiz.tenue; font.family: raiz.familia; font.pixelSize: raiz.px(26) }
                    }
                }
            }
            // el arco de LUFS con la aguja
            Item {
                id: medidor
                width: Math.min(raiz.px(560), em.width * 0.5, (em.height - raiz.px(40)) / 0.78); height: width * 0.78
                readonly property real cy: width * 0.52
                anchors.verticalCenter: parent.verticalCenter
                property real aguja: -22 + 8 * (1 - Math.exp(-raiz.t * 9)) + 0.4 * Math.sin(raiz.t * Math.PI * 22)
                readonly property real ang: 180 + (aguja + 30) / 30 * 180     // -30 LUFS a la izquierda, 0 a la derecha
                Shape {
                    anchors.fill: parent
                    ShapePath { strokeColor: Qt.rgba(1, 1, 1, 0.14); strokeWidth: raiz.px(18); fillColor: "transparent"; capStyle: ShapePath.RoundCap
                        PathAngleArc { centerX: medidor.width / 2; centerY: medidor.cy; radiusX: medidor.width / 2 - raiz.px(20); radiusY: radiusX; startAngle: 180; sweepAngle: 180 } }
                    ShapePath { strokeColor: raiz.verdeVivo; strokeWidth: raiz.px(18); fillColor: "transparent"; capStyle: ShapePath.RoundCap
                        PathAngleArc { centerX: medidor.width / 2; centerY: medidor.cy; radiusX: medidor.width / 2 - raiz.px(20); radiusY: radiusX; startAngle: 180 + 13 / 30 * 180; sweepAngle: 6 / 30 * 180 } }
                }
                Rectangle {        // la aguja
                    x: medidor.width / 2 - width / 2; y: medidor.cy - height
                    width: raiz.px(6); height: medidor.width / 2 - raiz.px(40); radius: width / 2
                    color: "#F7FAFA"
                    transformOrigin: Item.Bottom
                    rotation: medidor.ang - 270
                }
                Rectangle { x: medidor.width / 2 - width / 2; y: medidor.cy - height / 2
                    width: raiz.px(26); height: width; radius: width / 2; color: raiz.oro }
                Text { id: lufs; anchors.horizontalCenter: parent.horizontalCenter; y: medidor.cy + raiz.px(22)
                    text: medidor.aguja.toFixed(1).replace(".", ",") + " LUFS"
                    color: "#F7FAFA"; font.family: raiz.familia; font.pixelSize: Math.min(raiz.px(48), medidor.width * 0.09); font.weight: Font.Bold }
                Text { anchors.horizontalCenter: parent.horizontalCenter; y: lufs.y + lufs.height + raiz.px(4)
                    text: "meta: -14 (YouTube e Instagram)"; color: raiz.tenue; font.family: raiz.familia; font.pixelSize: raiz.px(24) }
            }
        }
    }

    // ---- REVISAR: la hoja de contactos de cada video; cada cuadro se revisa y queda palomeado
    component EscenaRevisar: Escena {
        id: ev
        readonly property int cols: 10
        readonly property int filas: 3
        readonly property real hueco: raiz.px(10)
        readonly property real tw: (width - raiz.px(72) - (cols - 1) * hueco) / cols
        readonly property real th: Math.min(tw * 9 / 16, (height - raiz.px(110) - (filas - 1) * hueco) / filas)
        property real f: 0
        SequentialAnimation on f { running: ev.corre; loops: Animation.Infinite
            NumberAnimation { from: 0; to: 1; duration: 4200 }
            PauseAnimation { duration: 700 } }
        Item {
            x: raiz.px(36); y: (ev.height - height) / 2 - raiz.px(20)
            width: ev.width - raiz.px(72); height: ev.filas * ev.th + (ev.filas - 1) * ev.hueco
            Repeater {
                model: ev.cols * ev.filas
                Toma {
                    i: index * 7 + 3
                    readonly property bool lista: ev.f * ev.cols * ev.filas > index
                    x: (index % ev.cols) * (ev.tw + ev.hueco); y: Math.floor(index / ev.cols) * (ev.th + ev.hueco)
                    width: ev.tw; height: ev.th; radius: raiz.px(8)
                    opacity: lista ? 1 : 0.35
                    Behavior on opacity { NumberAnimation { duration: 220 } }
                    Rectangle {
                        anchors.fill: parent; radius: parent.radius; color: "transparent"
                        border.width: raiz.px(3); border.color: raiz.verdeVivo
                        opacity: parent.lista ? 0.9 : 0
                        Behavior on opacity { NumberAnimation { duration: 260 } }
                    }
                }
            }
        }
    }

    // ---- EL FINAL: la palomita con ondas (o la cruz si se detuvo)
    component EscenaFinal: Escena {
        id: ef
        readonly property bool bien: raiz.final === "ok" || raiz.final === "aviso"
        readonly property color tono: raiz.final === "ok" ? raiz.verdeVivo : raiz.final === "aviso" ? raiz.oro : "#E5534B"
        Repeater {
            model: 3
            Rectangle {
                anchors.centerIn: sello
                width: sello.width; height: width; radius: width / 2
                color: "transparent"; border.width: raiz.px(4); border.color: ef.tono
                property real s: 0
                scale: 1 + s * 1.6
                opacity: (1 - s) * 0.7
                SequentialAnimation on s { running: ef.corre; loops: Animation.Infinite
                    PauseAnimation { duration: index * 700 }
                    NumberAnimation { from: 0; to: 1; duration: 2100; easing.type: Easing.OutCubic } }
            }
        }
        Rectangle {
            id: sello
            anchors.centerIn: parent
            anchors.verticalCenterOffset: -raiz.px(26)
            width: Math.min(raiz.px(210), ef.height * 0.5); height: width; radius: width / 2
            color: ef.tono
            scale: ef.activa ? 1 : 0.3
            Behavior on scale { NumberAnimation { duration: 520; easing.type: Easing.OutBack; easing.overshoot: 1.7 } }
            Image {
                anchors.centerIn: parent
                width: parent.width * 0.56; height: width
                source: ef.bien ? "image://icono/check/04150D/" + Math.round(width) : "image://icono/x/FFFFFF/" + Math.round(width)
                sourceSize: Qt.size(width * 4, height * 4)
            }
        }
        Text {
            anchors.horizontalCenter: parent.horizontalCenter
            anchors.top: sello.bottom; anchors.topMargin: Math.min(raiz.px(36), ef.height * 0.06)
            text: raiz.final === "ok" ? "Con audio a -14 LUFS, en tu carpeta del evento" : raiz.finalTexto
            width: ef.width - raiz.px(80); horizontalAlignment: Text.AlignHCenter; elide: Text.ElideRight
            color: "#DDE6E8"; font.family: raiz.familia; font.pixelSize: raiz.px(32)
        }
    }

    // ------------------------------------------------------------------ una version en su tarjeta
    component TarjetaVersion: Rectangle {
        id: tv
        property var dato: ({})
        property int orden: 0
        property bool compacta: false          // con muchas versiones (6 columnas): sin el icono, el nombre entero
        readonly property string e: dato.estado || "cola"
        readonly property real meta: (e === "listo" || e === "armada") ? 1.0 : (e === "render" || e === "armando") ? (dato.pct || 0) : 0
        property real visto: meta
        Behavior on visto { NumberAnimation { duration: 900; easing.type: Easing.OutCubic } }
        readonly property bool corriendo: e === "render" || e === "armando"
        radius: raiz.px(24)
        border.width: corriendo ? raiz.px(2) : 1
        border.color: corriendo ? Qt.rgba(226 / 255, 176 / 255, 79 / 255, 0.55)
                      : (e === "listo" || e === "armada") ? Qt.rgba(59 / 255, 238 / 255, 159 / 255, 0.45)
                      : e === "error" ? Qt.rgba(229 / 255, 83 / 255, 75 / 255, 0.6) : Qt.rgba(1, 1, 1, 0.10)
        Behavior on border.color { ColorAnimation { duration: 300 } }
        gradient: Gradient {
            GradientStop { position: 0; color: Qt.rgba(20 / 255, 44 / 255, 50 / 255, 0.88) }
            GradientStop { position: 1; color: Qt.rgba(8 / 255, 22 / 255, 28 / 255, 0.90) }
        }
        // entra con su turno
        opacity: 0
        Component.onCompleted: entraT.start()
        SequentialAnimation { id: entraT
            PauseAnimation { duration: raiz.quieto_ ? 0 : 60 * tv.orden }
            NumberAnimation { target: tv; property: "opacity"; to: 1; duration: 260; easing.type: Easing.OutCubic } }
        Image {
            x: raiz.px(26); y: raiz.px(24)
            visible: !tv.compacta
            width: raiz.px(40); height: width
            source: "image://icono/claqueta/" + (tv.corriendo ? "E2B04F" : "C9D6DA") + "/" + width
            sourceSize: Qt.size(width * 4, height * 4)
        }
        Text {
            x: tv.compacta ? raiz.px(24) : raiz.px(82); y: raiz.px(20)
            width: tv.width - x - raiz.px(64); elide: Text.ElideRight
            text: raiz.nombreVersion(tv.dato.etq)
            color: "#F1F5F6"; font.family: raiz.familia; font.pixelSize: raiz.px(34); font.weight: Font.DemiBold
        }
        Text {
            x: raiz.px(26); y: tv.height * 0.5
            width: tv.width - raiz.px(52); elide: Text.ElideRight
            textFormat: Text.StyledText
            readonly property string colorEstado: (tv.e === "listo" || tv.e === "armada") ? "#4ADE9A" : tv.e === "error" ? "#FF8A80"
                                                  : tv.e === "armando" ? "#E2B04F" : tv.e === "render" ? "#FFFFFF" : "#8FB3C4"
            function contar(s) { return (s || "").replace(/(\d+)(\s*%)/, function(m, n, sp) { return Math.round(tv.visto * 100) + sp }) }
            text: "<font color='" + colorEstado + "'>" + (tv.e === "render" ? "<b>" + contar(tv.dato.texto) + "</b>" : (tv.dato.texto || ""))
                  + "</font>" + (tv.e === "render" && tv.dato.detalle ? "  ·  <font color='#8FB3C4'>" + tv.dato.detalle + "</font>" : "")
            font.family: raiz.familia; font.pixelSize: raiz.px(26)
        }
        // la barra
        Rectangle {
            id: barra
            x: raiz.px(26); anchors.bottom: parent.bottom; anchors.bottomMargin: tv.height * 0.12
            width: tv.width - raiz.px(52); height: raiz.px(10); radius: height / 2
            color: Qt.rgba(120 / 255, 140 / 255, 150 / 255, 0.27)
            clip: true
            Rectangle {
                id: llena
                visible: tv.visto > 0.001
                height: parent.height; radius: height / 2
                width: Math.max(height, parent.width * tv.visto)
                readonly property bool oro: tv.e === "armando"
                gradient: Gradient { orientation: Gradient.Horizontal
                    GradientStop { position: 0; color: llena.oro ? "#C9952E" : "#16B06E" }
                    GradientStop { position: 1; color: llena.oro ? "#F6D27A" : "#3BEE9F" } }
                Rectangle {
                    visible: tv.corriendo
                    width: Math.max(parent.height * 4, parent.width * 0.25); height: parent.height
                    gradient: Gradient { orientation: Gradient.Horizontal
                        GradientStop { position: 0; color: Qt.rgba(1, 1, 1, 0) }
                        GradientStop { position: 0.5; color: Qt.rgba(1, 1, 1, 0.5) }
                        GradientStop { position: 1; color: Qt.rgba(1, 1, 1, 0) } }
                    property real f: 0
                    x: -width + f * (llena.width + 2 * width)
                    NumberAnimation on f { running: parent.visible && raiz.vivo; loops: Animation.Infinite; from: 0; to: 1; duration: 1800 }
                }
            }
            Rectangle {               // «Armando…» sin porcentaje: una luz dorada que va y viene
                visible: tv.e === "armando" && (tv.dato.pct || 0) <= 0.001
                width: parent.width * 0.26; height: parent.height; radius: height / 2
                gradient: Gradient { orientation: Gradient.Horizontal
                    GradientStop { position: 0; color: Qt.rgba(226 / 255, 176 / 255, 79 / 255, 0) }
                    GradientStop { position: 0.5; color: Qt.rgba(246 / 255, 210 / 255, 122 / 255, 0.9) }
                    GradientStop { position: 1; color: Qt.rgba(226 / 255, 176 / 255, 79 / 255, 0) } }
                property real f: 0
                x: f * barra.width * 0.74
                SequentialAnimation on f { running: parent.visible && raiz.vivo; loops: Animation.Infinite
                    NumberAnimation { from: 0; to: 1; duration: 1300; easing.type: Easing.InOutSine }
                    NumberAnimation { from: 1; to: 0; duration: 1300; easing.type: Easing.InOutSine } }
            }
        }
        // la palomita con rebote; el error, una cruz roja
        Rectangle {
            anchors.right: parent.right; anchors.rightMargin: raiz.px(22); y: raiz.px(20)
            width: raiz.px(42); height: width; radius: width / 2
            color: tv.e === "error" ? "#5A1E1E" : raiz.verde
            scale: (tv.e === "listo" || tv.e === "error" || tv.e === "armada") ? 1 : 0
            Behavior on scale { NumberAnimation { duration: 260; easing.type: Easing.OutBack; easing.overshoot: 1.8 } }
            Image { anchors.centerIn: parent; width: parent.width * 0.62; height: width
                source: tv.e === "error" ? "image://icono/x/FF8A80/" + Math.round(width) : "image://icono/check/FFFFFF/" + Math.round(width)
                sourceSize: Qt.size(width * 4, height * 4) }
        }
    }
}
