// (29-dic, mejora 3280; la persona: «sigue mejorando los motions») UNA LUZ QUE RECORRE EL BORDE de lo que se acaba de poner: sale de abajo,
// sube por los dos lados y se junta arriba. Una vez y nada queda corriendo; lo dibuja la tarjeta en un cuadro (filo.frag).
//   Filo { id: filo; anchors.fill: parent; radio: parent.radius; vivo: raiz.activa }      filo.da()      (filo.da(ms): espera antes de salir)
import QtQuick

Item {
    id: fi
    property bool vivo: true
    property real radio: 12
    property real aire: 16                   // el resplandor que sobresale
    property real linea: 2
    property real cola: 0.55
    property color uno: "#E2B04F"
    property color dos: "#FFF6E0"
    property int dura: 760
    property int espera: 0
    property real t: 1
    readonly property bool puede: vivo && !(typeof quieto !== "undefined" && quieto) && (typeof pulido === "undefined" || pulido.m3280 !== false)
    function da(ms) { if (!puede) return; corre.stop(); t = 1; espera = ms || 0; corre.start() }
    onPuedeChanged: if (!puede) { corre.stop(); t = 1 }
    SequentialAnimation { id: corre
        PauseAnimation { duration: fi.espera }
        NumberAnimation { target: fi; property: "t"; from: 0; to: 1; duration: fi.dura; easing.type: Easing.InOutQuad } }
    // (nace al salir y se va al llegar: quieto no hay nada)
    Loader { anchors.fill: parent; anchors.margins: -fi.aire; active: fi.t < 1; sourceComponent: ShaderEffect {
        readonly property real t: fi.t
        readonly property real radio: Math.min(fi.radio, fi.width / 2, fi.height / 2)
        readonly property real aire: fi.aire
        readonly property real linea: fi.linea
        readonly property real cola: fi.cola
        readonly property size lado: Qt.size(width, height)
        readonly property color uno: fi.uno
        readonly property color dos: fi.dos
        fragmentShader: "filo.frag.qsb"
    } }
}
