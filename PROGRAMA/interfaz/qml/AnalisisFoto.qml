// (23-dic) LA FOTO de las escenas del análisis: la misma en todas (la IA mira, las voces, las más bonitas, lo mejor del día). Cada
// toma sale de su hora en la tira del día, crece hasta su sitio y se enfoca; dentro de la misma toma, un cuadro se deshace y el
// siguiente se aclara, como cuando la cámara cambia el foco; se acerca despacio; y al llegar otra toma, vuelve a su hora y deja
// allí un destello. La que no sirve pierde el color y se sacude. Todo en analisis_foto.frag: sin capas ni máscaras.
// Uso: AnalisisFoto { id: foto; width: 664; height: 374; cinta: dia; vivo: …; … }   foto.muestra(url, idDeLaToma, suNumeroEnElDia)
// Lo que se ponga dentro (letras, esquinas) va encima y sale cuando la foto ya está en su sitio.
import QtQuick
import QtQuick.Effects

Item {
    id: fo
    property var cinta: null           // AnalisisDia (sin ella, la foto entra donde está)
    property bool vivo: false          // false: cada foto, sin más (menos movimiento)
    property real radio: 16
    property real velo: 0              // cuánto sube la sombra de abajo (0 a 1 del alto)
    property bool fuera: false         // no sirve
    property int acerca: 5600          // ms del acercamiento (0: quieta)
    property real cuanto: 1.055
    property bool baja: false          // si no cabe entera de alto, la recorre de arriba (donde van las caras) hacia abajo
    property real lado: 0.5            // dónde va una de pie
    property real sombra: 1
    property bool vuela: true          // sale de su hora; en false, cambia de foco también entre tomas
    property bool seco: false          // cuadros muy seguidos: uno tapa al otro, sin cambiar el foco
    property bool queda: false         // la de antes no vuelve a su hora: se queda debajo mientras crece la nueva
    property color colorBorde: "#38FFFFFF"
    default property alias encima: cima.data

    property var toma: null            // la que se ve
    property int i: -1
    property string puesta: ""
    readonly property bool hay: puesta !== ""
    property real nace: 1              // de su hora (0) a su sitio (1)
    signal llego()                     // la foto de una toma nueva empieza a verse

    property bool _enB: false
    property var _pide: null           // {u, t, k}: lo pedido que aún no se ve
    function muestra(u, t, k) {
        if (!u || _pide && _pide.u === u && _pide.t === t) return
        if (!_pide && puesta === u && toma === t) return
        _pide = { u: u, t: t, k: k === undefined ? -1 : k }
        var im = _enB ? imA : imB
        if (String(im.source) !== u) _lee(im, u)
        if (im.status === Image.Ready) _entra(im)            // (de memoria ya está: sale con su frase, en el mismo cuadro)
    }
    // de memoria (image://analisis), al momento y NUNCA con «asynchronous»; un archivo, en el hilo que los lee
    function _lee(im, u) { im.asynchronous = u.slice(0, 8) !== "image://"; im.source = u }
    // esa toma no tiene cuadro: el marco a oscuras con sus letras
    function sinFoto(t, k) {
        if (t === toma && !_pide) return
        _pide = null; cruza.stop(); pasa.stop(); sube.stop(); nace = 1
        var im = _enB ? imA : imB; im.source = ""; _enB = !_enB
        toma = t; i = k === undefined ? -1 : k; puesta = "-"; nieblaA = 0; nieblaB = 0
        if (vivo) { pasa.to = _enB ? 1 : 0; pasa.restart() } else mezcla = _enB ? 1 : 0
        llego()
    }
    function quita() { _pide = null; cruza.stop(); sube.stop(); puesta = ""; toma = null }
    function _entra(im) {
        if (!_pide || String(im.source) !== _pide.u || im.status !== Image.Ready) return
        var p = _pide, otra = p.t !== toma, aB = im === imB, antes = hay
        _pide = null
        if (otra && antes && puesta !== "-" && vivo && vuela && cinta) { if (queda) deja.debajo(puesta); else deja.empieza(puesta, i) }
        toma = p.t; i = p.k; puesta = p.u; _enB = aB
        cruza.stop(); pasa.stop(); za.stop(); zb.stop()
        if (aB) { zoomB = 1; sitioB = baja ? 0 : 0.42 } else { zoomA = 1; sitioA = baja ? 0 : 0.42 }
        if (!vivo) { sube.stop(); nace = 1; mezcla = aB ? 1 : 0; nieblaA = 0; nieblaB = 0; if (baja) { sitioA = 0.35; sitioB = 0.35 } }
        else {
            if (otra && vuela && cinta && i >= 0) {
                var c = cinta.mapToItem(fo, cinta.centro(i).x, cinta.centro(i).y)
                x0 = c.x; y0 = c.y
                mezcla = aB ? 1 : 0; if (aB) nieblaB = 0; else nieblaA = 0
                nace = 0; sube.restart()
            } else if (antes && seco) { nieblaA = 0; nieblaB = 0; pasa.to = aB ? 1 : 0; pasa.restart() }
            else if (antes) { cruza.aB = aB; cruza.restart() }
            else { mezcla = aB ? 1 : 0; nieblaA = 0; nieblaB = 0; asoma.restart() }
            if (acerca > 0) (aB ? zb : za).restart()
        }
        if (otra) llego()
    }
    // de un cuadro al siguiente de la misma toma: el foco se va y vuelve
    SequentialAnimation {
        id: cruza
        property bool aB: false
        ParallelAnimation {
            NumberAnimation { target: fo; property: cruza.aB ? "nieblaA" : "nieblaB"; to: 3.2; duration: 240; easing.type: Easing.OutQuad }
            NumberAnimation { target: fo; property: "mezcla"; to: cruza.aB ? 1 : 0; duration: 300; easing.type: Easing.InOutQuad }
            NumberAnimation { target: fo; property: cruza.aB ? "nieblaB" : "nieblaA"; from: 3.4; to: 0; duration: 460; easing.type: Easing.OutCubic }
        }
    }
    NumberAnimation { id: pasa; target: fo; property: "mezcla"; duration: 170 }
    function _falla(im) { if (_pide && String(im.source) === _pide.u && im.status === Image.Error) { if (_pide.t !== toma) quita(); _pide = null } }
    NumberAnimation { id: asoma; target: cuadro; property: "opacity"; from: 0; to: 1; duration: 320; easing.type: Easing.OutCubic }
    NumberAnimation { id: sube; target: fo; property: "nace"; from: 0; to: 1; duration: 700; easing.type: Easing.OutCubic }
    ParallelAnimation { id: za
        NumberAnimation { target: fo; property: "zoomA"; from: 1; to: fo.cuanto; duration: Math.max(1, fo.acerca); easing.type: Easing.OutSine }
        NumberAnimation { target: fo; property: "sitioA"; from: fo.baja ? 0 : 0.42; to: fo.baja ? 0.62 : 0.42; duration: Math.max(1, fo.acerca); easing.type: Easing.InOutSine } }
    ParallelAnimation { id: zb
        NumberAnimation { target: fo; property: "zoomB"; from: 1; to: fo.cuanto; duration: Math.max(1, fo.acerca); easing.type: Easing.OutSine }
        NumberAnimation { target: fo; property: "sitioB"; from: fo.baja ? 0 : 0.42; to: fo.baja ? 0.62 : 0.42; duration: Math.max(1, fo.acerca); easing.type: Easing.InOutSine } }
    property real mezcla: 0
    property real zoomA: 1
    property real zoomB: 1
    property real sitioA: 0.42
    property real sitioB: 0.42
    property real nieblaA: 0
    property real nieblaB: 0
    property real x0: 0                // de dónde sale
    property real y0: 0
    // la que no sirve
    property real gris: fuera ? 0.86 : 0
    Behavior on gris { enabled: fo.vivo; NumberAnimation { duration: 320 } }
    onFueraChanged: if (fuera && vivo && nace === 1) sacude.restart()
    SequentialAnimation { id: sacude
        NumberAnimation { target: tiembla; property: "x"; to: -8; duration: 45 }
        NumberAnimation { target: tiembla; property: "x"; to: 7; duration: 70 }
        NumberAnimation { target: tiembla; property: "x"; to: -4; duration: 70 }
        NumberAnimation { target: tiembla; property: "x"; to: 0; duration: 90; easing.type: Easing.OutQuad } }

    component Vuelo: Item {            // una foto entre su hora y su sitio (v: 0 en su hora, 1 en su sitio)
        id: vu
        property real v: 1
        property real desdeX: 0
        property real desdeY: 0
        readonly property real chica: 0.032
        readonly property real s: chica * Math.pow(1 / chica, v)      // (crece por veces, no por puntos: así se ve parejo)
        readonly property real k: (s - chica) / (1 - chica)
        x: v === 1 ? 0 : (desdeX - fo.width / 2) * (1 - k); y: v === 1 ? 0 : (desdeY - fo.height / 2) * (1 - k) - 34 * Math.sin(Math.PI * v)
        width: fo.width; height: fo.height; scale: v === 1 ? 1 : s
    }
    // ---- la que se va: vuelve a su hora
    Vuelo {
        id: deja
        visible: (seVa.running || espera.running) && imC.status === Image.Ready
        property int suya: -1
        function empieza(u, k) {
            if (k < 0) return
            var c = fo.cinta.mapToItem(fo, fo.cinta.centro(k).x, fo.cinta.centro(k).y)
            desdeX = c.x; desdeY = c.y; suya = k; v = 1; fo._lee(imC, u); seVa.restart()
        }
        function debajo(u) { seVa.stop(); v = 1; fo._lee(imC, u); espera.restart() }
        Timer { id: espera; interval: 760 }
        SequentialAnimation { id: seVa
            NumberAnimation { target: deja; property: "v"; from: 1; to: 0; duration: 480; easing.type: Easing.InCubic }
            ScriptAction { script: if (fo.cinta && fo.visible) fo.cinta.destella(deja.suya) } }
        ShaderEffect {
            anchors.fill: parent; blending: true; opacity: 0.35 + 0.65 * deja.v
            readonly property real radio: fo.radio / Math.max(0.2, deja.scale)
            readonly property real mezcla: 0
            readonly property real razonA: imC.implicitHeight > 0 ? imC.implicitWidth / imC.implicitHeight : 0
            readonly property real razonB: 0
            readonly property real zoomA: 1
            readonly property real zoomB: 1
            readonly property real sitioA: 0.42
            readonly property real sitioB: 0.42
            readonly property real nieblaA: 0
            readonly property real nieblaB: 0
            readonly property real pxA: Math.max(1, imC.implicitWidth)
            readonly property real pxB: 1
            readonly property real lado: fo.lado
            readonly property real velo: espera.running ? fo.velo : 0
            readonly property real gris: 0
            readonly property real luz: espera.running ? 1 - 0.55 * fo.nace : 0.86
            readonly property real borde: 1
            readonly property color colorBorde: fo.colorBorde
            readonly property var a: imC
            readonly property var b: imC
            fragmentShader: "analisis_foto.frag.qsb"
        }
    }
    // ---- la que se ve
    Vuelo {
        id: viene
        v: fo.nace; desdeX: fo.x0; desdeY: fo.y0
        visible: fo.hay
        transform: Translate { id: tiembla }
        RectangularShadow { y: 14; width: parent.width; height: parent.height; radius: fo.radio; blur: 54; spread: 0; color: "#D0000000"; opacity: fo.sombra * cuadro.opacity }
        ShaderEffect {
            id: cuadro
            anchors.fill: parent; blending: true
            readonly property real radio: fo.radio / Math.max(0.2, viene.scale)
            readonly property real mezcla: fo.mezcla
            readonly property real razonA: imA.status === Image.Ready && imA.implicitHeight > 0 ? imA.implicitWidth / imA.implicitHeight : 0
            readonly property real razonB: imB.status === Image.Ready && imB.implicitHeight > 0 ? imB.implicitWidth / imB.implicitHeight : 0
            readonly property real zoomA: fo.zoomA
            readonly property real zoomB: fo.zoomB
            readonly property real sitioA: fo.sitioA
            readonly property real sitioB: fo.sitioB
            readonly property real nieblaA: Math.max(fo.nieblaA, 2.6 * (1 - fo.nace))
            readonly property real nieblaB: Math.max(fo.nieblaB, 2.6 * (1 - fo.nace))
            readonly property real pxA: Math.max(1, imA.implicitWidth)
            readonly property real pxB: Math.max(1, imB.implicitWidth)
            readonly property real lado: fo.lado
            readonly property real velo: fo.velo * cima.opacity
            readonly property real gris: fo.gris
            readonly property real luz: 1 - 0.32 * fo.gris
            readonly property real borde: fo.fuera ? 2 : 1
            readonly property color colorBorde: fo.fuera ? "#D0E0523F" : fo.colorBorde
            readonly property var a: imA
            readonly property var b: imB
            fragmentShader: "analisis_foto.frag.qsb"
        }
    }
    Item { id: cima; anchors.fill: parent; opacity: fo.hay ? Math.max(0, Math.min(1, (fo.nace - 0.8) / 0.2)) : 0; visible: opacity > 0.01
        transform: Translate { x: tiembla.x } }
    Image { id: imA; visible: false; mipmap: true; onStatusChanged: { fo._entra(imA); fo._falla(imA) } }
    Image { id: imB; visible: false; mipmap: true; onStatusChanged: { fo._entra(imB); fo._falla(imB) } }
    Image { id: imC; visible: false; mipmap: true }
}
