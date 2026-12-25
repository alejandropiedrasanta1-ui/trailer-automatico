// (25-dic, estilo «Isla») LA ONDA de la toma que se ve, con sus valores de verdad, una barra por trozo. Tres modos:
//   «mide»   las barras nacen al pasar la cabeza (lo nítida que está la toma, medio segundo a medio segundo); lo que no sirve se queda apagado
//   «oye»    el volumen de la toma, entero desde el principio; se enciende por donde va el oído
//   «nivel»  el volumen de un video antes de igualarlo y, un momento después, ya igualado
// Las barras solo se recalculan cuando la cabeza pasa a la siguiente (unas diez veces por segundo), no en cada cuadro.
import QtQuick

Item {
    id: o
    property real k: 1
    property string modo: "oye"
    property var alto: []                // de 0 a 1, una por barra
    property var malo: []                // las que no sirven
    property real va: 0                  // la cabeza, de 0 a 1
    property bool quieta: false
    readonly property int n: 46
    readonly property int hasta: quieta ? n : Math.floor(va * (n + 0.999))
    readonly property real paso: width / n
    width: 740 * k; height: 88 * k
    Repeater {
        model: o.n
        Rectangle {
            required property int index
            readonly property bool ya: index < o.hasta
            readonly property real v: o.alto[index] || 0
            width: Math.max(2, o.paso * 0.44); x: index * o.paso + (o.paso - width) / 2; radius: width / 2; antialiasing: true; color: "white"
            height: Math.max(width, (o.modo === "mide" && !ya ? 0 : v) * o.height); y: (o.height - height) / 2
            opacity: o.modo === "nivel" ? 1 : !ya ? 0.36 : o.modo === "mide" && o.malo[index] ? 0.3 : 1
            Behavior on height { enabled: !o.quieta; NumberAnimation { duration: o.modo === "nivel" ? 900 : 260; easing.type: Easing.OutCubic } }
            Behavior on opacity { enabled: !o.quieta; NumberAnimation { duration: 200 } }
        }
    }
}
