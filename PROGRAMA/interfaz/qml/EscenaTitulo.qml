// (24-dic, la persona: «menos texto es mejor, en vez de texto motion graphics») Las escenas ya no llevan título que cuente lo que se
// está viendo: solo el CAPÍTULO, en una o dos palabras y con su dibujo, sobre la imagen. Al cambiar, el de antes sube y se va y después
// entra el nuevo desde abajo (nunca dos encimados) y su dibujo da un salto.
//   EscenaTitulo { texto: "La ceremonia"; icono: "iglesia"; tinte: "9FB7FF"; tam: 40; letra: raiz.familia; vivo: raiz.vivo }
import QtQuick

Item {
    id: et
    property string texto: ""
    property string icono: ""
    property string tinte: "E2B04F"          // el color de su dibujo, sin «#»
    property string letra: "Segoe UI"
    property bool vivo: true
    property real tam: 40
    property color tono: "#F4F5F5"
    property string nuevo: ""
    property string viejo: ""
    property string iconoV: ""               // el dibujo y el color de cada uno
    property string iconoN: ""
    property string tinteV: ""
    property string tinteN: ""
    property real f: 1
    width: 600; height: tam * 1.36
    visible: nuevo !== "" || f < 0.26
    function seg(v, a, b) { return Math.max(0, Math.min(1, (v - a) / (b - a))) }
    onTextoChanged: Qt.callLater(pon)        // (su dibujo y su color cambian en el mismo golpe)
    onIconoChanged: if (texto === nuevo) iconoN = icono
    onTinteChanged: if (texto === nuevo) tinteN = tinte
    Component.onCompleted: { nuevo = texto; iconoN = icono; tinteN = tinte }
    function pon() {
        if (texto === nuevo) return
        viejo = vivo && visible ? nuevo : ""; iconoV = iconoN; tinteV = tinteN
        nuevo = texto; iconoN = icono; tinteN = tinte
        if (vivo) { f = viejo === "" ? 0.26 : 0; cambia.restart() } else { cambia.stop(); f = 1 }
    }
    NumberAnimation { id: cambia; target: et; property: "f"; to: 1; duration: 720 }
    component Renglon: Item {
        id: re
        property string dice: ""
        property string dibujo: ""
        property string color_: ""
        property real salta: 1
        readonly property real lado: Math.round(et.tam * 0.86)
        width: et.width; height: et.height
        Image {
            visible: re.dibujo !== ""; anchors.verticalCenter: parent.verticalCenter; width: re.lado; height: width; scale: re.salta; smooth: true
            source: re.dibujo === "" ? "" : "image://icono/" + re.dibujo + "/" + re.color_ + "/" + Math.max(8, width); sourceSize: Qt.size(width * 2, height * 2)
        }
        Text {
            // (si no cabe se achica entero: que el Text buscara él su tamaño era volver a medirlo varias veces en cada capítulo)
            x: re.dibujo !== "" ? re.lado + et.tam * 0.34 : 0; anchors.verticalCenter: parent.verticalCenter; transformOrigin: Item.Left
            scale: Math.min(1, (et.width - x) / Math.max(1, implicitWidth)); text: re.dice === "" ? "" : qsTr(re.dice); color: et.tono
            font.family: et.letra; font.pixelSize: et.tam; font.weight: Font.Bold; font.letterSpacing: -et.tam * 0.012
        }
    }
    Renglon { dice: et.viejo; dibujo: et.iconoV; color_: et.tinteV; visible: et.viejo !== "" && et.f < 0.26; opacity: 1 - et.seg(et.f, 0, 0.24); y: -14 * et.seg(et.f, 0, 0.26) }
    Renglon { dice: et.nuevo; dibujo: et.iconoN; color_: et.tinteN; opacity: et.seg(et.f, 0.26, 0.6); visible: opacity > 0.01
        y: 18 * Math.pow(1 - et.seg(et.f, 0.26, 0.86), 3); salta: 1 + 0.22 * Math.sin(Math.PI * et.seg(et.f, 0.5, 1)) }
}
