// (1.7, la persona: «QML por partes: los popups») El popup de la ventana en QML: lo de atras borroso (una foto de la
// ventana que pone Python), la tarjeta de vidrio con filo dorado que respira, el emblema con su aro de luz, el titulo,
// el texto, una forma (trailer / nombre / videos) y los botones en pastilla (verde el principal, con su brillo).
// Python (barra_qml.PopupQML) llama abrir(...) y espera la señal respuesta(boton, json de la forma).
import QtQuick
import QtQuick.Shapes
import QtQuick.Effects

Item {
    id: raiz
    property real escala: 0.6
    property string familia: "Segoe UI"
    property string fondo: ""
    property string titulo: ""
    property string texto: ""
    property var botones: ["Entendido"]
    property string tipo: "info"
    property int primario: 0
    property int esc: 0
    property string forma: ""
    property var datos: ({})
    property bool cerrando: false
    signal respuesta(int boton, string json)
    function px(v) { return Math.round(v * escala) }

    readonly property var colorTipo: ({ "aviso": "F2B84B", "pregunta": "E2B04F", "info": "FFFFFF", "error": "E5534B", "ok": "FFFFFF" })
    readonly property string colorEmblema: colorTipo[tipo] || "FFFFFF"

    // el resultado de la forma (lo llenan los formularios)
    property var resultado: ({})

    // (1.8.4, auditoria) las animaciones que respiran (resplandor, aro, destello) solo con el aviso ABIERTO: el
    // QQuickWidget escondido sigue «visible» para QML y corrian 60 veces por segundo desde que arrancaba el programa
    property bool abierto: false
    readonly property bool _quieto: typeof quieto !== "undefined" && quieto
    function abrir() {
        cerrando = false
        abierto = true
        resultado = JSON.parse(JSON.stringify(datos || {}))
        velo.opacity = 0; tarjeta.opacity = 0; baja.y = _quieto ? 0 : px(24)
        tarjeta.scale = _quieto ? 1 : 0.96            // (1.8.4) entra creciendo un poco, como los avisos de Apple
        sale.stop()                 // (1.7.8) si aun se estaba cerrando, no pelean por las mismas propiedades
        entra.restart()
        foco.forceActiveFocus()
    }
    function cerrar(i) {
        if (cerrando) return
        cerrando = true
        elegido = i
        entra.stop()                // (1.7.8) Esc a media entrada: sale desde donde estaba
        sale.restart()
    }
    property int elegido: -1

    ParallelAnimation {
        id: entra
        NumberAnimation { target: velo; property: "opacity"; to: 1; duration: 240; easing.type: Easing.OutCubic }
        NumberAnimation { target: tarjeta; property: "opacity"; to: 1; duration: 240; easing.type: Easing.OutCubic }
        NumberAnimation { target: baja; property: "y"; to: 0; duration: 260; easing.type: Easing.OutQuint }
        NumberAnimation { target: tarjeta; property: "scale"; to: 1; duration: 260; easing.type: Easing.OutQuint }
    }
    SequentialAnimation {
        id: sale
        ParallelAnimation {
            NumberAnimation { target: velo; property: "opacity"; to: 0; duration: 160; easing.type: Easing.OutQuad }
            NumberAnimation { target: tarjeta; property: "opacity"; to: 0; duration: 140; easing.type: Easing.OutQuad }
            NumberAnimation { target: baja; property: "y"; to: raiz._quieto ? 0 : px(24); duration: 140; easing.type: Easing.OutCubic }
            NumberAnimation { target: tarjeta; property: "scale"; to: raiz._quieto ? 1 : 0.98; duration: 140; easing.type: Easing.OutCubic }
        }
        ScriptAction { script: { raiz.abierto = false; raiz.respuesta(raiz.elegido, JSON.stringify(raiz.resultado)) } }
    }

    // lo de atras: la ventana borrosa y oscura
    Item {
        id: velo
        anchors.fill: parent
        Image { anchors.fill: parent; source: raiz.fondo; smooth: true; cache: false }
        Rectangle { anchors.fill: parent; color: Qt.rgba(0, 0, 0, 0.62) }
        MouseArea { anchors.fill: parent; hoverEnabled: true }      // lo de atras no recibe clics
    }

    Item {
        id: foco
        anchors.fill: parent
        focus: true
        Keys.onEscapePressed: raiz.cerrar(raiz.esc)
        Keys.onReturnPressed: raiz.cerrar(raiz.primario)
        Keys.onEnterPressed: raiz.cerrar(raiz.primario)
    }

    // ------------------------------------------------------------------ la tarjeta
    Item {
        id: tarjeta
        anchors.centerIn: parent
        transform: Translate { id: baja; y: 0 }
        width: raiz.forma === "portadas" ? Math.min(raiz.width - px(48), px(1560))
             : raiz.forma === "preparando" ? Math.min(raiz.width - px(48), px(1260))
             : Math.min(raiz.width - px(48), Math.max(px(820), Math.min(px(1180), filaBotones.implicitWidth + px(140))))
        height: contenido.height + px(50) + px(58)

        // el resplandor dorado que respira alrededor
        Repeater {
            model: 5
            Rectangle {
                anchors.fill: parent
                anchors.margins: -(px(6) + index * px(7))
                radius: px(64) + index * px(7)
                color: "transparent"
                border.width: px(6)
                border.color: "#E2B04F"
                opacity: (0.09 - index * 0.016) * respira.v
            }
        }
        QtObject { id: respira; property real v: 1.0
            SequentialAnimation on v { running: raiz.abierto && (typeof quieto === "undefined" || !quieto); loops: Animation.Infinite
                NumberAnimation { to: 1.6; duration: 1600; easing.type: Easing.InOutSine }
                NumberAnimation { to: 0.8; duration: 1600; easing.type: Easing.InOutSine } } }

        Rectangle {
            anchors.fill: parent
            radius: px(64)
            border.width: Math.max(1, px(3))
            border.color: "#D9B15C"
            gradient: Gradient {
                // (1.9.33) negro neutro, como el resto (antes verde azulado)
                GradientStop { position: 0.0; color: Qt.rgba(26 / 255, 27 / 255, 28 / 255, 0.98) }
                GradientStop { position: 0.45; color: Qt.rgba(16 / 255, 17 / 255, 18 / 255, 0.98) }
                GradientStop { position: 1.0; color: Qt.rgba(11 / 255, 12 / 255, 13 / 255, 0.99) }
            }
        }

        Column {
            id: contenido
            x: px(70); y: px(50)
            width: tarjeta.width - px(140)
            spacing: px(20)

            // el emblema: circulo con aro dorado y una luz que lo recorre
            Item {
                anchors.horizontalCenter: parent.horizontalCenter
                width: px(150); height: width
                Rectangle {
                    anchors.fill: parent; radius: width / 2
                    color: Qt.rgba(0, 0, 0, 0.35)
                    border.width: px(4); border.color: "#C9A267"
                }
                Shape {
                    anchors.fill: parent
                    RotationAnimation on rotation { running: raiz.abierto && (typeof quieto === "undefined" || !quieto); loops: Animation.Infinite; from: 0; to: 360; duration: 2600 }
                    ShapePath {
                        strokeColor: Qt.rgba(1, 0.93, 0.75, 0.95); strokeWidth: px(4); fillColor: "transparent"
                        capStyle: ShapePath.RoundCap
                        PathAngleArc { centerX: px(75); centerY: px(75); radiusX: px(73); radiusY: px(73)
                            startAngle: 0; sweepAngle: 70 }
                    }
                }
                // el simbolo (como el emblema de siempre): ! en triangulo, ? , i, cruz o palomita; entra creciendo
                Item {
                    id: simbolo
                    anchors.fill: parent
                    scale: 0.6 + 0.4 * tarjeta.opacity
                    readonly property color col: "#" + raiz.colorEmblema
                    readonly property real s: width
                    Text {
                        anchors.centerIn: parent
                        visible: raiz.tipo === "pregunta" || raiz.tipo === "info"
                        text: raiz.tipo === "pregunta" ? "?" : "i"
                        color: simbolo.col
                        font.family: raiz.familia; font.pixelSize: simbolo.s * 0.56; font.bold: true
                    }
                    Shape {
                        anchors.fill: parent
                        visible: raiz.tipo === "aviso" || raiz.tipo === "error"
                        ShapePath {
                            strokeColor: simbolo.col; strokeWidth: Math.max(2, px(7)); fillColor: "transparent"
                            capStyle: ShapePath.RoundCap; joinStyle: ShapePath.RoundJoin
                            startX: raiz.tipo === "aviso" ? simbolo.s * 0.5 : simbolo.s * 0.35
                            startY: raiz.tipo === "aviso" ? simbolo.s * 0.26 : simbolo.s * 0.35
                            PathLine { x: raiz.tipo === "aviso" ? simbolo.s * 0.76 : simbolo.s * 0.65
                                       y: raiz.tipo === "aviso" ? simbolo.s * 0.69 : simbolo.s * 0.65 }
                            PathMove { x: raiz.tipo === "aviso" ? simbolo.s * 0.76 : simbolo.s * 0.65
                                       y: raiz.tipo === "aviso" ? simbolo.s * 0.69 : simbolo.s * 0.35 }
                            PathLine { x: raiz.tipo === "aviso" ? simbolo.s * 0.24 : simbolo.s * 0.35
                                       y: raiz.tipo === "aviso" ? simbolo.s * 0.69 : simbolo.s * 0.65 }
                            PathLine { x: raiz.tipo === "aviso" ? simbolo.s * 0.5 : simbolo.s * 0.35
                                       y: raiz.tipo === "aviso" ? simbolo.s * 0.26 : simbolo.s * 0.65 }
                            PathMove { x: simbolo.s * 0.5; y: raiz.tipo === "aviso" ? simbolo.s * 0.42 : simbolo.s * 0.5 }
                            PathLine { x: simbolo.s * 0.5; y: raiz.tipo === "aviso" ? simbolo.s * 0.54 : simbolo.s * 0.5 }
                        }
                    }
                    Rectangle {     // el punto del !
                        visible: raiz.tipo === "aviso"
                        width: Math.max(3, px(8)); height: width; radius: width / 2
                        color: simbolo.col
                        x: simbolo.s * 0.5 - width / 2; y: simbolo.s * 0.62 - height / 2
                    }
                    Image {
                        anchors.centerIn: parent
                        visible: raiz.tipo === "ok"
                        width: px(70); height: width
                        source: "image://icono/check/" + raiz.colorEmblema + "/" + width
                        sourceSize: Qt.size(width * 4, height * 4)
                    }
                }
            }
            Text {
                width: parent.width
                horizontalAlignment: Text.AlignHCenter
                wrapMode: Text.WordWrap
                text: raiz.titulo
                color: "white"
                font.family: raiz.familia; font.pixelSize: px(64); font.weight: Font.ExtraBold
            }
            Text {
                visible: raiz.texto !== ""
                width: parent.width
                horizontalAlignment: raiz.texto.indexOf("•") >= 0 ? Text.AlignLeft : Text.AlignHCenter
                wrapMode: Text.WordWrap
                text: raiz.texto.replace(/(\d+) (min|s|%|MB|GB)/g, "$1\u00a0$2")      // (1.7.9) «3 min» no se parte
                color: "#B9C6C9"
                font.family: raiz.familia; font.pixelSize: px(34)
                lineHeight: 1.15
            }

            // la forma (si la hay)
            Loader {
                width: parent.width
                active: raiz.forma !== ""
                visible: active
                sourceComponent: raiz.forma === "trailer" ? formaTrailer : raiz.forma === "nombre" ? formaNombre
                               : raiz.forma === "videos" ? formaVideos
                               : raiz.forma === "portadas" ? formaPortadas
                               : raiz.forma === "preparando" ? formaPreparando : null
            }

            Item { width: 1; height: px(22) }
            Row {
                id: filaBotones
                anchors.horizontalCenter: parent.horizontalCenter
                spacing: px(34)
                Repeater {
                    model: raiz.botones
                    Pastilla {
                        texto: modelData
                        principal: index === raiz.primario
                        onClic: raiz.cerrar(index)
                    }
                }
            }
        }
    }

    // ------------------------------------------------------------------ piezas
    component Pastilla: Rectangle {
        id: p
        property string texto: ""
        property bool principal: false
        property bool marcada: false          // para las pastillas de elegir (formato, duraciones, videos)
        property bool chica: false
        signal clic()
        implicitWidth: Math.max(chica ? px(200) : px(250), t.implicitWidth + px(54) * 2)
        implicitHeight: chica ? px(80) : px(92)
        width: implicitWidth; height: implicitHeight
        radius: chica ? px(30) : px(46)
        scale: zona.pressed ? 0.96 : 1
        Behavior on scale { NumberAnimation { duration: zona.pressed ? 90 : 300; easing.type: zona.pressed || (typeof quieto !== "undefined" && quieto) ? Easing.OutQuad : Easing.OutBack; easing.overshoot: 2.2 } }
        color: "transparent"          // (1.7.9: sin clip: recortaba el resplandor en rectangulo) (1.7.8) vidrio liquido: verde el principal y las marcadas, claro los demas
        Vidrio { anchors.fill: parent; radio: parent.radius; tinte: (p.principal || p.marcada) ? "#FFFFFF" : "white"; tinteA: (p.principal || p.marcada) ? 0.85 : 0.06; brillo: "#FFFFFF"; brilloA: p.principal ? 0.5 : (p.marcada ? 0.3 : 0); filo: (p.principal || p.marcada) ? 1.0 : 0.8; encima: zona.containsMouse; apretado: zona.pressed }
        Gradient {
            id: verdeG
            GradientStop { position: 0; color: zona.containsMouse ? "#3BE3A0" : "#2BD08C" }
            GradientStop { position: 1; color: zona.containsMouse ? "#16A068" : "#118A57" }
        }
        Item {             // (1.7.9) el destello, recortado a la forma de la pastilla
            anchors.fill: parent
            visible: p.principal
            layer.enabled: p.principal
            layer.effect: MultiEffect { maskEnabled: true; maskSource: formaP }
        Rectangle {        // el destello que cruza el boton principal
            visible: p.principal
            width: p.height * 0.9; height: p.height * 2.4; y: -p.height * 0.7; rotation: 20
            gradient: Gradient { orientation: Gradient.Horizontal
                GradientStop { position: 0; color: Qt.rgba(1, 1, 1, 0) }
                GradientStop { position: 0.5; color: Qt.rgba(1, 1, 1, 0.32) }
                GradientStop { position: 1; color: Qt.rgba(1, 1, 1, 0) } }
            SequentialAnimation on x { running: raiz.abierto && (p.principal) && (typeof quieto === "undefined" || !quieto); loops: Animation.Infinite
                PauseAnimation { duration: 900 }
                NumberAnimation { from: -p.height * 1.5; to: p.width + p.height; duration: 1100; easing.type: Easing.InOutQuad }
                PauseAnimation { duration: 1800 } }
        }
        }
        Item { id: formaP; anchors.fill: parent; layer.enabled: true; visible: false
            Rectangle { anchors.fill: parent; radius: p.radius } }
        Row {
            anchors.centerIn: parent
            spacing: px(14)
            Image {
                visible: p.marcada && !p.principal
                anchors.verticalCenter: parent.verticalCenter
                width: px(30); height: width
                source: "image://icono/palomita/04150D/" + width
                sourceSize: Qt.size(width * 4, height * 4)
            }
            Text {
                id: t
                anchors.verticalCenter: parent.verticalCenter
                text: p.texto
                color: (p.principal || p.marcada) ? "#04150D" : "white"      // (1.7.8) oscuro sobre el vidrio verde
                font.family: raiz.familia; font.pixelSize: p.chica ? px(30) : px(34)
                font.weight: (p.principal || p.marcada) ? Font.ExtraBold : Font.DemiBold
            }
        }
        MouseArea { id: zona; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: p.clic() }
    }

    // (1-dic, 1.9.28, la persona: «cuando suelto una plantilla de muestra, que tenga animación de que la está
    // analizando y que queda lista para usar en mi proyecto, ya sea vertical u horizontal») La plantilla en SU formato
    // (9:16 o 16:9) con sus propios cuadros pasando y un escaner encima; debajo sus cortes van apareciendo en una mini
    // linea de tiempo; a un lado los pasos (plantilla_ref.PASOS_PREPARAR). Al terminar el marco se pone verde con el
    // sello «Lista para tu proyecto». datos = {pasos, actual, detalle, fin, error, cuadros: [url], vertical, nombre}
    Component {
        id: formaPreparando
        Item {
            id: fp
            readonly property var d: raiz.datos || ({})
            readonly property bool vertical: d.vertical === true
            readonly property bool fin: d.fin === true
            readonly property bool mal: (d.error || "") !== ""
            readonly property var cuadros: d.cuadros || []
            readonly property int nPasos: (d.pasos || []).length
            readonly property int actual: d.actual || 0
            readonly property bool vivo: raiz.abierto && !raiz._quieto
            readonly property real altoVista: px(520)
            readonly property real anchoVista: vertical ? altoVista * 9 / 16 : px(600)
            readonly property real altoMarco: vertical ? altoVista : anchoVista * 9 / 16
            width: parent.width
            height: Math.max(altoMarco + px(110), columnaPasos.height + px(20))
            // el cuadro que se ve: pasan uno tras otro
            property int cual: 0
            Timer { interval: 650; repeat: true; running: fp.vivo && fp.cuadros.length > 1 && !fp.fin
                onTriggered: fp.cual = (fp.cual + 1) % fp.cuadros.length }
            property real barrido: 0
            NumberAnimation on barrido { running: fp.vivo && !fp.fin; loops: Animation.Infinite; from: 0; to: 1; duration: 1800
                easing.type: Easing.InOutSine }

            // ---- la plantilla en su formato
            Item {
                id: vista
                x: (parent.width - (vista.width + px(56) + columnaPasos.width)) / 2
                width: fp.anchoVista; height: fp.altoMarco + px(90)
                Rectangle {
                    id: marco
                    width: fp.anchoVista; height: fp.altoMarco
                    radius: px(26); clip: true
                    color: "#111213"
                    border.width: px(4)
                    border.color: fp.mal ? "#E5534B" : fp.fin ? "#FFFFFF" : Qt.rgba(226 / 255, 176 / 255, 79 / 255, 0.8)
                    Behavior on border.color { ColorAnimation { duration: 400 } }
                    Repeater {
                        model: fp.cuadros.length
                        Image {
                            anchors.fill: parent; anchors.margins: px(4)
                            source: fp.cuadros[index]
                            fillMode: Image.PreserveAspectCrop
                            asynchronous: true
                            sourceSize.width: px(640)
                            opacity: index === fp.cual ? 1 : 0
                            Behavior on opacity { NumberAnimation { duration: 380; easing.type: Easing.OutCubic } }
                        }
                    }
                    // sin cuadros todavia: el formato
                    Text {
                        anchors.centerIn: parent
                        visible: fp.cuadros.length === 0
                        text: fp.vertical ? "9:16" : "16:9"
                        color: Qt.rgba(1, 1, 1, 0.35); font.family: raiz.familia; font.pixelSize: px(60); font.weight: Font.Bold
                    }
                    // el escaner baja (vertical) o cruza (horizontal)
                    Rectangle {
                        visible: !fp.fin
                        readonly property bool baja: fp.vertical
                        width: baja ? parent.width : px(120)
                        height: baja ? px(120) : parent.height
                        x: baja ? 0 : fp.barrido * (parent.width + width) - width
                        y: baja ? fp.barrido * (parent.height + height) - height : 0
                        gradient: Gradient {
                            orientation: fp.vertical ? Gradient.Vertical : Gradient.Horizontal
                            GradientStop { position: 0; color: Qt.rgba(1, 1, 1, 0) }
                            GradientStop { position: 0.5; color: Qt.rgba(1, 1, 1, 0.30) }
                            GradientStop { position: 1; color: Qt.rgba(1, 1, 1, 0) }
                        }
                    }
                    // al terminar: un velo y el sello
                    Rectangle {
                        anchors.fill: parent
                        color: fp.mal ? Qt.rgba(229 / 255, 83 / 255, 75 / 255, 0.25) : Qt.rgba(1, 1, 1, 0.22)
                        opacity: fp.fin ? 1 : 0
                        Behavior on opacity { NumberAnimation { duration: 450 } }
                    }
                    Rectangle {
                        anchors.centerIn: parent
                        width: px(150); height: width; radius: width / 2
                        color: fp.mal ? "#E5534B" : "#FFFFFF"
                        scale: fp.fin ? 1 : 0
                        Behavior on scale { NumberAnimation { duration: 480; easing.type: Easing.OutBack; easing.overshoot: 1.8 } }
                        Image { anchors.centerIn: parent; width: parent.width * 0.56; height: width
                            source: fp.mal ? "image://icono/x/FFFFFF/" + Math.round(width) : "image://icono/check/FFFFFF/" + Math.round(width)
                            sourceSize: Qt.size(width * 4, height * 4) }
                    }
                }
                // esquinas doradas del visor
                Repeater {
                    model: 4
                    Item {
                        readonly property bool der: index % 2 === 1
                        readonly property bool baj: index > 1
                        x: der ? marco.width - width + px(10) : -px(10); y: baj ? marco.height - height + px(10) : -px(10)
                        width: px(40); height: width
                        opacity: fp.fin ? 0 : 1
                        Behavior on opacity { NumberAnimation { duration: 300 } }
                        Rectangle { x: parent.der ? parent.width - width : 0; y: parent.baj ? parent.height - height : 0
                            width: parent.width; height: px(5); radius: height / 2; color: "#E2B04F" }
                        Rectangle { x: parent.der ? parent.width - width : 0; y: parent.baj ? parent.height - height : 0
                            width: px(5); height: parent.height; radius: width / 2; color: "#E2B04F" }
                    }
                }
                // la mini linea de tiempo: los cortes van apareciendo
                Item {
                    id: cortes
                    y: marco.height + px(28)
                    width: marco.width; height: px(36)
                    readonly property real visto: fp.fin ? 1 : Math.min(1, (fp.actual + fp.barrido) / Math.max(1, fp.nPasos - 1))
                    Rectangle { anchors.verticalCenter: parent.verticalCenter; width: parent.width; height: px(8); radius: height / 2
                        color: Qt.rgba(1, 1, 1, 0.12) }
                    Rectangle { anchors.verticalCenter: parent.verticalCenter; width: parent.width * cortes.visto; height: px(8); radius: height / 2
                        color: fp.fin ? "#FFFFFF" : "#E2B04F" }
                    Repeater {
                        model: 16
                        Rectangle {
                            readonly property real fx: (index + 0.5) / 16 + 0.018 * Math.sin(index * 2.3)
                            x: fx * cortes.width - width / 2
                            anchors.verticalCenter: parent.verticalCenter
                            width: px(4); height: px(30); radius: width / 2
                            color: "#F7FAFA"
                            scale: fx <= cortes.visto ? 1 : 0
                            Behavior on scale { NumberAnimation { duration: 260; easing.type: Easing.OutBack; easing.overshoot: 2 } }
                        }
                    }
                }
            }

            // ---- los pasos
            Column {
                id: columnaPasos
                x: vista.x + vista.width + px(56)
                width: px(500)
                anchors.verticalCenter: parent.verticalCenter
                spacing: px(18)
                Row {
                    spacing: px(14)
                    Rectangle {
                        anchors.verticalCenter: parent.verticalCenter
                        width: textoFormato.implicitWidth + px(34); height: px(50); radius: height / 2
                        color: Qt.rgba(226 / 255, 176 / 255, 79 / 255, 0.18)
                        border.width: 1; border.color: Qt.rgba(226 / 255, 176 / 255, 79 / 255, 0.6)
                        Text { id: textoFormato; anchors.centerIn: parent
                            text: fp.vertical ? "Vertical 9:16" : "Horizontal 16:9"
                            color: "#F3D58C"; font.family: raiz.familia; font.pixelSize: px(26); font.weight: Font.DemiBold }
                    }
                    Text {
                        anchors.verticalCenter: parent.verticalCenter
                        width: columnaPasos.width - textoFormato.implicitWidth - px(60); elide: Text.ElideRight
                        readonly property string n: fp.d.nombre || ""
                        text: n ? n.charAt(0) + n.slice(1).toLowerCase() : ""
                        color: "#B9C6C9"; font.family: raiz.familia; font.pixelSize: px(26)
                    }
                }
                Repeater {
                    model: fp.nPasos
                    Item {
                        id: filaP
                        readonly property bool hecho: index < fp.actual || (fp.fin && !fp.mal)
                        readonly property bool ahora: index === fp.actual && !hecho
                        width: columnaPasos.width; height: px(56)
                        opacity: hecho || ahora ? 1 : 0.5
                        Behavior on opacity { NumberAnimation { duration: 300 } }
                        onHechoChanged: if (hecho && !raiz._quieto) popBola.restart()
                        Rectangle {
                            id: bola
                            anchors.verticalCenter: parent.verticalCenter
                            width: px(40); height: width; radius: width / 2
                            color: filaP.hecho ? "#FFFFFF" : filaP.ahora && fp.mal ? "#5A1E1E" : "transparent"
                            border.width: filaP.hecho ? 0 : px(4)
                            border.color: filaP.ahora ? Qt.rgba(226 / 255, 176 / 255, 79 / 255, 0.35) : Qt.rgba(150 / 255, 165 / 255, 175 / 255, 0.5)
                            Behavior on color { ColorAnimation { duration: 300 } }
                            SequentialAnimation on scale { id: popBola; running: false
                                NumberAnimation { to: 1.25; duration: 140; easing.type: Easing.OutQuad }
                                NumberAnimation { to: 1.0; duration: 240; easing.type: Easing.OutBack; easing.overshoot: 1.6 } }
                            Image { anchors.centerIn: parent; visible: filaP.hecho; width: parent.width * 0.62; height: width
                                source: "image://icono/check/FFFFFF/" + Math.round(width); sourceSize: Qt.size(width * 4, height * 4) }
                            Shape {
                                anchors.fill: parent
                                visible: filaP.ahora && !fp.mal
                                RotationAnimation on rotation { running: filaP.ahora && fp.vivo; loops: Animation.Infinite; from: 0; to: 360; duration: 1100 }
                                ShapePath { strokeColor: "#E2B04F"; strokeWidth: px(4); fillColor: "transparent"; capStyle: ShapePath.RoundCap
                                    PathAngleArc { centerX: bola.width / 2; centerY: bola.height / 2; radiusX: bola.width / 2 - px(2); radiusY: bola.width / 2 - px(2)
                                        startAngle: 0; sweepAngle: 100 } }
                            }
                        }
                        Text {
                            x: bola.width + px(20); anchors.verticalCenter: parent.verticalCenter
                            width: parent.width - x; elide: Text.ElideRight
                            text: (fp.d.pasos || [])[index] || ""
                            color: filaP.ahora ? "#F3D58C" : filaP.hecho ? "#E6EEF0" : "#9DB0B6"
                            font.family: raiz.familia; font.pixelSize: px(30); font.weight: filaP.ahora ? Font.DemiBold : Font.Normal
                        }
                    }
                }
                Text {
                    width: columnaPasos.width; elide: Text.ElideRight
                    text: fp.mal ? fp.d.error : fp.fin ? "Lista para tu proyecto " + (fp.vertical ? "vertical" : "horizontal") : (fp.d.detalle || "")
                    color: fp.mal ? "#FF8A80" : fp.fin ? "#4ADE9A" : "#B9C6C9"
                    font.family: raiz.familia; font.pixelSize: px(28); font.weight: fp.fin ? Font.DemiBold : Font.Normal
                }
            }
        }
    }

    // Tráiler: (1.8.5, la persona: «horizontal o vertical o ambos») las dos filas a la vista, cada una con sus
    // duraciones; se pueden marcar en las dos. datos.vacio_ok: con plantillas elegidas se puede dejar sin tráiler.
    Component {
        id: formaTrailer
        Column {
            spacing: px(30)
            // (1.9.33, la persona: «en horizontales ya tiene la opción de editar en automático, que selecciono el tipo, o
            // editar con plantilla, que ya depende el tiempo de la plantilla seleccionada») con datos.plantillas, arriba
            // los dos modos: «Automático» (las duraciones) o «Con plantilla» (tus plantillas, con lo que duran y pesan)
            // (2-dic, la persona: «no puedo seleccionar ambas cosas, plantilla y el armado») se marcan uno o los dos
            // (modo «ambos»: las duraciones del programa Y las plantillas elegidas); nunca ninguno
            Row {
                visible: (raiz.datos.plantillas || []).length > 0
                anchors.horizontalCenter: parent.horizontalCenter
                spacing: px(14)
                Repeater {
                    model: [["auto", "Automático"], ["plantilla", "Con plantilla"]]
                    Pastilla { chica: true; width: px(280); texto: modelData[1]
                        marcada: (raiz.resultado.modo || "auto") === modelData[0] || raiz.resultado.modo === "ambos"
                        onClic: {
                            var m = raiz.resultado.modo || "auto"
                            var a = m !== "plantilla", p = m !== "auto"
                            if (modelData[0] === "auto") a = !a; else p = !p
                            if (!a && !p) return
                            var r = Object.assign({}, raiz.resultado)
                            r.modo = a && p ? "ambos" : (a ? "auto" : "plantilla")
                            raiz.resultado = r
                        } }
                }
            }
            Text {
                visible: (raiz.datos.plantillas || []).length > 0
                anchors.horizontalCenter: parent.horizontalCenter
                text: raiz.resultado.modo === "ambos" ? "Las dos: el programa edita a tu duración y, además, salen tus plantillas."
                      : (raiz.resultado.modo || "auto") === "plantilla" ? "Sale como tu plantilla: su duración, sus cortes y su música."
                                                                        : "El programa edita solo, a la duración que marques."
                color: "#9DB0B6"; font.family: raiz.familia; font.pixelSize: px(25)
            }
            // las plantillas (modo «Con plantilla» o «ambos»): portada, nombre, lo que dura y lo que pesa; una o varias
            Flow {
                visible: (raiz.resultado.modo || "auto") !== "auto"
                width: Math.min(px(980), (px(300) + px(16)) * Math.max(1, (raiz.datos.plantillas || []).length))
                anchors.horizontalCenter: parent.horizontalCenter
                spacing: px(16)
                Repeater {
                    model: raiz.datos.plantillas || []
                    Rectangle {
                        id: tp
                        readonly property bool marcada: (raiz.resultado.pl || []).indexOf(modelData[0]) >= 0
                        width: px(300); height: px(268); radius: px(22)
                        color: Qt.rgba(1, 1, 1, zp.containsMouse ? 0.07 : 0.04)
                        border.width: marcada ? px(3) : 1
                        border.color: marcada ? "#FFFFFF" : Qt.rgba(1, 1, 1, 0.12)
                        Behavior on border.color { ColorAnimation { duration: 180 } }
                        scale: zp.pressed ? 0.97 : 1
                        Behavior on scale { NumberAnimation { duration: 160; easing.type: Easing.OutCubic } }
                        Rectangle {
                            id: miniT
                            x: px(14); y: px(14); width: parent.width - px(28); height: Math.round(width * 9 / 16)
                            radius: px(12); color: "#161718"; clip: true
                            Image { anchors.fill: parent; source: modelData[3] || ""; fillMode: Image.PreserveAspectCrop
                                asynchronous: true; sourceSize.width: 480 }
                        }
                        Rectangle {
                            x: parent.width - width - px(22); y: px(22); width: px(40); height: width; radius: width / 2
                            color: "#FFFFFF"; scale: tp.marcada ? 1 : 0
                            Behavior on scale { NumberAnimation { duration: 260; easing.type: Easing.OutBack; easing.overshoot: 2.2 } }
                            Image { anchors.centerIn: parent; width: px(24); height: width
                                source: "image://icono/palomita/0B0D0E/" + width; sourceSize: Qt.size(width * 4, height * 4) }
                        }
                        Text { x: px(16); y: miniT.y + miniT.height + px(12); width: parent.width - px(32); elide: Text.ElideRight
                            text: modelData[1]; color: "#FFFFFF"
                            font.family: raiz.familia; font.pixelSize: px(26); font.weight: Font.DemiBold }
                        Text { x: px(16); y: miniT.y + miniT.height + px(48); width: parent.width - px(32); elide: Text.ElideRight
                            text: modelData[2]; color: "#9DB0B6"; font.family: raiz.familia; font.pixelSize: px(23) }
                        MouseArea { id: zp; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor
                            onClicked: {
                                var r = Object.assign({}, raiz.resultado)
                                var l = (r.pl || []).slice(), i = l.indexOf(modelData[0])
                                if (i >= 0) { if (l.length > 1) l.splice(i, 1) } else l.push(modelData[0])
                                r.pl = l
                                raiz.resultado = r
                            } }
                    }
                }
            }
            Repeater {
                // (1.9.33, la persona: «aquí solo deben salir las horizontales, lo que dura y el peso que va a tener»)
                // datos.solo = "h" o "v": solo esa fila
                model: [["h", "Horizontal", "pantalla y YouTube"], ["v", "Vertical", "celular, 9:16"]].filter(
                    function (f) { return !raiz.datos.solo || f[0] === raiz.datos.solo })
                Column {
                    id: filaF
                    visible: (raiz.resultado.modo || "auto") !== "plantilla"      // (2-dic) también en «ambos»
                    readonly property string lista: modelData[0]
                    readonly property int cuantas: (raiz.resultado[lista] || []).length
                    anchors.horizontalCenter: parent.horizontalCenter
                    spacing: px(14)
                    Row {
                        anchors.horizontalCenter: parent.horizontalCenter
                        spacing: px(14)
                        Text { text: modelData[1]; color: filaF.cuantas ? "#FFFFFF" : "white"
                            Behavior on color { ColorAnimation { duration: 200; easing.type: Easing.OutCubic } }
                            font.family: raiz.familia; font.pixelSize: px(32); font.weight: Font.Bold }
                        Text { anchors.baseline: parent.children[0].baseline; text: "· " + modelData[2]; color: "#9DB0B6"
                            font.family: raiz.familia; font.pixelSize: px(26) }
                    }
                    Row {
                        anchors.horizontalCenter: parent.horizontalCenter
                        spacing: px(12)
                        Repeater {
                            model: raiz.datos.versiones || []
                            // (1-dic, la persona: «que lo muestre el programa a la hora de armar») debajo de cada
                            // duracion, lo que pesara el video terminado (motor.gb_video)
                            Column {
                                spacing: px(6)
                                Pastilla {
                                    chica: true
                                    width: px(176)          // las cuatro caben dentro de la tarjeta
                                    texto: modelData[1]
                                    marcada: (raiz.resultado[filaF.lista] || []).indexOf(modelData[0]) >= 0
                                    onClic: {
                                        var r = Object.assign({}, raiz.resultado)   /* una copia: el mismo objeto no avisa del cambio */
                                        var lista = filaF.lista
                                        var l = (r[lista] || []).slice()
                                        var i = l.indexOf(modelData[0])
                                        var total = l.length + ((r[lista === "h" ? "v" : "h"] || []).length)
                                        if (i >= 0) { if (raiz.datos.vacio_ok || total > 1) l.splice(i, 1) }
                                        else l.push(modelData[0])
                                        r[lista] = l
                                        raiz.resultado = r
                                    }
                                }
                                Text {
                                    anchors.horizontalCenter: parent.horizontalCenter
                                    visible: modelData.length > 2
                                    text: (filaF.lista === "v" && modelData.length > 3) ? modelData[3]
                                          : modelData.length > 2 ? modelData[2] : ""
                                    color: "#9DB0B6"
                                    font.family: raiz.familia; font.pixelSize: px(24)
                                }
                            }
                        }
                    }
                }
            }
        }
    }

    // Nombre: el tipo de evento y el nombre. (1.9.42, la persona: «solo deja boda o XV años, mejora más la interfaz»)
    // dos tarjetas grandes (icono, nombre y para quién), el campo con su rótulo según el tipo y cómo se llamará el video
    Component {
        id: formaNombre
        Column {
            id: fn
            spacing: px(22)
            readonly property var claves: raiz.datos.claves || ["xv", "boda"]
            readonly property string clave: claves[raiz.resultado.tipo_i || 0] || "xv"
            readonly property var info: ({
                "xv": { "icono": "brillo", "sub": "La quinceañera", "rotulo": "Nombre de la quinceañera",
                        "ejemplo": "Valeria", "sin": "MIS XV" },
                "boda": { "icono": "anillo", "sub": "Los novios", "rotulo": "Nombres de los novios",
                          "ejemplo": "Ana y Luis", "sin": "MI BODA" } })
            readonly property var yo: info[clave] || info["xv"]
            readonly property int cuantos: Math.max(1, (raiz.datos.tipos || []).length)
            Row {
                width: parent.width
                spacing: px(18)
                Repeater {
                    model: raiz.datos.tipos || []
                    Rectangle {
                        id: tt
                        readonly property bool marcada: (raiz.resultado.tipo_i || 0) === index
                        readonly property var su: fn.info[fn.claves[index]] || fn.info["xv"]
                        width: (fn.width - px(18) * (fn.cuantos - 1)) / fn.cuantos
                        height: px(168); radius: px(30)
                        color: marcada ? Qt.rgba(0.89, 0.69, 0.31, zt.containsMouse ? 0.20 : 0.15)
                                       : Qt.rgba(1, 1, 1, zt.containsMouse ? 0.08 : 0.04)
                        border.width: marcada ? px(3) : Math.max(1, px(2))
                        border.color: marcada ? "#E2B04F" : Qt.rgba(1, 1, 1, zt.containsMouse ? 0.28 : 0.14)
                        Behavior on color { ColorAnimation { duration: 200 } }
                        Behavior on border.color { ColorAnimation { duration: 200 } }
                        scale: zt.pressed ? 0.97 : 1
                        Behavior on scale { NumberAnimation { duration: zt.pressed ? 90 : 280; easing.type: zt.pressed ? Easing.OutQuad : Easing.OutBack; easing.overshoot: 1.6 } }
                        Rectangle {           // el círculo del icono
                            id: circ
                            x: px(28); anchors.verticalCenter: parent.verticalCenter
                            width: px(92); height: width; radius: width / 2
                            color: tt.marcada ? "#E2B04F" : Qt.rgba(1, 1, 1, 0.08)
                            Behavior on color { ColorAnimation { duration: 200 } }
                            Image { anchors.centerIn: parent; width: px(50); height: width; smooth: true
                                source: "image://icono/" + tt.su.icono + "/" + (tt.marcada ? "1A1407" : "FFFFFF") + "/" + Math.round(width)
                                sourceSize: Qt.size(width * 2, height * 2) }
                        }
                        Column {
                            anchors.left: circ.right; anchors.leftMargin: px(24)
                            anchors.right: parent.right; anchors.rightMargin: px(20)
                            anchors.verticalCenter: parent.verticalCenter
                            spacing: px(4)
                            Text { text: modelData; color: "white"; font.family: raiz.familia; font.pixelSize: px(40)
                                font.weight: Font.Bold; elide: Text.ElideRight; width: parent.width }
                            Text { text: tt.su.sub; color: Qt.rgba(1, 1, 1, tt.marcada ? 0.78 : 0.5)
                                font.family: raiz.familia; font.pixelSize: px(26); elide: Text.ElideRight; width: parent.width }
                        }
                        Rectangle {           // la palomita de la elegida
                            anchors.right: parent.right; anchors.top: parent.top
                            anchors.rightMargin: px(16); anchors.topMargin: px(16)
                            width: px(38); height: width; radius: width / 2
                            color: "#E2B04F"
                            opacity: tt.marcada ? 1 : 0
                            scale: tt.marcada ? 1 : 0.4
                            Behavior on opacity { NumberAnimation { duration: 180 } }
                            Behavior on scale { NumberAnimation { duration: 260; easing.type: Easing.OutBack } }
                            Image { anchors.centerIn: parent; width: px(22); height: width
                                source: "image://icono/palomita/1A1407/" + Math.round(width); sourceSize: Qt.size(width * 3, height * 3) }
                        }
                        MouseArea {
                            id: zt
                            anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor
                            onClicked: { var r = Object.assign({}, raiz.resultado); r.tipo_i = index; raiz.resultado = r }
                        }
                    }
                }
            }
            Text {
                text: fn.yo.rotulo
                color: Qt.rgba(1, 1, 1, 0.62); font.family: raiz.familia; font.pixelSize: px(26)
                leftPadding: px(8)
            }
            Rectangle {
                width: parent.width; height: px(96)
                radius: px(28)
                color: Qt.rgba(1, 1, 1, campo.activeFocus ? 0.06 : 0.04)
                border.width: Math.max(1, px(2))
                border.color: campo.activeFocus ? "#E2B04F" : Qt.rgba(1, 1, 1, 0.18)
                Behavior on border.color { ColorAnimation { duration: 180 } }
                Behavior on color { ColorAnimation { duration: 180 } }
                TextInput {
                    id: campo
                    anchors.fill: parent; anchors.leftMargin: px(30); anchors.rightMargin: px(30)
                    verticalAlignment: TextInput.AlignVCenter
                    text: raiz.datos.nombre || ""
                    color: "white"; selectionColor: "#E2B04F"; selectedTextColor: "#1A1407"
                    font.family: raiz.familia; font.pixelSize: px(36)
                    clip: true
                    onTextEdited: { var r = Object.assign({}, raiz.resultado)   /* una copia: el mismo objeto no avisa del cambio */; r.nombre = text; raiz.resultado = r }
                    Keys.onReturnPressed: raiz.cerrar(raiz.primario)
                    Keys.onEscapePressed: raiz.cerrar(raiz.esc)
                    Component.onCompleted: forceActiveFocus()
                    Text { visible: !campo.text; anchors.verticalCenter: parent.verticalCenter
                        text: "Por ejemplo: " + fn.yo.ejemplo; color: Qt.rgba(1, 1, 1, 0.35)
                        font.family: raiz.familia; font.pixelSize: px(36) }
                }
            }
            Row {                 // cómo se llamará el video (rutas.nombre_entrega)
                spacing: px(12); leftPadding: px(8)
                Image { anchors.verticalCenter: parent.verticalCenter; width: px(30); height: width
                    source: "image://icono/pelicula/E2B04F/" + Math.round(width); sourceSize: Qt.size(width * 2, height * 2) }
                Text {
                    anchors.verticalCenter: parent.verticalCenter
                    readonly property string n: String(raiz.resultado.nombre || "").replace(/\s+/g, " ").trim().toUpperCase()
                    text: "Tu video se llamará  <b>TRAILER FINAL " + (n || fn.yo.sin) + "</b>"
                    textFormat: Text.StyledText
                    color: Qt.rgba(1, 1, 1, 0.7); font.family: raiz.familia; font.pixelSize: px(25)
                    width: fn.width - px(60); elide: Text.ElideRight
                }
            }
        }
    }

    // (1.9.12, la persona, con una captura de 22 pastillas «Descarga 4», «Plantilla 9»...: «no entiendo esto») Portadas:
    // cada plantilla con SU IMAGEN, su nombre y lo que dura; la que sale lleva marco verde y palomita, la que no, queda
    // apagada. Arriba dice cuantas salen y deja marcar todas o ninguna. datos.videos = [[valor, nombre, portada (url),
    // detalle]]; resultado.elegidos como en «videos».
    Component {
        id: formaPortadas
        Column {
            id: fp
            spacing: px(18)
            readonly property var lista: raiz.datos.videos || []
            readonly property var eleg: raiz.resultado.elegidos || []
            function poner(l) { var r = Object.assign({}, raiz.resultado); r.elegidos = l; raiz.resultado = r }
            Item {
                width: parent.width; height: px(64)
                Row {
                    anchors.verticalCenter: parent.verticalCenter; spacing: px(14)
                    Rectangle { anchors.verticalCenter: parent.verticalCenter; width: px(26); height: width; radius: width / 2
                        color: "#FFFFFF" }
                    Text { anchors.verticalCenter: parent.verticalCenter; color: "white"
                        text: fp.eleg.length === 0 ? "Ninguna sale todavía: toca las que quieras"
                              : fp.eleg.length === 1 ? "Sale 1 plantilla (1 video más)"
                              : "Salen " + fp.eleg.length + " de " + fp.lista.length + " (" + fp.eleg.length + " videos más)"
                        font.family: raiz.familia; font.pixelSize: px(32); font.weight: Font.DemiBold }
                }
                Row {
                    anchors.right: parent.right; anchors.verticalCenter: parent.verticalCenter; spacing: px(12)
                    Pastilla { chica: true; texto: "Todas"; onClic: fp.poner(fp.lista.map(function(x) { return x[0] })) }
                    Pastilla { chica: true; texto: "Ninguna"; onClic: fp.poner([]) }
                }
            }
            Flickable {
                id: rueda
                width: parent.width
                readonly property real sep: px(18)
                readonly property int columnas: Math.max(3, Math.min(7, Math.floor((width + sep) / (px(176) + sep))))
                readonly property real ancho: Math.floor((width - sep * (columnas - 1)) / columnas)
                readonly property real altoCelda: ancho * 16 / 9 * 0.78 + px(84)
                height: Math.min(rejilla.height, Math.max(altoCelda, Math.min(altoCelda * 2 + sep, raiz.height - px(840))))
                contentWidth: width; contentHeight: rejilla.height
                clip: true
                boundsBehavior: Flickable.StopAtBounds
                Flow {
                    id: rejilla
                    width: rueda.width; spacing: rueda.sep
                    Repeater {
                        model: fp.lista
                        Item {
                            id: celda
                            readonly property bool marcada: fp.eleg.indexOf(modelData[0]) >= 0
                            width: rueda.ancho; height: rueda.altoCelda
                            scale: zc.pressed ? 0.97 : 1
                            Behavior on scale { NumberAnimation { duration: 120; easing.type: Easing.OutCubic } }
                            Rectangle {
                                id: foto
                                width: parent.width; height: parent.height - px(84)
                                radius: px(22); color: "#0C1A22"; clip: true
                                border.width: celda.marcada ? px(5) : px(2)
                                border.color: celda.marcada ? "#FFFFFF" : Qt.rgba(1, 1, 1, zc.containsMouse ? 0.45 : 0.16)
                                Behavior on border.color { ColorAnimation { duration: 160 } }
                                Image {
                                    anchors.fill: parent; anchors.margins: parent.border.width
                                    source: modelData[2] || ""; asynchronous: true; fillMode: Image.PreserveAspectCrop
                                    sourceSize.width: 360
                                    opacity: celda.marcada ? 1 : (zc.containsMouse ? 0.75 : 0.42)
                                    Behavior on opacity { NumberAnimation { duration: 180; easing.type: Easing.OutCubic } }
                                }
                                Rectangle {          // la palomita de «sale»
                                    x: parent.width - width - px(12); y: px(12)
                                    width: px(46); height: width; radius: width / 2; color: "#FFFFFF"
                                    scale: celda.marcada ? 1 : 0.4; opacity: celda.marcada ? 1 : 0
                                    Behavior on scale { NumberAnimation { duration: 220; easing.type: Easing.OutBack; easing.overshoot: 2.0 } }
                                    Behavior on opacity { NumberAnimation { duration: 140 } }
                                    Image { anchors.centerIn: parent; width: parent.width * 0.6; height: width
                                        source: "image://icono/palomita/04150D/" + width; sourceSize: Qt.size(width * 4, height * 4) }
                                }
                            }
                            Text { y: foto.height + px(8); width: parent.width; horizontalAlignment: Text.AlignHCenter
                                text: modelData[1]; elide: Text.ElideRight
                                color: celda.marcada ? "white" : "#9DB0B6"
                                font.family: raiz.familia; font.pixelSize: px(27); font.weight: Font.DemiBold }
                            Text { y: foto.height + px(44); width: parent.width; horizontalAlignment: Text.AlignHCenter
                                text: modelData[3] || ""          // («Sale · » delante no cabia: la palomita y el verde ya lo dicen)
                                elide: Text.ElideRight
                                color: celda.marcada ? "#FFFFFF" : "#73858B"
                                font.family: raiz.familia; font.pixelSize: px(22) }
                            MouseArea {
                                id: zc; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor
                                onClicked: {
                                    var l = fp.eleg.slice(); var i = l.indexOf(modelData[0])
                                    if (i >= 0) l.splice(i, 1); else l.push(modelData[0])
                                    fp.poner(l)
                                }
                            }
                        }
                    }
                }
                // la barra de la rueda, a la vista si hay mas abajo
                Rectangle {
                    visible: rueda.contentHeight > rueda.height + 1
                    x: rueda.width - width; width: px(8); radius: width / 2; color: Qt.rgba(1, 1, 1, 0.35)
                    y: rueda.contentY + rueda.contentY / Math.max(1, rueda.contentHeight) * rueda.height
                    height: Math.max(px(40), rueda.height * rueda.height / Math.max(1, rueda.contentHeight))
                }
            }
            Text {
                visible: rueda.contentHeight > rueda.height + 1
                width: parent.width; horizontalAlignment: Text.AlignHCenter
                text: "Hay más abajo: usa la rueda"; color: "#73858B"
                font.family: raiz.familia; font.pixelSize: px(22)
            }
        }
    }

    // Videos: una pastilla por video (uno o varios)
    Component {
        id: formaVideos
        Flow {
            spacing: px(12)
            Repeater {
                model: raiz.datos.videos || []
                Pastilla {
                    chica: true
                    width: Math.max(implicitWidth, px(250))
                    texto: modelData[1]
                    marcada: (raiz.resultado.elegidos || []).indexOf(modelData[0]) >= 0
                    onClic: {
                        var r = Object.assign({}, raiz.resultado)   /* una copia: el mismo objeto no avisa del cambio y la pastilla no se marcaba */
                        var l = (r.elegidos || []).slice()
                        var i = l.indexOf(modelData[0])
                        if (raiz.datos.varios) { if (i >= 0) l.splice(i, 1); else l.push(modelData[0]) }
                        else l = [modelData[0]]
                        r.elegidos = l
                        raiz.resultado = r
                    }
                }
            }
        }
    }
}
