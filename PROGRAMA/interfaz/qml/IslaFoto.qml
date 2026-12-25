// (25-dic, estilo «Isla») UNA FOTO que cambia sin cortes: la nueva se lee aparte y, ya lista, entra fundiéndose y acercándose un poco.
//   IslaFoto { fuente: "file:///…jpg"; radio: 40; foco: Qt.point(.5, .42) }
import QtQuick

Item {
    id: f
    property string fuente: ""
    property real radio: 40
    property real oscuro: 0
    property real pie: 0
    property point foco: Qt.point(0.5, 0.42)     // lo que no se puede cortar (las caras van arriba)
    property int funde: 420                      // ms
    property int acerca: 5200                    // ms que se acerca despacio al entrar
    property bool viva: true                     // false: la foto se queda quieta
    property color base: "#17171A"
    property int lado: 1100                      // de cuántos píxeles se lee
    readonly property bool lista: act >= 0
    property int act: -1                         // cuál enseña: 0 o 1
    property real mezcla: 0
    property real za: 1.0
    property real zb: 1.0
    function _pon() {
        if (fuente === "") { act = -1; ia.source = ""; ib.source = ""; mezcla = 0; return }
        var im = act === 0 ? ib : ia
        if (act >= 0 && String((act === 0 ? ia : ib).source) === fuente) return
        im.source = fuente
        if (im.status === Image.Ready) _entra(im)
    }
    function _entra(im) {
        if (String(im.source) !== fuente) return
        var es = im === ia ? 0 : 1, primera = act < 0
        act = es
        if (es === 0) zooma.restart(); else zoomb.restart()
        cambia.stop()
        if (primera || !viva || funde <= 0) mezcla = es
        else { cambia.to = es; cambia.start() }
    }
    onFuenteChanged: _pon()
    Component.onCompleted: _pon()
    function _trozo(im, z) {
        var iw = Math.max(1, im.implicitWidth), ih = Math.max(1, im.implicitHeight), s = Math.max(width / iw, height / ih) * z
        var w = Math.min(1, width / (iw * s)), h = Math.min(1, height / (ih * s))
        return Qt.vector4d(Math.max(0, Math.min(1 - w, foco.x - w / 2)), Math.max(0, Math.min(1 - h, foco.y - h / 2)), w, h)
    }
    NumberAnimation { id: cambia; target: f; property: "mezcla"; duration: f.funde; easing.type: Easing.InOutQuad }
    NumberAnimation { id: zooma; target: f; property: "za"; from: f.viva ? 1.09 : 1; to: 1.0; duration: f.viva ? f.acerca : 0; easing.type: Easing.OutCubic }
    NumberAnimation { id: zoomb; target: f; property: "zb"; from: f.viva ? 1.09 : 1; to: 1.0; duration: f.viva ? f.acerca : 0; easing.type: Easing.OutCubic }
    // (no «asynchronous»: ese hilo va detrás de todos y, con el equipo armando, una foto de 30 KB tardaba segundos en salir)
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
        readonly property real oscuro: f.oscuro
        readonly property real pie: f.pie
        readonly property vector4d ra: f._trozo(ia, f.za)
        readonly property vector4d rb: f._trozo(ib, f.zb)
        readonly property color base: f.base
        fragmentShader: "isla_foto.frag.qsb"
    }
}
