// (31-dic, mejora 3308, estilo «Isla») DE UNA TOMA A OTRA: la primera se va de un barrido, entra la segunda y un anillo de luz se abre con la siguiente.
// Abajo, las dos en la línea. (datosArmado.haciendo: «…acercamientos y transiciones»; la clásica, en ArmadoMomento.qml, con el mismo armado_viaja.frag)
import QtQuick

IslaEscena {
    id: e
    readonly property var l: p ? p.tomas : []
    readonly property real dura: 8800
    readonly property bool dePie: !!p && !!p.lineaDato && !!p.lineaDato.vertical
    property int n: p ? p.vuelta * 2 : 0
    property real t: quieta ? 2 : 0
    function una(j) { return l.length ? String(l[(n * 3 + j * Math.max(1, Math.floor(l.length / 2))) % l.length]) : "" }
    readonly property bool listas: im1.status === Image.Ready && im2.status === Image.Ready
    // cada pasada empieza cuando sus fotos ya están (con «paused», en una Mac corría sin ellas y se quedaba a medias)
    onListasChanged: _da()
    onVivoChanged: if (vivo) _da(); else reloj.stop()
    Component.onCompleted: _da()
    function _da() { if (vivo && !quieta && listas && !reloj.running) reloj.restart() }
    NumberAnimation { id: reloj; target: e; property: "t"; from: 0; to: 4.4; duration: 4400; onFinished: { e.t = 0; e.n++; Qt.callLater(e._da) } }
    Image { id: im1; visible: false; asynchronous: true; mipmap: true; sourceSize.width: 1100; source: e.una(0) }
    Image { id: im2; visible: false; asynchronous: true; mipmap: true; sourceSize.width: 1100; source: e.una(1) }
    ShaderEffect {
        anchors.fill: parent; blending: true
        readonly property var a: im1
        readonly property var b: im2
        readonly property real t: e.t
        readonly property real mezcla: 0
        readonly property real razonA: im1.status === Image.Ready ? im1.implicitWidth / Math.max(1, im1.implicitHeight) : 0
        readonly property real razonB: im2.status === Image.Ready ? im2.implicitWidth / Math.max(1, im2.implicitHeight) : 0
        readonly property real trazo: Math.max(1.6, 3 * e.k)
        readonly property real an: e.dePie ? e.height * 9 / 16 : width
        readonly property real radio: (e.dePie ? 46 : 74) * e.k
        readonly property vector4d caja: Qt.vector4d((width - an) / 2, 0, an, height)
        readonly property real anchoL: Math.min(an * 0.72, 330 * e.k)
        readonly property real altoL: height - 40 * e.k
        readonly property color oro: "white"
        readonly property color blanco: "white"
        fragmentShader: "armado_viaja.frag.qsb"
    }
}
