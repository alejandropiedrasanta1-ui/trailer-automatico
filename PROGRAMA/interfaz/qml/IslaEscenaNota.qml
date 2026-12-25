// (25-dic, estilo «Isla») LA NOTA: un aro que se cierra mientras el número rueda hasta ella. Al final, si hay `sello`, el número deja paso a su dibujo:
// la palomita (todo blanco) o la cruz (se queda oscuro). Cada `cuenta` nueva vuelve a empezar.
import QtQuick

Item {
    id: s
    property real k: 1
    property real lado: 128
    property string familia: "Segoe UI"
    property real nota: 0
    property real de: 10                         // la nota más alta
    property string sello: ""                    // «ok» · «x» · «»
    property var cuenta: 0
    property bool quieta: false
    property bool vivo: true
    property real t: 0
    readonly property real f: 1 - Math.pow(1 - Math.min(1, t / 0.5), 3)
    readonly property real v: sello === "" ? 0 : Math.max(0, Math.min(1, (t - 0.66) / 0.2))      // el veredicto
    width: lado * k; height: width; visible: opacity > 0.004; opacity: Math.min(1, t * 9)
    function _llega() { if (quieta) { an.stop(); t = 1 } else an.restart() }
    onCuentaChanged: _llega()
    Component.onCompleted: _llega()
    NumberAnimation { id: an; target: s; property: "t"; from: 0; to: 1; duration: 1900; paused: running && !s.vivo }
    Rectangle { anchors.fill: parent; radius: width / 2; antialiasing: true; color: "#C4101012" }
    Rectangle { anchors { fill: parent; margins: parent.width * 0.5 * (1 - s.v) } visible: s.v > 0 && s.sello === "ok"; radius: width / 2; antialiasing: true; color: "white" }
    IslaArco { anchors { fill: parent; margins: 5 * s.k } grosor: Math.max(1.6, 5 * s.k); riel: "#33FFFFFF"; f: s.f * s.nota / s.de; opacity: s.sello === "ok" ? 1 - s.v : 1 }
    Text { anchors.centerIn: parent; text: Math.round(s.f * s.nota); color: "white"; opacity: 1 - s.v; visible: opacity > 0.01; font { family: s.familia; pixelSize: Math.max(1, (s.nota >= 100 ? 42 : 0.5 * s.lado) * s.k); weight: Font.DemiBold; letterSpacing: -1.6 * s.k } }
    IslaIcono { anchors.centerIn: parent; visible: s.v > 0; nombre: s.sello; tam: s.lado * 0.46 * s.k; grosor: 2.1; dibuja: s.v; color: s.sello === "ok" ? "black" : "white" }
}
