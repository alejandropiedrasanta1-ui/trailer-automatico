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
    // (1.9.33, la persona: «al arrancar la página de inicio siempre inicia de negro y luego se pone el collage; debe
    // arrancar con el collage de una vez») cuantas columnas ya cargaron: Python muestra esta tarjeta SOLO cuando estan
    // todas (antes se veia su fondo negro y el mosaico entraba despues); debajo, la ventana ya pinta la foto del mosaico
    property int listas: 0
    readonly property bool fotosListas: fotos.length > 0 && listas >= fotos.length
    property bool yaVisto: false
    // (2-dic, MEDIDO grabando la ventana: al aparecer, la luz bajaba de 45 a 30 y tardaba 0,5 s en volver) yaVisto
    // encendía el fundido en el MISMO cambio que pone la opacidad a 1: el mosaico entraba fundiéndose desde oscuro en
    // vez de aparecer de golpe encima de la misma foto. Ahora el fundido se enciende justo después
    onFotosListasChanged: if (fotosListas) Qt.callLater(function () { raiz.yaVisto = true })
    // (1.9.32) sin la nebulosa: debajo del mosaico, la misma foto desenfocada que pinta la ventana (fondo_app.jpg)
    property bool conNebulosa: false
    property string fondo: ""
    property alias luz: mosaico.opacity         // Python la mira antes de esconder la tarjeta (Cielo._esconder_mosaico)

    Image {
        anchors.fill: parent
        visible: !raiz.conNebulosa && raiz.fondo !== ""
        source: raiz.fondo
        fillMode: Image.PreserveAspectCrop
        smooth: true
    }
    Rectangle { anchors.fill: parent; visible: !raiz.conNebulosa && raiz.fondo === ""; color: "#06090A" }

    ShaderEffect {
        visible: raiz.conNebulosa
        anchors.fill: parent
        property real t: raiz.tiempo
        property real aspecto: raiz.height > 0 ? raiz.width / raiz.height : 1.6
        property real brillo: raiz.brillo
        fragmentShader: "nebulosa.frag.qsb"
    }

    // ---------------------------------------------------------------- el mosaico de fotos del Inicio
    // (1.9.32, la persona: «va trabado y al arrancar no carga rápido») «fotos» son 8 COLUMNAS ya armadas y oscurecidas
    // (herramientas/hacer_mosaico.py -> recursos/inicio_mosaico): 8 texturas en vez de 66 fotos y sin el velo negro
    // sobre toda la ventana; Python las pone un rato despues de abrir (el Inicio sale primero, quieto).
    Item {
        id: mosaico
        anchors.fill: parent
        opacity: raiz.enInicio && raiz.fotosListas ? 1 : 0
        visible: opacity > 0.005
        // la primera vez aparece de golpe (encima de la misma foto que ya pinta la ventana: no se nota); luego, fundido
        // (23-dic, mejora 2830) al salir del Inicio se apaga (Python esconde la tarjeta después) y al volver entra fundiéndose.
        // (24-dic, mejora 2931, MEDIDO: salía en 460 ms y entraba en 260, al revés de lo escrito) el sentido se lee de targetValue:
        // al dispararse, `enInicio` de la duración aún es el de antes. Sale en 170: las tarjetas llegaban con las fotos detrás
        readonly property bool p2830: typeof pulido !== "undefined" && !!pulido.m2830
        readonly property int apaga: typeof pulido !== "undefined" && !!pulido.m2931 ? 170 : 260
        Behavior on opacity { id: fundeFotos; enabled: raiz.yaVisto
            NumberAnimation { duration: !mosaico.p2830 ? 700 : fundeFotos.targetValue > 0.5 ? 260 : mosaico.apaga
                                                                       easing.type: Easing.InOutSine } }
        readonly property int columnas: Math.max(1, raiz.fotos.length)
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
            // (8-dic, mejora 94) cada tira se decodifica al ancho al que se pinta (no a su tamaño completo: 4 copias
            // por columna); en pasos de 64 px para no volver a leerla con cada pixel al cambiar el tamaño
            readonly property int anchoFoto: Math.max(64, Math.ceil(anchoCol * Screen.devicePixelRatio / 64) * 64)
            Repeater {
                model: raiz.fotos
                Item {
                    id: col
                    readonly property int c: index
                    readonly property string url: modelData
                    x: c * (lienzo.anchoCol + mosaico.hueco)
                    width: lienzo.anchoCol; height: lienzo.height
                    // las pares suben y las nones bajan, cada una a su paso (px por segundo), muy despacio
                    readonly property real paso: lienzo.height * (0.008 + 0.003 * (c % 3))
                    readonly property bool baja: c % 2 === 1
                    // una vuelta = la columna una vez (va tres veces seguidas: el corte no se ve aunque sea corta)
                    readonly property real vuelta: tira.height
                    readonly property real recorrido: vuelta > 0 ? (mosaico.t * paso + c * 211) % vuelta : 0
                    Column {
                        y: col.baja ? col.recorrido - col.vuelta : -col.recorrido
                        Repeater {
                            model: 3
                            Image {
                                width: lienzo.anchoCol
                                height: implicitWidth > 0 ? Math.round(width * implicitHeight / implicitWidth) : lienzo.height
                                source: col.url
                                sourceSize.width: lienzo.anchoFoto
                                asynchronous: true
                                smooth: true
                                opacity: status === Image.Ready ? 1 : 0
                            }
                        }
                    }
                    // (todas las copias miden lo mismo: la primera da la vuelta)
                    Image { id: tira; visible: false; width: lienzo.anchoCol; source: col.url; asynchronous: true
                        sourceSize.width: lienzo.anchoFoto
                        height: implicitWidth > 0 ? Math.round(width * implicitHeight / implicitWidth) : 0
                        property bool contada: false
                        onStatusChanged: if (status === Image.Ready && !contada) { contada = true; raiz.listas++ } }
                }
            }
        }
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
