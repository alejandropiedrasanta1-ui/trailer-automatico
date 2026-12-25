// (25-dic, estilo «Isla») UNA TOMA PEQUEÑA de las escenas (isla_mini.frag): recortada a su hueco, con las esquinas redondas y su filo blanco.
//   hay: 0-1 (0 = solo el filo: su sitio, vacío) · filo: 0-1 · oscuro y gris: 0-1
import QtQuick

ShaderEffect {
    id: m
    property string fuente: ""
    property real radio: 12
    property real ve: 1                          // lo que se quiere que se vea la imagen (sin leer aún, nada)
    property real oscuro: 0
    property real gris: 0
    property real filo: 0
    property real grosor: 2
    property point foco: Qt.point(0.5, 0.42)
    property int lado: 240
    property var a: im
    readonly property bool lista: im.status === Image.Ready
    property real llega: lista ? 1 : 0           // (recién leída, no salta: aparece)
    Behavior on llega { NumberAnimation { duration: 200 } }
    readonly property real hay: ve * llega
    readonly property vector4d ra: {
        var iw = Math.max(1, im.implicitWidth), ih = Math.max(1, im.implicitHeight), s = Math.max(width / iw, height / ih), w = Math.min(1, width / Math.max(1, iw * s)), h = Math.min(1, height / Math.max(1, ih * s))
        return Qt.vector4d(Math.max(0, Math.min(1 - w, foco.x - w / 2)), Math.max(0, Math.min(1 - h, foco.y - h / 2)), w, h)
    }
    Image { id: im; visible: false; mipmap: true; autoTransform: true; source: m.fuente; sourceSize.width: m.lado }
    fragmentShader: "isla_mini.frag.qsb"
}
