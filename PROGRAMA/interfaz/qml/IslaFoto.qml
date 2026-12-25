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
    property var donde: null                     // función(foto) → [x, y, ancho, alto] de los novios en ella, de 0 a 1 (o null: entonces, `foco`)
    property real cerca: 0                       // 0-1: en un sitio chico, la foto se acerca a ellos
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
    // de cada una, [x, y, a qué altura de lo que se ve queda, alto de las caras]: la que se va no se mueve con la que llega
    property vector4d pa: Qt.vector4d(0.5, 0.42, 0.5, 0)
    property vector4d pb: Qt.vector4d(0.5, 0.42, 0.5, 0)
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
        corre.stop()
        if (es === 0) { pa = _sitio(ia); zooma.restart() } else { pb = _sitio(ib); zoomb.restart() }
        cambia.stop()
        if (primera || !viva || funde <= 0) mezcla = es
        else { cambia.to = es; cambia.start() }
    }
    onFuenteChanged: _pon()
    Component.onCompleted: _pon()
    function _sitio(im) { var c = donde ? donde(String(im.source)) : null; return c ? Qt.vector4d(c[0] + c[2] / 2, c[1] + c[3] / 2, 0.42, c[3]) : Qt.vector4d(foco.x, foco.y, 0.5, 0) }
    // (si se sabe tarde dónde están, la foto va hacia ellos despacio)
    function _mira() {
        if (act < 0) return
        var n = act === 0 ? "pa" : "pb", q = _sitio(act === 0 ? ia : ib)
        if (corre.running && corre.property === n ? corre.to.fuzzyEquals(q) : f[n].fuzzyEquals(q)) return
        corre.stop(); if (!viva) { f[n] = q; return }
        corre.property = n; corre.to = q; corre.start()
    }
    onDondeChanged: _mira()
    onFocoChanged: _mira()
    PropertyAnimation { id: corre; target: f; duration: 760; easing.type: Easing.InOutCubic }
    function _trozo(im, z, c) {
        var iw = Math.max(1, im.implicitWidth), ih = Math.max(1, im.implicitHeight), s = Math.max(width / iw, height / ih)
        if (cerca > 0 && c.w > 0) z *= 1 + cerca * (Math.max(1, Math.min(2.2, 0.42 * Math.min(1, height / (ih * s)) / c.w)) - 1)
        s *= z
        var w = Math.min(1, width / (iw * s)), h = Math.min(1, height / (ih * s))
        return Qt.vector4d(Math.max(0, Math.min(1 - w, c.x - w / 2)), Math.max(0, Math.min(1 - h, c.y - h * c.z)), w, h)
    }
    // dónde caen los novios en lo que se ve: [x, y, ancho, alto] en puntos de aquí (con la foto ya quieta), o null
    function caja() {
        var c = donde && act >= 0 ? donde(fuente) : null, t
        if (!c || width < 2 || height < 2) return null
        t = _trozo(act === 0 ? ia : ib, 1, Qt.vector4d(c[0] + c[2] / 2, c[1] + c[3] / 2, 0.42, c[3]))
        return [(c[0] - t.x) / t.z * width, (c[1] - t.y) / t.w * height, c[2] / t.z * width, c[3] / t.w * height]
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
        readonly property vector4d ra: f._trozo(ia, f.za, f.pa)
        readonly property vector4d rb: f._trozo(ib, f.zb, f.pb)
        readonly property color base: f.base
        fragmentShader: "isla_foto.frag.qsb"
    }
}
