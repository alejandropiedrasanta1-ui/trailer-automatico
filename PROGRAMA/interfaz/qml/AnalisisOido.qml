// (22-dic, mejora 2614) EL OÍDO: la onda de verdad de cada toma (el volumen que se le midió), teñida por lo que se oye en cada
// rato, y debajo un carril por sonido: risas, aplausos, vítores, llanto, campanas, voces y música, con lo que el oído
// contestó ventana a ventana. La cabeza la recorre con el cuadro de ese segundo encima; cada sonido se enciende cuando le
// toca. A la derecha, en cuántas tomas va saliendo cada uno. La imagen la dibuja datos_analisis._Obra._partitura.
import QtQuick
import QtQuick.Effects

Item {
    id: oi
    property var pagina: null
    property var oido: null            // {id, nombre, hora, i, dur, img, onda, de: [[clave, nombre, color, [[desde, hasta]], se oye]], fotos: [[u, url]]}
    property var cuentas: null         // {k, n, de: {clave: tomas}}
    property bool vivo: false
    property bool quieta: false
    property string familia: "Segoe UI"
    readonly property color oro: "#E2B04F"
    readonly property color claro: "#C9D2D5"
    readonly property color gris: "#A4AEB2"
    readonly property var de: oido && oido.de ? oido.de : []
    readonly property var fotos: oido && oido.fotos ? oido.fotos : []
    readonly property int tomaDe: oido ? oido.i : -1
    readonly property string luz: fotos.length ? fotos[Math.floor(fotos.length / 2)][1] : ""
    readonly property real ox: 104
    readonly property real ow: 948
    // con menos de cuatro sonidos sobra sitio abajo: para la onda (la dibuja más alta _oido) y para el cuadro
    readonly property real onda: oido && oido.onda ? oido.onda : 118
    readonly property real marcoH: 150 + 20 * Math.max(0, 4 - de.length)
    // lo fuerte que suena donde va la cabeza (0 a 1, medido) y el color de lo que se oye ahí
    readonly property string volumen: oido && oido.vol ? oido.vol : ""
    readonly property string letras: "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz"
    readonly property real suena: pos <= 0 || pos >= 1 || volumen === "" ? 0 : Math.max(0, letras.indexOf(volumen.charAt(Math.min(volumen.length - 1, Math.floor(pos * volumen.length))))) / 61
    property real golpe: suena
    Behavior on golpe { enabled: oi.vivo && !oi.quieta; NumberAnimation { duration: 130; easing.type: Easing.OutQuad } }
    readonly property color deQue: { for (var i = 0; i < de.length; i++) if (de[i][4] === 1 && ahora(i)) return de[i][2]; return "#C9D2D5" }
    readonly property real oy: fotos.length ? 66 + marcoH : 118       // sin sus cuadros, la onda sube a su sitio
    readonly property real alto: onda + 14 + de.length * 42     // como la dibuja _partitura (ONDA, CARRIL)
    property real pos: 0
    property real entra: 0
    readonly property int foto: { var r = -1; for (var i = 0; i < fotos.length; i++) if (i === 0 || fotos[i][0] <= pos + 0.04) r = i; return r }
    function ahora(i) {                // ¿se oye ese sonido donde va la cabeza?
        var q = de[i] ? de[i][3] : []
        for (var k = 0; k < q.length; k++) if (pos >= q[k][0] - 0.002 && pos <= q[k][1] + 0.002) return true
        return false
    }
    function reloj(s) { s = Math.floor(s); return Math.floor(s / 60) + ":" + ("0" + s % 60).slice(-2) }

    onOidoChanged: empieza()
    Component.onCompleted: empieza()
    property bool sinCorrer: false     // llegó con la escena aún escondida (la cinta bajando): corre al salir
    onVivoChanged: if (vivo && oido && (pos < 1 || sinCorrer) && !corre.running) empieza()
    function empieza() {
        if (!oido) return
        corre.stop()
        sinCorrer = !vivo && !quieta
        if (quieta || !vivo) { pos = 1; entra = 1; return }
        pos = 0; entra = 0
        if (dibujo.status === Image.Ready) corre.restart()
    }
    SequentialAnimation {
        id: corre
        NumberAnimation { target: oi; property: "entra"; to: 1; duration: 520; easing.type: Easing.OutCubic }
        NumberAnimation { target: oi; property: "pos"; to: 1; duration: 6900 }
    }

    // ---- arriba: la hora, el archivo y lo que se oyó en ella
    Text { id: hora; x: oi.ox; text: oi.oido ? oi.oido.hora : ""; color: "#F4F5F5"; font.family: oi.familia; font.pixelSize: 40; font.weight: Font.Bold; font.features: { "tnum": 1 } }
    Text { anchors.left: hora.right; anchors.leftMargin: 14; anchors.baseline: hora.baseline; width: 330; elide: Text.ElideMiddle
        text: oi.oido ? oi.oido.nombre : ""; color: oi.gris; font.family: oi.familia; font.pixelSize: 15 }
    Row {
        anchors.right: parent.right; anchors.rightMargin: oi.width - oi.ox - oi.ow; y: 10; spacing: 22
        Repeater {
            model: oi.de.length
            Text {
                required property int index
                readonly property var q: oi.de[index] || ["", "", "#FFFFFF", [], 0]
                readonly property bool oyo: q[3].length > 0 && oi.pos >= q[3][0][0]
                visible: q[4] === 1; text: q[1]; color: q[2]; opacity: oyo ? 1 : 0.16; scale: oyo ? 1 : 0.86
                font.family: oi.familia; font.pixelSize: 28; font.weight: Font.Bold; transformOrigin: Item.Right
                Behavior on opacity { enabled: oi.vivo; NumberAnimation { duration: 220 } }
                Behavior on scale { enabled: oi.vivo && !oi.quieta; NumberAnimation { duration: 380; easing.type: Easing.OutBack } }
            }
        }
    }

    // ---- la partitura: apagada entera, y encendida hasta la cabeza
    Item {
        id: hojas
        x: oi.ox; y: oi.oy; width: oi.ow; height: oi.alto; opacity: oi.entra
        Image { id: dibujo; visible: false; source: oi.oido ? oi.oido.img : ""; asynchronous: true
            onStatusChanged: if (status === Image.Ready && oi.vivo && !oi.quieta && !corre.running && oi.pos === 0) corre.restart() }
        ShaderEffect {
            anchors.fill: parent; blending: true; visible: dibujo.status === Image.Ready
            readonly property var hoja: dibujo
            readonly property real pos: oi.pos
            readonly property real corte: oi.onda / Math.max(1, oi.alto)
            readonly property real apagada: 0.2
            readonly property real salta: oi.pos > 0 && oi.pos < 1 ? 1 : 0
            fragmentShader: "analisis_onda.frag.qsb"
        }
    }
    // ---- cada carril: su nombre, y en cuántas tomas va
    Repeater {
        model: oi.de.length
        Item {
            id: carril
            required property int index
            readonly property var q: oi.de[index] || ["", "", "#FFFFFF", [], 0]
            readonly property bool suena: oi.pos > 0 && oi.pos < 1 && oi.ahora(index)
            readonly property int tomas: oi.cuentas && oi.cuentas.de && oi.cuentas.de[q[0]] ? oi.cuentas.de[q[0]] : 0
            y: oi.oy + oi.onda + 14 + index * 42; width: oi.width; height: 42; opacity: oi.entra
            Text { x: 0; width: oi.ox - 14; horizontalAlignment: Text.AlignRight; y: 9; text: carril.q[1]; color: carril.suena ? carril.q[2] : oi.gris
                font.family: oi.familia; font.pixelSize: 16; font.weight: Font.DemiBold; transformOrigin: Item.Right; scale: carril.suena ? 1.16 : 1
                Behavior on scale { enabled: oi.vivo && !oi.quieta; NumberAnimation { duration: 200; easing.type: Easing.OutCubic } }
                Behavior on color { enabled: oi.vivo; ColorAnimation { duration: 200 } } }
            Text { id: van; x: oi.ox + oi.ow + 14; y: 3; visible: carril.tomas > 0; text: carril.tomas; color: "#F4F5F5"; font.family: oi.familia; font.pixelSize: 22; font.weight: Font.Bold; font.features: { "tnum": 1 } }
            Text { x: van.x + van.width + 5; anchors.baseline: van.baseline; visible: van.visible; text: carril.tomas === 1 ? "toma" : "tomas"; color: oi.gris; font.family: oi.familia; font.pixelSize: 13 }
            Rectangle {                 // la nota: brilla sobre su carril mientras suena
                x: oi.ox + oi.pos * oi.ow - 7; y: 12; width: 14; height: 14; radius: 7; color: carril.q[2]; z: 3
                opacity: carril.suena ? 1 : 0; scale: carril.suena ? 1 : 0.3; visible: opacity > 0.01
                Behavior on opacity { enabled: oi.vivo; NumberAnimation { duration: 160 } }
                Behavior on scale { enabled: oi.vivo && !oi.quieta; NumberAnimation { duration: 260; easing.type: Easing.OutBack } }
                RectangularShadow { anchors.fill: parent; radius: 7; blur: 26; spread: 5; color: carril.q[2]; opacity: 0.6; z: -1 }
            }
        }
    }

    // ---- la cabeza: su raya, el segundo y el cuadro de ese momento
    Item {
        id: cabeza
        x: oi.ox + oi.pos * oi.ow; z: 4
        opacity: oi.entra * (oi.pos < 1 ? 1 : 0)
        Behavior on opacity { enabled: oi.vivo && oi.pos >= 1; NumberAnimation { duration: 420 } }
        Rectangle { x: -1; y: oi.oy - 8; width: 2; height: oi.alto + 10; radius: 1; color: oi.oro }
        Rectangle { x: -width / 2; y: oi.oy + oi.alto + 2; width: seg.implicitWidth + 16; height: 20; radius: 10; color: oi.oro
            Text { id: seg; anchors.centerIn: parent; text: oi.oido ? oi.reloj(Math.round(oi.pos * 80) / 80 * oi.oido.dur) : ""; color: "#17120A"; font.family: oi.familia; font.pixelSize: 13; font.weight: Font.Bold; font.features: { "tnum": 1 } } }
    }
    Item {
        id: cuadro
        width: Math.round(oi.marcoH * 16 / 9); height: oi.marcoH; y: 54; z: 5
        x: Math.max(oi.ox, Math.min(oi.ox + oi.ow - width, cabeza.x - width / 2))
        visible: oi.fotos.length > 0 && retrato.hay; opacity: oi.entra
        // lo que suena en ese segundo, medido: los aros se abren con el volumen y llevan el color de lo que se oye
        Repeater {
            model: 3
            Rectangle {
                required property int index
                readonly property real g: Math.max(0, oi.golpe - 0.16 * index)
                anchors.centerIn: parent; width: cuadro.width + 2 * (3 + (8 + 11 * index) * g); height: cuadro.height + 2 * (3 + (8 + 11 * index) * g)
                radius: 14 + (8 + 11 * index) * g; color: "transparent"; border.width: 2.4 - 0.6 * index; border.color: oi.deQue
                opacity: (0.62 - 0.17 * index) * Math.min(1, 1.5 * g); visible: opacity > 0.01
            }
        }
        RectangularShadow { y: 8; width: parent.width; height: parent.height; radius: 13; blur: 36; spread: 0; color: "#C8000000" }
        ArmadoCuadro { id: retrato; anchors.fill: parent; radio: 13; vivo: oi.vivo && !oi.quieta; funde: 260; colorBorde: "#40FFFFFF"; entera: 1
            url: oi.fotos[oi.foto] ? oi.fotos[oi.foto][1] : "" }
    }
}
