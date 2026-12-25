// (24-dic) La miniatura de las escenas del análisis: como ArmadoMini (el mismo dibujo, armado_cuadro.frag), pero si la foto viene de memoria
// (image://analisis, datos_analisis._ya) sale en el mismo instante en que se pide. VISTO con el equipo ocupado: el hilo con el que Qt lee los
// archivos va el último de la fila, y debajo del día no salía ninguna foto en seis segundos.
import QtQuick

ShaderEffect {
    property string url: ""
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
    property real entera: 1                // 1 = una toma de pie en un hueco acostado, entera y con los lados oscuros
    readonly property var a: im
    readonly property var b: im
    fragmentShader: "armado_cuadro.frag.qsb"
    blending: true
    onUrlChanged: _lee()
    Component.onCompleted: _lee()
    // (el orden importa: lo de memoria NUNCA con «asynchronous», barra_qml._proveedor_analisis)
    function _lee() { if (String(im.source) === url) return; im.asynchronous = url.slice(0, 8) !== "image://"; im.source = url }
    Image { id: im; visible: false; mipmap: true }
}