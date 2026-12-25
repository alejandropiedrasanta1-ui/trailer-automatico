// (25-dic, estilo «Isla») RUIDO, NITIDEZ Y COLOR: una línea recorre cada toma y la deja limpia; lo que aún no toca se ve como se grabó, con su grano.
// Pasa por las tomas de la línea, una tras otra. (isla_limpia.frag; datosArmado.haciendo: «poniendo ruido, nitidez y color…»)
import QtQuick

IslaEscena {
    id: e
    readonly property var l: p ? p.tomas : []
    readonly property real dura: 10200
    property int n: p ? p.vuelta * 2 : 0
    property real f: 0
    property real s: 0
    IslaEscenaFoto { id: fo; visible: false; width: e.width; height: e.height; fuente: e.l.length ? String(e.l[(e.n * 3 + 1) % e.l.length]) : ""; funde: e.quieta ? 0 : 420 }
    Component.onCompleted: if (quieta) f = 0.5
    SequentialAnimation {
        running: e.vivo && !e.quieta && e.l.length > 0; loops: Animation.Infinite
        PauseAnimation { duration: 620 }
        ParallelAnimation {
            NumberAnimation { target: e; property: "f"; from: 0; to: 1; duration: 2700; easing.type: Easing.InOutCubic }
            NumberAnimation { target: e; property: "s"; from: 0; to: 24; duration: 2700 } }
        PauseAnimation { duration: 900 }
        ScriptAction { script: { e.n++; e.f = 0 } }
    }
    ShaderEffect {
        anchors.fill: parent
        readonly property var _im: fo.imagenes
        property var a: _im[0]
        property var b: _im[1]
        readonly property real radio: 74 * e.k
        readonly property real f: e.f
        readonly property real grano: Math.max(1, 2.1 * e.k)
        readonly property real semilla: Math.floor(e.s)
        readonly property real grosor: Math.max(2, 4 * e.k)
        readonly property real mezcla: fo.mezcla
        readonly property real hayA: _im[0].status === Image.Ready ? 1 : 0
        readonly property real hayB: _im[1].status === Image.Ready ? 1 : 0
        readonly property vector4d ra: fo._trozo(_im[0])
        readonly property vector4d rb: fo._trozo(_im[1])
        fragmentShader: "isla_limpia.frag.qsb"
    }
}
