// (25-dic, estilo «Isla») LA PIEZA NEGRA con su sombra (isla_forma.frag). Se coloca con caja (x, y, ancho, alto, en el sitio de su padre).
import QtQuick

ShaderEffect {
    id: s
    property rect caja: Qt.rect(0, 0, 100, 60)
    property real radio: 40
    property real sombra: 100
    property real fuerza: 0.30
    property color color: "black"
    readonly property real aire: sombra * 1.7
    x: caja.x - aire; y: caja.y - aire; width: caja.width + 2 * aire; height: caja.height + 2 * aire
    readonly property real ancho: width
    readonly property real alto: height
    readonly property real cx: width / 2
    readonly property real cy: height / 2
    readonly property real mx: caja.width / 2
    readonly property real my: caja.height / 2
    fragmentShader: "isla_forma.frag.qsb"
}
