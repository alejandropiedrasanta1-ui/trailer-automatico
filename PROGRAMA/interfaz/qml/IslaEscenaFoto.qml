// (25-dic, estilo «Isla») UNA FOTO de las escenas (isla_escena.frag): cambia fundiéndose y, si `enfoca`, como quien mueve el foco: la que se va se
// desenfoca y la que llega entra desenfocada. `niebla` = cuánto desenfoque se le pide además (0 nítida · 4 muy fuera de foco).
import QtQuick

Item {
    id: f
    property string fuente: ""
    property real radio: 74
    property real niebla: 0
    property real gris: 0
    property real oscuro: 0
    property real pie: 0
    property point foco: Qt.point(0.5, 0.42)
    property int funde: 420
    property bool enfoca: false
    property int lado: 1100
    property real zoom: 1
    property size marco: Qt.size(0, 0)           // si no es 0: se encuadra para ese tamaño y de ahí se enseña solo `corte` (0-1)
    property rect corte: Qt.rect(0, 0, 1, 1)
    property color base: "#17171A"
    property int act: -1
    property real mezcla: 0
    property real va: 1                          // 0-1: el cambio
    readonly property bool lista: act >= 0
    readonly property var imagenes: [ia, ib]     // (IslaEscenaRevela.qml las pinta a su modo)
    signal llego()                               // la nueva ya se lee: empieza a entrar
    function _pon() {
        if (fuente === "") { act = -1; ia.source = ""; ib.source = ""; mezcla = 0; return }
        if (act >= 0 && String((act === 0 ? ia : ib).source) === fuente) { llego(); return }
        var im = act === 0 ? ib : ia
        im.source = fuente
        if (im.status === Image.Ready) _entra(im)
    }
    function _entra(im) {
        if (String(im.source) !== fuente) return
        var es = im === ia ? 0 : 1, primera = act < 0
        act = es; cambia.stop(); llego()
        if (primera || funde <= 0) { mezcla = es; va = 1; return }
        va = 0; cambia.start()
    }
    onVaChanged: if (act >= 0) mezcla = act === 1 ? va : 1 - va
    onFuenteChanged: _pon()
    Component.onCompleted: _pon()
    function _trozo(im) {
        var iw = Math.max(1, im.implicitWidth), ih = Math.max(1, im.implicitHeight), W = marco.width || width, H = marco.height || height, s = Math.max(W / iw, H / ih) * Math.max(1, zoom)
        var w = Math.min(1, W / Math.max(1, iw * s)), h = Math.min(1, H / Math.max(1, ih * s))
        return Qt.vector4d(Math.max(0, Math.min(1 - w, foco.x - w / 2)) + corte.x * w, Math.max(0, Math.min(1 - h, foco.y - h / 2)) + corte.y * h, w * corte.width, h * corte.height)
    }
    // [x, y] de 0 a 1, en lo que se ve de ella, de un punto de la foto (también de 0 a 1)
    function cae(x, y) { var t = _trozo(act === 1 ? ib : ia); return Qt.point((x - t.x) / t.z, (y - t.y) / t.w) }
    NumberAnimation { id: cambia; target: f; property: "va"; from: 0; to: 1; duration: f.funde; easing.type: Easing.InOutQuad }
    Image { id: ia; visible: false; mipmap: true; autoTransform: true; sourceSize.width: f.lado; onStatusChanged: if (status === Image.Ready && f.act !== 0) f._entra(ia) }
    Image { id: ib; visible: false; mipmap: true; autoTransform: true; sourceSize.width: f.lado; onStatusChanged: if (status === Image.Ready && f.act !== 1) f._entra(ib) }
    ShaderEffect {
        anchors.fill: parent; visible: f.width > 1 && f.height > 1
        property var a: ia
        property var b: ib
        readonly property real radio: f.radio
        readonly property real mezcla: f.mezcla
        readonly property real hayA: ia.status === Image.Ready ? 1 : 0
        readonly property real hayB: ib.status === Image.Ready ? 1 : 0
        readonly property real seVa: f.enfoca ? 3.4 * f.va : 0
        readonly property real nieblaA: f.act === 0 ? f.niebla : seVa
        readonly property real nieblaB: f.act === 1 ? f.niebla : seVa
        readonly property real pxA: Math.max(1, ia.implicitWidth)
        readonly property real pxB: Math.max(1, ib.implicitWidth)
        readonly property real razonA: ia.implicitWidth / Math.max(1, ia.implicitHeight)
        readonly property real razonB: ib.implicitWidth / Math.max(1, ib.implicitHeight)
        readonly property real gris: f.gris
        readonly property real oscuro: f.oscuro
        readonly property real pie: f.pie
        readonly property vector4d ra: f._trozo(ia)
        readonly property vector4d rb: f._trozo(ib)
        readonly property color base: f.base
        fragmentShader: "isla_escena.frag.qsb"
    }
}
