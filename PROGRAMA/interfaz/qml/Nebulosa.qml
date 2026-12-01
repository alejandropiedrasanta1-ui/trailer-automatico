// (1.7.7) Fondo vivo del programa: la nebulosa esmeralda (nebulosa.frag) en la tarjeta de video.
// La ventana (Python) pone «cuadros» (30 en uso, 10 sin foco, 0 minimizada). A resolucion completa: a media las
// estrellas de un pixel se borraban (visto en la captura) y a 30 cuadros la tarjeta casi no lo nota.
// (1.9.29, 1-dic, la persona eligio la propuesta 5 del Inicio «con fondo animado y fotos de boda de internet
// bonitas… bodas y xv») En el INICIO, encima de la nebulosa, un MOSAICO de fotos de bodas y XV (recursos/inicio_fotos,
// Unsplash con licencia libre) en columnas inclinadas que suben y bajan muy despacio, oscurecido y con una viñeta en
// el centro para que el astrolabio y los textos se lean. Lo mueve el mismo reloj por tiempo (va al ritmo de
// «cuadros»: 30 en uso, 10 sin foco, 0 minimizada o con «menos movimiento»); «fotosQuietas» (modo liviano) lo deja
// quieto. Python pone «fotos» (urls), «vineta» (url) y «enInicio» (se funde al entrar y salir del Inicio).
import QtQuick

Item {
    id: raiz
    property int cuadros: 30
    property real brillo: 1.0
    property real tiempo: 0
    property var fotos: []
    property string vineta: ""
    property bool enInicio: false
    property bool fotosQuietas: false

    ShaderEffect {
        anchors.fill: parent
        property real t: raiz.tiempo
        property real aspecto: raiz.height > 0 ? raiz.width / raiz.height : 1.6
        property real brillo: raiz.brillo
        fragmentShader: "nebulosa.frag.qsb"
    }

    // ---------------------------------------------------------------- el mosaico de fotos del Inicio
    Item {
        id: mosaico
        anchors.fill: parent
        opacity: raiz.enInicio && raiz.fotos.length > 0 ? 1 : 0
        visible: opacity > 0.005
        Behavior on opacity { NumberAnimation { duration: 900; easing.type: Easing.InOutCubic } }
        readonly property int columnas: Math.max(7, Math.min(11, Math.round(width / 170)))
        readonly property real hueco: Math.max(8, Math.round(width * 0.009))
        // el tiempo del mosaico: quieto en modo liviano (y con «menos movimiento» el reloj ya no corre)
        property real t: 0
        Connections { target: raiz; function onTiempoChanged() { if (!raiz.fotosQuietas && mosaico.visible) mosaico.t = raiz.tiempo } }

        Item {
            id: lienzo
            width: parent.width * 1.32; height: parent.height * 1.7
            anchors.centerIn: parent
            rotation: -7
            readonly property real anchoCol: (width - mosaico.hueco * (mosaico.columnas - 1)) / mosaico.columnas
            Repeater {
                model: mosaico.columnas
                Item {
                    id: col
                    readonly property int c: index
                    x: c * (lienzo.anchoCol + mosaico.hueco)
                    width: lienzo.anchoCol; height: lienzo.height
                    // sus fotos: una de cada «columnas», empezando en la suya (cada columna, otras fotos)
                    readonly property var mias: {
                        var r = [], n = raiz.fotos.length
                        for (var i = c; i < n; i += mosaico.columnas) r.push(raiz.fotos[i])
                        for (var j = 0; r.length < 4 && n > 0; j++) r.push(raiz.fotos[(c * 5 + j * 3) % n])
                        return r
                    }
                    // las pares suben y las nones bajan, cada una a su paso (px por segundo)
                    readonly property real paso: lienzo.height * (0.010 + 0.004 * (c % 3))
                    readonly property bool baja: c % 2 === 1
                    // una vuelta = la lista una vez (va dos veces seguidas: el corte no se ve)
                    readonly property real vuelta: (pila.implicitHeight + mosaico.hueco) / 2
                    readonly property real recorrido: vuelta > 0 ? (mosaico.t * paso + c * 211) % vuelta : 0
                    Column {
                        id: pila
                        spacing: mosaico.hueco
                        y: col.baja ? col.recorrido - col.vuelta : -col.recorrido
                        Repeater {
                            model: col.mias.concat(col.mias)
                            Image {
                                width: lienzo.anchoCol
                                height: implicitWidth > 0 ? Math.round(width * implicitHeight / implicitWidth) : Math.round(width * 1.25)
                                source: modelData
                                asynchronous: true
                                fillMode: Image.PreserveAspectCrop
                                smooth: true
                                opacity: status === Image.Ready ? 1 : 0
                                Behavior on opacity { NumberAnimation { duration: 600; easing.type: Easing.OutCubic } }
                            }
                        }
                    }
                }
            }
        }
        // oscurecido parejo (las fotos acompañan, no compiten) y la viñeta del centro (astrolabio y textos)
        Rectangle { anchors.fill: parent; color: Qt.rgba(3 / 255, 8 / 255, 9 / 255, 0.56) }
        Image {
            visible: raiz.vineta !== ""
            source: raiz.vineta
            width: parent.width * 1.05; height: parent.height * 1.25
            anchors.centerIn: parent; anchors.verticalCenterOffset: parent.height * 0.04
            fillMode: Image.Stretch; smooth: true
        }
        // arriba, bajo la barra de pestañas, mas oscuro
        Rectangle {
            width: parent.width; height: parent.height * 0.16
            gradient: Gradient {
                GradientStop { position: 0.0; color: Qt.rgba(3 / 255, 8 / 255, 9 / 255, 0.85) }
                GradientStop { position: 1.0; color: Qt.rgba(3 / 255, 8 / 255, 9 / 255, 0) }
            }
        }
    }

    // por TIEMPO, no por pasos: el mismo movimiento a 10 o a 30 cuadros
    property double _ultimo: 0
    Timer {
        interval: raiz.cuadros > 0 ? Math.round(1000 / raiz.cuadros) : 1000
        running: raiz.cuadros > 0 && raiz.visible
        repeat: true
        onTriggered: {
            var ahora = Date.now()
            if (raiz._ultimo > 0)
                raiz.tiempo += Math.min(0.2, (ahora - raiz._ultimo) / 1000)
            raiz._ultimo = ahora
        }
        onRunningChanged: raiz._ultimo = 0
    }
}
