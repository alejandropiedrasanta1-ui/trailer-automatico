// (25-dic, estilo «Isla») Esperando: tres puntos que laten uno tras otro.
import QtQuick

Row {
    id: p
    property real k: 1
    property bool vivo: true
    property color color: "white"
    property real t: 0
    spacing: 10 * k
    NumberAnimation on t { running: p.vivo && !(typeof quieto !== "undefined" && quieto); from: 0; to: 1; duration: 1050; loops: Animation.Infinite }
    Repeater { model: 3
        Rectangle { required property int index; width: 11 * p.k; height: width; radius: width / 2; antialiasing: true; color: p.color
            opacity: 0.3 + 0.7 * Math.max(0, Math.sin((p.t - index * 0.16) * 2 * Math.PI)) } }
}
