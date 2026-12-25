// (4-dic) Un arco con puntas redondas en la tarjeta de video (arco.frag): se ve como Shape + PathAngleArc con
// RoundCap, pero cambiar el angulo NO rehace un trazo ni pide un cuadro de mas (ver arco.frag). Va centrado en el item;
// angulos en grados como PathAngleArc: 0 = a la derecha, positivo = en el sentido del reloj.
// Uso: Arco { anchors.fill: parent; radio: width / 2 - 14; grosor: 12; color: "white"; inicio: -90; barrido: 360 * f }
import QtQuick

ShaderEffect {
    id: arco
    property color color: "white"
    property real radio: Math.min(width, height) / 2 - grosor / 2
    property real grosor: 4
    property real inicio: -90
    property real barrido: 360
    // el color sin premultiplicar, tal cual lo espera el shader
    readonly property vector4d col: Qt.vector4d(arco.color.r, arco.color.g, arco.color.b, arco.color.a)
    fragmentShader: "arco.frag.qsb"
}
