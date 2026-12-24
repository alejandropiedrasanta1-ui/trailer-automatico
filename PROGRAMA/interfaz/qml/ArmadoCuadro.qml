// (22-dic) Un cuadro de las escenas del armado: esquinas curvas, pasa de una imagen a la siguiente cuando la nueva YA está
// cargada, se acerca despacio (`acerca`) y se apaga a blanco y negro (`gris`). Todo en armado_cuadro.frag: sin capas.
// Uso: ArmadoCuadro { width: 640; height: 360; url: miImagen; vivo: true; acerca: 4000 }
import QtQuick

ShaderEffect {
    id: ac
    property string url: ""
    property bool vivo: true              // false: sin fundidos ni acercamientos (menos movimiento, render)
    property int funde: 300               // lo que tarda en pasar de una a otra
    property int acerca: 0                // ms del acercamiento de cada imagen (0 = quieta)
    property real cuanto: 1.07            // hasta dónde se acerca
    property size pide: Qt.size(0, 0)     // a qué tamaño se lee del disco (0 = como es)
    property bool alMomento: false        // sin esperar al hilo (una imagen chica que debe estar en su primer cuadro)
    readonly property bool hay: mezcla > 0.5 ? razonB > 0 : razonA > 0
    readonly property string puesta: _enB ? String(imB.source) : String(imA.source)      // la que se ve (o entra)
    signal entro()                        // la imagen nueva ya empieza a verse

    property real radio: 14
    property real mezcla: 0
    property real zoomA: 1
    property real zoomB: 1
    property real entera: 0
    property real gris: 0
    property real luz: 1
    property real borde: 1
    property color colorBorde: "#2EFFFFFF"
    property color fondo: "#0D1113"
    property color tinte: "#00000000"
    property real desenfoca: funde >= 200 ? 2.3 : 0      // el foco se va y vuelve al cambiar (en los muy seguidos, no)
    readonly property real razonA: imA.status === Image.Ready && imA.implicitHeight > 0 ? imA.implicitWidth / imA.implicitHeight : 0
    readonly property real razonB: imB.status === Image.Ready && imB.implicitHeight > 0 ? imB.implicitWidth / imB.implicitHeight : 0
    readonly property var a: imA
    readonly property var b: imB
    property bool _enB: false             // la que manda ahora
    property string _espera: ""

    fragmentShader: "armado_cuadro.frag.qsb"
    blending: true
    onUrlChanged: _poner()
    Component.onCompleted: if (url !== "") _poner()

    function _poner() {
        if (url === "") return
        if (!hay && !_espera) { (_enB ? imB : imA).source = url; _espera = url; _lista(_enB ? imB : imA); return }
        if (String((_enB ? imB : imA).source) === url) { _espera = ""; return }
        var otra = _enB ? imA : imB
        _espera = url
        if (String(otra.source) === url) _lista(otra); else { cruza.stop(); mezcla = _enB ? 1 : 0; otra.source = url }
    }
    function _lista(im) {
        if (_espera === "" || String(im.source) !== _espera || im.status !== Image.Ready) return
        _espera = ""
        var aB = im === imB
        _enB = aB
        if (vivo && funde > 0 && (aB ? razonA : razonB) > 0) { cruza.to = aB ? 1 : 0; cruza.restart() }
        else { cruza.stop(); mezcla = aB ? 1 : 0 }
        var z = aB ? zB : zA
        z.stop()
        if (aB) zoomB = 1; else zoomA = 1
        if (vivo && acerca > 0) z.restart()
        entro()
    }
    NumberAnimation { id: cruza; target: ac; property: "mezcla"; duration: ac.funde; easing.type: Easing.InOutQuad }
    NumberAnimation { id: zA; target: ac; property: "zoomA"; from: 1; to: ac.cuanto; duration: Math.max(1, ac.acerca) }
    NumberAnimation { id: zB; target: ac; property: "zoomB"; from: 1; to: ac.cuanto; duration: Math.max(1, ac.acerca) }
    Image { id: imA; visible: false; asynchronous: !ac.alMomento; mipmap: true; onStatusChanged: ac._lista(imA)
        sourceSize: ac.pide.width > 0 || ac.pide.height > 0 ? ac.pide : undefined }
    Image { id: imB; visible: false; asynchronous: !ac.alMomento; mipmap: true; onStatusChanged: ac._lista(imB)
        sourceSize: ac.pide.width > 0 || ac.pide.height > 0 ? ac.pide : undefined }
}
