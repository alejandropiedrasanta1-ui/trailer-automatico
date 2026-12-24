// (23-dic) EL TÍTULO de una escena, el mismo en todas: en grande lo que pasa y, en su mismo renglón, el detalle (de qué video, en
// qué va). Al cambiar, el de antes sube y se va y después entra el nuevo desde abajo: nunca dos encimados.
import QtQuick

Item {
    id: et
    property string texto: ""
    property string detalle: ""
    property string letra: "Segoe UI"
    property bool vivo: true
    property real tam: 40
    property bool centro: false
    property color tono: "#F4F5F5"
    property color tonoDetalle: "#C9D2D5"
    property string nuevo: ""
    property string viejo: ""
    property string viejoD: ""
    property string ultimoD: ""
    property real f: 1
    width: 1150; height: tam * 1.36
    function seg(v, a, b) { return Math.max(0, Math.min(1, (v - a) / (b - a))) }
    onTextoChanged: pon()
    Component.onCompleted: { nuevo = texto; ultimoD = detalle }
    onDetalleChanged: if (texto === nuevo) ultimoD = detalle      // (si cambian los dos, el de antes se va con el suyo)
    function pon() {
        if (texto === nuevo) return
        viejo = vivo && visible ? nuevo : ""; viejoD = ultimoD; nuevo = texto; ultimoD = detalle
        if (vivo && visible) { f = viejo === "" ? 0.26 : 0; cambia.restart() } else { cambia.stop(); f = 1 }
    }
    NumberAnimation { id: cambia; target: et; property: "f"; to: 1; duration: 820 }
    component Renglon: Item {
        id: re
        property string grande: ""
        property string chico: ""
        readonly property real todo: gr.width + (chico !== "" ? et.tam * 0.42 + ch.implicitWidth : 0)
        x: et.centro ? (et.width - todo) / 2 : 0; width: et.width; height: et.height
        Text { id: gr; text: re.grande; color: et.tono; elide: Text.ElideRight
            width: Math.min(implicitWidth, et.width - (re.chico !== "" ? ch.implicitWidth + et.tam * 0.42 : 0))
            font.family: et.letra; font.pixelSize: et.tam; font.weight: Font.Bold; font.letterSpacing: -et.tam * 0.012 }
        Text { id: ch; anchors.left: gr.right; anchors.leftMargin: et.tam * 0.42; anchors.baseline: gr.baseline; text: re.chico; color: et.tonoDetalle
            font.family: et.letra; font.pixelSize: Math.round(Math.max(16, et.tam * 0.45)); font.features: ({ "tnum": 1 }) }
    }
    Renglon { grande: et.viejo; chico: et.viejoD; visible: et.viejo !== "" && et.f < 0.26; opacity: 1 - et.seg(et.f, 0, 0.24); y: -14 * et.seg(et.f, 0, 0.26) }
    Renglon { grande: et.nuevo; chico: et.detalle; opacity: et.seg(et.f, 0.26, 0.7); visible: opacity > 0.01; y: 18 * Math.pow(1 - et.seg(et.f, 0.26, 1), 3) }
}
