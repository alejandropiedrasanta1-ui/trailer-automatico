// (22-dic) Una miniatura con esquinas curvas: lo mismo que ArmadoCuadro, pero con UNA imagen y sin animaciones propias (hay
// pantallas con más de cien).
import QtQuick

ShaderEffect {
    id: am
    property string url: ""
    property int pide: 220                 // a qué ancho se lee del disco
    property real radio: 7
    property real gris: 0
    property real luz: 1
    property real borde: 1
    property color colorBorde: "#26FFFFFF"
    property color fondo: "#12181A"
    property color tinte: "#00000000"
    readonly property real desenfoca: 0
    readonly property real razonA: im.status === Image.Ready && im.implicitHeight > 0 ? im.implicitWidth / im.implicitHeight : 0
    readonly property real razonB: 0
    readonly property real mezcla: 0
    readonly property real zoomA: 1
    readonly property real zoomB: 1
    property real entera: 0                // 1 = una toma de pie en un hueco acostado, entera y con los lados oscuros (como sale
                                           // en el video); 0 = recortada o, en un hueco muy ancho, repetida como en un editor
    readonly property var a: im
    readonly property var b: im
    fragmentShader: "armado_cuadro.frag.qsb"
    blending: true
    Image { id: im; visible: false; asynchronous: true; mipmap: true; source: am.url; sourceSize: am.pide > 0 ? Qt.size(am.pide, 0) : undefined }
}
