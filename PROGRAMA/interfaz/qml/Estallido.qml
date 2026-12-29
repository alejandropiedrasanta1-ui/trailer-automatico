// (29-dic, mejora 3260; la persona: «solo pule la actual con más motions») EL ESTALLIDO de lo que acaba de pasar: un paso hecho, un video armado, un
// hallazgo que llega, el final. Una vez y nada queda corriendo. Lo dibuja un solo cuadro de la tarjeta (estallido.frag).
//   Estallido { id: chispa; anchors.centerIn: icono; width: 150; height: width; vivo: raiz.vivo }      chispa.da()
import QtQuick

Item {
    id: es
    property bool vivo: true
    property color uno: "#E2B04F"
    property color dos: "#FFF1CF"
    property int n: 14
    property real aro: 1
    property int dura: 900
    property real arriba: 9e3                // el sitio que hay desde el centro, si no cabe entero: ahí ya se desvaneció
    property real abajo: 9e3
    property real lados: 9e3
    property real t: 1
    property real semilla: 0
    readonly property bool puede: vivo && !(typeof quieto !== "undefined" && quieto) && (typeof pulido === "undefined" || pulido.m3260 !== false)
    property int espera: 0
    function da(ms) { if (!puede) return; semilla = (semilla + 3.7) % 47; corre.stop(); t = 1; espera = ms || 0; corre.start() }      // (ms: cuánto espera antes de saltar)
    onPuedeChanged: if (!puede) { corre.stop(); t = 1 }
    SequentialAnimation { id: corre
        PauseAnimation { duration: es.espera }
        NumberAnimation { target: es; property: "t"; from: 0; to: 1; duration: es.dura } }
    ShaderEffect {
        anchors.fill: parent; visible: es.t < 1
        readonly property real t: es.t
        readonly property real n: es.n
        readonly property real aro: es.aro
        readonly property real semilla: es.semilla
        readonly property real fino: 1.6 / Math.max(1, width)
        readonly property real grueso: Math.min(1, Math.pow(520 / Math.max(1, width), 0.75))
        readonly property real arriba: 2 * es.arriba / Math.max(1, width)
        readonly property real abajo: 2 * es.abajo / Math.max(1, width)
        readonly property real lados: 2 * es.lados / Math.max(1, width)
        readonly property color uno: es.uno
        readonly property color dos: es.dos
        fragmentShader: "estallido.frag.qsb"
    }
}
