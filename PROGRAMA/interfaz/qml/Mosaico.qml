// (23-dic) EL MOSAICO: los cuadros que la IA miró del evento, volando cada uno por su cuenta de la tira del día a su sitio y de
// un orden a otro. Una sola pieza de dibujo para miles (mosaico.vert y mosaico.frag): aquí solo corre `g`, de 0 a 1. A dónde va
// cada uno lo dice interfaz/mosaico_dia.py en una imagen («datos»); sus fotos, en cuatro hojas.
// Uso: Mosaico { hojas: {n, pc, pf, tw, h: [4]}; viaje: {id, datos, ms, reparte, curva}; cinta: la pieza AnalisisDia }
import QtQuick

Item {
    id: mo
    property var hojas: null
    property var viaje: null
    property var cinta: null           // la tira del día: de ahí salen los que nacen
    property bool vivo: true           // false: cada uno ya en su sitio (menos movimiento)
    property real mx: 575              // el centro de lo que se curva
    property real my: 290
    property real mw: 560
    property real g: 1
    property real curva: 0
    property real gira: 0
    property string foto: ""           // «retrato»: la foto que forman entre todos y dónde
    property real retrato: 0
    property rect donde: Qt.rect(0, 0, 1, 1)
    readonly property bool hay: hojas !== null && viaje !== null && listas >= 4 && dDatos.status === Image.Ready
    property int _va: -1
    // las hojas suben a la tarjeta de una en una: cada una son unos 8 MB, y las cuatro en el mismo cuadro eran un tirón (24-dic, MEDIDO)
    property int listas: 0
    onHojasChanged: sube()
    function sube() { if (hojas && listas < 4 && !otraHoja.running) otraHoja.start() }
    Timer { id: otraHoja; interval: 20; repeat: true; triggeredOnStart: true; onTriggered: { mo.listas++; if (mo.listas >= 4) { stop(); mo.arranca() } } }

    onViajeChanged: arranca()
    Component.onCompleted: { sube(); arranca() }
    function arranca() {
        if (!viaje || viaje.id === _va || listas < 4) return
        _va = viaje.id
        corre.stop(); dobla.stop()
        dDatos.source = viaje.datos            // (de memoria y al momento: la orden nueva y g = 0 entran en el mismo cuadro)
        if (!vivo) { g = 1; curva = viaje.curva || 0; return }
        g = 0
        corre.duration = viaje.ms || 1200; dobla.duration = corre.duration; dobla.to = viaje.curva || 0
        corre.start(); if (curva !== dobla.to) dobla.start()
    }
    NumberAnimation { id: corre; target: mo; property: "g"; from: 0; to: 1 }
    NumberAnimation { id: dobla; target: mo; property: "curva"; easing.type: Easing.InOutQuad }

    // (de memoria, image://analisis: nunca «asynchronous»)
    Image { id: dDatos; visible: false; smooth: false; mipmap: false; cache: false }
    // (de un punto y casi transparentes, pero a la vista: escondida, una imagen no sube a la tarjeta hasta que alguien la pinta)
    component Hoja: Image { required property int cual; width: 1; height: 1; opacity: 0.01; visible: mo.listas > cual; mipmap: true; cache: false
        source: mo.hojas && mo.listas > cual ? mo.hojas.h[cual] : "" }
    Hoja { id: i0; cual: 0 }
    Hoja { id: i1; cual: 1 }
    Hoja { id: i2; cual: 2 }
    Hoja { id: i3; cual: 3 }
    Image { id: iFoto; visible: false; mipmap: true; asynchronous: true; source: mo.foto }

    component Capa: ShaderEffect {
        anchors.fill: parent
        visible: mo.hay
        mesh: GridMesh { resolution: Qt.size(Math.max(1, 2 * (mo.hojas ? mo.hojas.n : 1) - 1), 1) }
        property real n: mo.hojas ? mo.hojas.n : 1
        property real g: mo.g
        property real reparte: mo.viaje && mo.viaje.reparte !== undefined ? mo.viaje.reparte : 1
        property real cw: 40                   // mosaico_dia.CW, CH
        property real ch: 22.5
        property real dx: mo.cinta ? mo.cinta.x + mo.cinta.eje : 0
        property real dw: mo.cinta ? mo.cinta.ancho : mo.width
        property real dy: mo.cinta ? mo.cinta.y + mo.cinta.y0 : mo.height
        property real dp: mo.cinta ? mo.cinta.paso : 0
        property real dh: mo.cinta ? mo.cinta.alto : 12
        property real mx: mo.mx
        property real my: mo.my
        property real mw: mo.mw
        property real curva: mo.curva
        property real gira: mo.gira
        property real tw: mo.hojas ? mo.hojas.tw : 96
        property real pc: mo.hojas ? mo.hojas.pc : 1
        property real pf: mo.hojas ? mo.hojas.pf : 1
        property real capa: 0
        property real retrato: iFoto.status === Image.Ready ? mo.retrato : 0
        property real rx: mo.donde.x
        property real ry: mo.donde.y
        property real rw: Math.max(1, mo.donde.width)
        property real rh: Math.max(1, mo.donde.height)
        property color oro: "#E2B04F"
        property color rojo: "#E0523F"
        property var datos: dDatos
        property var h0: i0
        property var h1: i1
        property var h2: i2
        property var h3: i3
        property var foto: iFoto.status === Image.Ready ? iFoto : i0
        vertexShader: "mosaico.vert.qsb"
        fragmentShader: "mosaico.frag.qsb"
        blending: true
    }
    Capa {}
    Capa { capa: 1; visible: mo.hay && mo.viaje !== null && !!mo.viaje.delante }      // los de un momento, por encima de los demás
}
