// (24-dic, mejora 2932, la persona: «mejora las animaciones») «SUELTA AQUÍ», con vida: al pasar una carpeta por encima, la ventana
// se oscurece y la tarjeta sube a su sitio; si se va sin soltar, se retira; y al soltarla se mete en la esmeralda del
// astrolabio, que la recibe con su onda (Astrolabio.recibir). Antes salía y se iba entera, en un cuadro. Todo va por dos valores
// que se pueden cortar a la mitad (`a`, cuánto se ve; `v`, el viaje): entrar y salir seguido no salta. La maneja
// barra_qml.SoltarQML; escondida no mueve nada.
import QtQuick
import QtQuick.Effects
import QtQuick.Shapes

Item {
    id: raiz
    property string familia: "Segoe UI"
    property real escala: 0.738
    property string titulo: ""
    property string texto: ""
    property real metaX: width / 2          // la esmeralda, en coordenadas de la ventana
    property real metaY: height / 2
    property real a: 0                      // cuánto se ve: 0 nada, 1 en su sitio
    property real v: 0                      // el viaje a la esmeralda
    property real aprieta: 1
    property real fase: 0                   // la carpeta que espera: la flecha cae y el halo respira

    readonly property bool _quieto: typeof quieto !== "undefined" && quieto
    readonly property bool viva: visible && a > 0 && !_quieto && !cae.running
    signal llego()                          // la tarjeta ya entró en la esmeralda
    signal fuera()                          // no se ve nada: Python esconde la pieza
    function px(n) { return Math.round(n * escala) }
    function seg(t, d, h) { return Math.max(0, Math.min(1, (t - d) / (h - d))) }

    function entrar() {
        cae.stop(); sale.stop(); aprieta = 1
        if (v > 0) { v = 0; a = 0 }
        entra.restart()
    }
    function salir() { if (!cae.running) { entra.stop(); sale.restart() } }
    function caer(x, y) {
        metaX = x; metaY = y
        entra.stop(); sale.stop()
        if (_quieto) { sale.restart(); llego() } else cae.restart()
    }

    NumberAnimation { id: entra; target: raiz; property: "a"; to: 1; duration: raiz._quieto ? 120 : 280; easing.type: Easing.OutQuint }
    SequentialAnimation { id: sale
        NumberAnimation { target: raiz; property: "a"; to: 0; duration: 140; easing.type: Easing.OutCubic }
        ScriptAction { script: raiz.fuera() } }
    SequentialAnimation { id: cae
        ParallelAnimation {                  // soltada a media entrada, termina de llegar mientras se aprieta
            NumberAnimation { target: raiz; property: "a"; to: 1; duration: 90; easing.type: Easing.OutQuad }
            NumberAnimation { target: raiz; property: "aprieta"; to: 0.965; duration: 90; easing.type: Easing.OutQuad } }
        ParallelAnimation {
            NumberAnimation { target: raiz; property: "v"; from: 0; to: 1; duration: 340; easing.type: Easing.InOutCubic }
            SequentialAnimation { PauseAnimation { duration: 270 } ScriptAction { script: raiz.llego() } } }
        ScriptAction { script: { raiz.a = 0; raiz.v = 0; raiz.aprieta = 1; raiz.fuera() } } }
    // (lo constante va parejo: sin curva)
    NumberAnimation on fase { running: raiz.viva; from: 0; to: 1; duration: 1600; loops: Animation.Infinite }

    Rectangle { anchors.fill: parent; color: "#03090D"; opacity: 0.76 * raiz.a * (1 - raiz.seg(raiz.v, 0.05, 0.85)) }
    MouseArea { anchors.fill: parent; onPressed: raiz.salir() }      // arrastrando no llega ningún clic: si llega uno, sobra

    // al caer, la tarjeta se RECOGE en su moneda (`junta`) y la moneda se mete en la esmeralda (VISTO: encoger la tarjeta entera
    // dejaba un bloque gris sobre ella en los últimos cuadros)
    readonly property real junta: { var u = seg(v, 0, 0.55); return u < 0.5 ? 2 * u * u : 1 - Math.pow(-2 * u + 2, 2) / 2 }
    readonly property real lado: px(texto === "" ? 176 : 136)     // (24-dic) sin explicación, el dibujo más grande y la tarjeta justa
    function mix(d, h, u) { return d + (h - d) * u }

    Item {
        id: tarjeta
        readonly property real anchoT: Math.min(raiz.texto === "" ? Math.max(300, px(520)) : Math.max(500, px(880)), raiz.width - 48)
        readonly property real altoT: cuerpo.implicitHeight + px(92)
        width: raiz.mix(anchoT, raiz.lado, raiz.junta); height: raiz.mix(altoT, raiz.lado, raiz.junta)
        readonly property real radio: Math.min(height / 2, raiz.mix(px(48), raiz.lado / 2, raiz.junta))
        x: (raiz.width - width) / 2 + (raiz.metaX - raiz.width / 2) * raiz.v
        y: (raiz.height - height) / 2 + (raiz.metaY - raiz.height / 2) * raiz.v + (raiz._quieto ? 0 : px(30) * (1 - raiz.a))
        scale: (raiz._quieto ? 1 : 0.955 + 0.045 * raiz.a) * raiz.aprieta * (1 - 0.62 * raiz.seg(raiz.v, 0.5, 1))
        opacity: raiz.a * (1 - raiz.seg(raiz.v, 0.84, 1))
        visible: opacity > 0.004
        readonly property real papel: 1 - raiz.seg(raiz.v, 0.28, 0.6)        // el fondo y el filo, que se van al recogerse

        RectangularShadow {                  // la luz de la tarjeta, que respira
            anchors.fill: parent; radius: tarjeta.radio; blur: px(90); spread: px(2)
            color: Qt.rgba(226 / 255, 176 / 255, 79 / 255, 0.13 + 0.07 * (0.5 - 0.5 * Math.cos(raiz.fase * 2 * Math.PI)))
        }
        Rectangle {
            anchors.fill: parent; radius: tarjeta.radio; opacity: tarjeta.papel
            gradient: Gradient {
                GradientStop { position: 0.0; color: Qt.rgba(43 / 255, 36 / 255, 22 / 255, 0.98) }
                GradientStop { position: 0.55; color: Qt.rgba(24 / 255, 21 / 255, 15 / 255, 0.98) }
                GradientStop { position: 1.0; color: Qt.rgba(15 / 255, 14 / 255, 12 / 255, 0.99) }
            }
        }
        // el filo respira y no camina (MEDIDO: un trazo que cambia en cada cuadro pide el doble, 115 por segundo a toda la ventana)
        Shape {
            anchors.fill: parent; preferredRendererType: Shape.CurveRenderer
            opacity: tarjeta.papel * (raiz._quieto ? 1 : 0.82 + 0.18 * Math.cos(raiz.fase * 2 * Math.PI))
            ShapePath {
                strokeColor: "#E2B04F"; strokeWidth: Math.max(1.4, px(3)); fillColor: "transparent"
                strokeStyle: ShapePath.DashLine; dashPattern: [5, 4]
                PathRectangle { x: 1; y: 1; width: tarjeta.width - 2; height: tarjeta.height - 2; radius: tarjeta.radio - 1 }
            }
        }
        Column {
            id: cuerpo
            anchors.horizontalCenter: parent.horizontalCenter; y: raiz.mix(px(46), 0, raiz.junta); width: tarjeta.anchoT - px(120); spacing: px(20)
            Item {
                id: icono
                anchors.horizontalCenter: parent.horizontalCenter; width: raiz.lado; height: width
                // la flecha cae de arriba y se apaga al entrar en la carpeta; la carpeta la siente
                readonly property real entrada: raiz._quieto ? 1 : 1 - Math.pow(1 - raiz.seg(raiz.fase, 0, 0.62), 3)
                readonly property real toque: raiz._quieto ? 0 : Math.sin(Math.PI * raiz.seg(raiz.fase, 0.5, 0.86))
                Rectangle { anchors.centerIn: parent; width: parent.width * (0.98 + 0.10 * icono.toque); height: width; radius: width / 2
                    color: Qt.rgba(226 / 255, 176 / 255, 79 / 255, 0.13 + 0.13 * icono.toque) }
                Rectangle { anchors.centerIn: parent; width: raiz.lado * 0.78 * (1 + 0.035 * icono.toque); height: width; radius: width / 2; color: "#E2B04F" }
                Image { width: Math.round(raiz.lado * 0.4); height: width; anchors.horizontalCenter: parent.horizontalCenter
                    y: parent.height * 0.41 + px(3) * icono.toque; smooth: true; mipmap: true
                    source: "image://icono/carpeta/1A1407/" + width; sourceSize: Qt.size(width * 4, height * 4) }
                Item {
                    id: flecha
                    width: raiz.lado * 0.22; height: raiz.lado * 0.206; anchors.horizontalCenter: parent.horizontalCenter
                    y: parent.height * (0.10 + 0.15 * icono.entrada)     // la punta llega a la boca de la carpeta, sin pisarla
                    opacity: raiz._quieto ? 1 : raiz.seg(raiz.fase, 0, 0.12) * (1 - raiz.seg(raiz.fase, 0.56, 0.74))
                    readonly property real g: Math.max(2, raiz.lado * 0.037)
                    Rectangle { x: (parent.width - width) / 2; width: flecha.g; height: parent.height; radius: width / 2; color: "#1A1407" }
                    Rectangle { x: (parent.width - width) / 2; y: parent.height - height; width: flecha.g; height: raiz.lado * 0.11; radius: width / 2
                        color: "#1A1407"; transformOrigin: Item.Bottom; rotation: 45 }
                    Rectangle { x: (parent.width - width) / 2; y: parent.height - height; width: flecha.g; height: raiz.lado * 0.11; radius: width / 2
                        color: "#1A1407"; transformOrigin: Item.Bottom; rotation: -45 }
                }
            }
            Text { width: parent.width; horizontalAlignment: Text.AlignHCenter; wrapMode: Text.WordWrap; text: qsTr(raiz.titulo); color: "white"; opacity: 1 - raiz.seg(raiz.v, 0, 0.16)
                font.family: raiz.familia; font.pixelSize: Math.max(20, px(37)); font.weight: Font.Bold }
            Text { width: parent.width; horizontalAlignment: Text.AlignHCenter; wrapMode: Text.WordWrap; text: qsTr(raiz.texto); color: "#C9C3B8"
                visible: raiz.texto !== ""; opacity: 1 - raiz.seg(raiz.v, 0, 0.12)
                font.family: raiz.familia; font.pixelSize: Math.max(13, px(23)); lineHeight: 1.12 }
        }
    }
}
