// (25-dic, estilo «Isla») LO QUE SE DICE: la frase que el oído entendió sube palabra a palabra sobre quien la dice. Solo palabras de verdad.
import QtQuick

IslaEscena {
    id: v
    readonly property var d: p ? p.voz : ({})    // {id, pal: [palabra], ms}
    readonly property var pal: (d.pal || []).slice(0, 16)
    readonly property real dura: 6400
    property real t: 0                           // palabras que ya subieron
    readonly property real tam: 42
    property string _de: ""
    function _pon() { var n = Math.min(16, (d.pal || []).length); if (_de === String(d.id)) return; _de = String(d.id); sube.stop(); if (quieta) { t = 99; return } t = 0; sube.to = n + 2; sube.duration = 260 * (n + 2); sube.start() }
    onDChanged: _pon()
    Component.onCompleted: { _pon(); if (!quieta) mic.haz(300) }
    NumberAnimation { id: sube; target: v; property: "t"; from: 0; paused: running && !v.vivo }
    FontMetrics { id: m; font { family: v.letra; pixelSize: Math.max(1, v.tam * v.k); weight: Font.DemiBold; letterSpacing: -1.2 * v.k } }
    // cada palabra en su sitio: renglones centrados
    readonly property var sitios: {
        var r = [], alto = m.height, fila = [], an = 0, esp = m.advanceWidth(" ") + 4 * k, tope = 680 * k, filas = [], j, w, x, y
        for (j = 0; j < pal.length; j++) { w = m.advanceWidth(pal[j]); if (fila.length && an + esp + w > tope) { filas.push([fila, an]); fila = []; an = 0 } an += (fila.length ? esp : 0) + w; fila.push([j, w]) }
        if (fila.length) filas.push([fila, an])
        for (y = 0; y < filas.length; y++) { x = (width - filas[y][1]) / 2; for (j = 0; j < filas[y][0].length; j++) { r[filas[y][0][j][0]] = [x, height - 46 * k - (filas.length - y) * 56 * k]; x += filas[y][0][j][1] + esp } }
        return r
    }
    Repeater { model: v.pal
        Text { required property int index; required property string modelData; readonly property real f: v.sale(v.t, index, index + 2)
            text: modelData; color: "white"; font: m.font; x: (v.sitios[index] || [0, 0])[0]; y: (v.sitios[index] || [0, 0])[1] + 30 * v.k * (1 - f); opacity: Math.min(1, f * 1.3); visible: f > 0.001 } }
    Rectangle { visible: v.pal.length === 0; x: 28 * v.k; y: v.height - height - 28 * v.k; width: 92 * v.k; height: width; radius: width / 2; antialiasing: true; color: "white"
        IslaEscenaIcono { id: mic; anchors.centerIn: parent; nombre: "microfono"; tam: 44 * v.k; color: "black" } }
}
