// (25-dic, estilo «Isla») LO QUE DURA, en grande. Al cambiar, las cifras ruedan una tras otra: hacia arriba si dura más, hacia abajo si dura menos.
import QtQuick

Item {
    id: cifra
    property string valor: ""
    property string unidad: ""
    property real tam: 158
    property real k: 1
    property string familia: "Segoe UI"
    property bool rueda: true
    property string ahora: ""
    property string antes: ""
    property real p: 1
    property int hacia: 1
    readonly property real aprieta: 0.044 * tam * k
    function _num(s) { var q = String(s).split(":"); return (Number(q[0]) || 0) * 60 + (Number(q[1]) || 0) }
    function _ancho(s) { return medida.advanceWidth(s) - s.length * aprieta }
    function _q(j) { var t = Math.max(0, Math.min(1, (p - j * 0.09) / 0.72)); return 1 - Math.pow(1 - t, 5) }
    function _pon() {
        if (valor === ahora) return
        antes = ahora; hacia = _num(valor) >= _num(antes) ? 1 : -1; ahora = valor
        if (rueda && antes !== "") gira.restart(); else { gira.stop(); p = 1 }
    }
    onValorChanged: _pon()
    Component.onCompleted: _pon()
    height: tam * 1.08 * k
    FontMetrics { id: medida; font { family: cifra.familia; pixelSize: Math.max(1, cifra.tam * cifra.k); weight: Font.DemiBold } }
    NumberAnimation { id: gira; target: cifra; property: "p"; from: 0; to: 1; duration: 780 }
    component Letras: Repeater {
        id: letras
        property string que: ""
        property bool llega: true
        model: que.length
        Text {
            required property int index
            readonly property real q: cifra._q(index)
            text: letras.que.charAt(index); color: "white"; font: medida.font
            x: cifra._ancho(letras.que.slice(0, index)); y: (cifra.height - height) / 2 + (letras.llega ? 1 - q : -q) * cifra.height * cifra.hacia
            opacity: letras.llega ? q : 1 - q; visible: opacity > 0.01
        }
    }
    Item { clip: cifra.p < 1; width: cifra.width; height: cifra.height
        Letras { que: cifra.antes; llega: false }
        Letras { que: cifra.ahora } }
    Text {
        readonly property real q: cifra._q(1)
        x: cifra._ancho(cifra.antes) * (1 - q) + cifra._ancho(cifra.ahora) * q + 20 * cifra.k; y: cifra.height / 2 + medida.ascent - medida.height / 2 - baselineOffset
        text: cifra.unidad; color: "#9A9AA1"; opacity: cifra.unidad === "" ? 0 : 1; font { family: cifra.familia; pixelSize: Math.max(1, 32 * cifra.k); weight: Font.Medium }
    }
}
