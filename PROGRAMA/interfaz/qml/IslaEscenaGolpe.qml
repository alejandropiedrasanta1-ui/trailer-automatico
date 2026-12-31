// (31-dic, mejora 3308, estilo «Isla») SONIDOS Y LUCES: tres golpes; con cada uno la toma salta, una luz la cruza y su borde se va en ondas. Abajo, el
// sonido se levanta donde sonó. (datosArmado.haciendo: «poniendo efectos de sonido y luces»; el mismo armado_golpe.frag que la clásica)
import QtQuick

IslaEscena {
    id: e
    readonly property var l: p ? p.tomas : []
    readonly property real dura: 8200
    readonly property bool dePie: !!p && !!p.lineaDato && !!p.lineaDato.vertical
    property int n: p ? p.vuelta * 2 : 0
    property real t: quieta ? 4 : 0
    readonly property bool listas: im.status === Image.Ready
    // cada pasada empieza cuando sus fotos ya están (con «paused», en una Mac corría sin ellas y se quedaba a medias)
    onListasChanged: _da()
    onVivoChanged: if (vivo) _da(); else reloj.stop()
    Component.onCompleted: _da()
    function _da() { if (vivo && !quieta && listas && !reloj.running) reloj.restart() }
    NumberAnimation { id: reloj; target: e; property: "t"; from: 0; to: 4.1; duration: 4100; onFinished: { e.t = 0; e.n++; Qt.callLater(e._da) } }
    Image { id: im; visible: false; asynchronous: true; mipmap: true; sourceSize.width: 900; source: e.l.length ? String(e.l[(e.n * 5 + 2) % e.l.length]) : "" }
    ShaderEffect {
        anchors.fill: parent; blending: true
        readonly property var a: im
        readonly property var b: im
        readonly property real t: e.t
        readonly property real mezcla: 0
        readonly property real razonA: im.status === Image.Ready ? im.implicitWidth / Math.max(1, im.implicitHeight) : 0
        readonly property real razonB: 0
        readonly property real trazo: Math.max(1.4, 2.6 * e.k)
        readonly property real radio: 30 * e.k
        readonly property real semilla: e.n
        readonly property vector4d caja: e.dePie ? Qt.vector4d(312 * e.k, 52 * e.k, 180 * e.k, 300 * e.k) : Qt.vector4d(152 * e.k, 56 * e.k, 500 * e.k, 281 * e.k)
        readonly property real anchoL: (e.dePie ? 420 : 560) * e.k
        readonly property real altoL: 420 * e.k
        readonly property color oro: "white"
        readonly property color blanco: "white"
        fragmentShader: "armado_golpe.frag.qsb"
    }
}
