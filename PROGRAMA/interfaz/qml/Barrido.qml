// (29-dic, mejora 3260) UNA LUZ QUE CRUZA la imagen de lado a lado, una vez: el video que se está haciendo, el que acaba de quedar armado.
//   Barrido { id: barre; anchors.fill: parent; vivo: raiz.vivo }      barre.da()
import QtQuick

Item {
    id: ba
    property bool vivo: true
    property int dura: 1100
    property real t: 1
    property int espera: 0
    property color luz: "#FFF3D6"
    property real fuerza: 0.36
    readonly property bool puede: vivo && !(typeof quieto !== "undefined" && quieto) && (typeof pulido === "undefined" || pulido.m3260 !== false)
    clip: true
    visible: t < 1
    function da(ms) { if (!puede) return; corre.stop(); t = 1; espera = ms || 0; corre.start() }      // (ms: cuánto espera antes de cruzar)
    onPuedeChanged: if (!puede) { corre.stop(); t = 1 }
    SequentialAnimation { id: corre
        PauseAnimation { duration: ba.espera }
        NumberAnimation { target: ba; property: "t"; from: 0; to: 1; duration: ba.dura; easing.type: Easing.InOutQuad } }
    Rectangle {
        width: ba.width * 0.34; height: ba.height * 1.9; y: -ba.height * 0.45; x: -width * 1.4 + (ba.width + width * 1.8) * ba.t; rotation: 18
        opacity: Math.sin(Math.PI * ba.t)              // (se apaga al llegar a las orillas: no pinta las esquinas redondas)
        gradient: Gradient { orientation: Gradient.Horizontal
            GradientStop { position: 0; color: Qt.rgba(ba.luz.r, ba.luz.g, ba.luz.b, 0) } GradientStop { position: 0.5; color: Qt.rgba(ba.luz.r, ba.luz.g, ba.luz.b, ba.fuerza) } GradientStop { position: 1; color: Qt.rgba(ba.luz.r, ba.luz.g, ba.luz.b, 0) } }
    }
}
