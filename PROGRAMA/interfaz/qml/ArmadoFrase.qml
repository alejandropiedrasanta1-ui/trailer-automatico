// (22-dic) Una frase que entra palabra por palabra (cada una sube y se enciende). (24-dic, la persona: «menos texto es mejor») Es el
// subtítulo de lo que alguien dice en la fiesta, sobre su imagen: UN renglón y siete palabras como mucho, sin cortar ninguna.
import QtQuick

Item {
    id: af
    property string texto: ""
    property bool vivo: true
    property string letra: "Segoe UI"
    property color tinta: "#F4F5F5"
    property int tam: 34
    property int cuantas: 7
    property var palabras: []
    property real f: 1
    height: tam * 1.4
    visible: palabras.length > 0
    onTextoChanged: _pon()
    Component.onCompleted: _pon()
    function _pon() {
        entra.stop()
        var p = texto.split(" ").filter(function (x) { return x !== "" })
        if (p.length > cuantas) { p = p.slice(0, cuantas); p[cuantas - 1] = p[cuantas - 1].replace(/[.,;:…]+$/, "") + "…" }
        if (p.length) { p[0] = "«" + p[0]; p[p.length - 1] += "»" }
        palabras = p
        if (vivo && p.length) { f = 0; entra.restart() } else f = 1
    }
    NumberAnimation { id: entra; target: af; property: "f"; from: 0; to: 1; duration: 300 + 70 * af.palabras.length }
    Row {
        id: fila
        anchors.horizontalCenter: parent.horizontalCenter
        spacing: Math.round(af.tam * 0.26)
        scale: Math.min(1, af.width / Math.max(1, width)); transformOrigin: Item.Top
        Repeater {
            model: af.palabras.length
            Text {
                required property int index
                readonly property real v: {
                    var a = 0.7 * index / Math.max(1, af.palabras.length)
                    return 1 - Math.pow(1 - Math.max(0, Math.min(1, (af.f - a) / 0.3)), 3)
                }
                text: af.palabras[index] || ""
                opacity: v; transform: Translate { y: 10 * (1 - v) }
                color: af.tinta; font.family: af.letra; font.pixelSize: af.tam; font.weight: Font.DemiBold
            }
        }
    }
}
