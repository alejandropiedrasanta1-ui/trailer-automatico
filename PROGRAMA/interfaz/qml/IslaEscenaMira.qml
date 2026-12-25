// (25-dic, estilo «Isla») LA IA MIRA la toma: el visor va a los novios y se cierra sobre ellos en cada cuadro que mira; abajo, la toma entera en una línea con la nota de cada
// cuadro (un punto, más grande cuanto mejor) y la cabeza que va de uno a otro; el mejor se lleva su aro con la nota. Lo que ve deja su dibujo.
import QtQuick
import QtQuick.Shapes

IslaEscena {
    id: m
    readonly property var d: p ? p.mirada : ({})  // {id, u: dónde de la toma (0-1), nota, icono, notas: [[u, nota]]}
    readonly property string mira: p ? p.toma : ""
    readonly property real dura: 10500
    property real f: 1
    property var iconos: []                      // lo que ha ido viendo
    property int nuevos: 0
    onMiraChanged: if (!quieta && vivo) cierra.restart()
    Component.onCompleted: { if (!quieta) { f = 0; cierra.restart() } _icono() }
    onDChanged: _icono()
    property string _de: ""
    function _icono() { if (!d.icono || _de === String(d.id)) return; _de = String(d.id); if (iconos.length && iconos[iconos.length - 1].n === d.icono) return; iconos = iconos.filter(function (q) { return q.n !== d.icono }).slice(-4).concat([{ n: d.icono, id: ++nuevos }]) }
    SequentialAnimation { id: cierra; paused: running && !m.vivo; NumberAnimation { target: m; property: "f"; to: 0; duration: 190; easing.type: Easing.InOutQuad } NumberAnimation { target: m; property: "f"; to: 1; duration: 960; easing.type: Easing.OutQuint } }
    readonly property bool linea: (d.notas || []).length > 2
    clip: true
    // ---- a quién mira: a los novios, si el análisis sabe dónde están en ese cuadro (Isla.qml, enFoto); si no, el centro. A la medida de sus caras
    readonly property var quien: p && p.i && p.i.enFoto ? p.i.enFoto() : null
    readonly property real pie: linea ? 110 : 30                                         // (la línea de la toma, libre)
    readonly property real ancho: quien ? Math.max(210, Math.min((quien[2] + 1.2 * quien[3]) / k, (h - 30 - pie) / 0.72)) : 400
    readonly property real cx: quien ? Math.max(30 + ancho / 2, Math.min(w - 30 - ancho / 2, (quien[0] + quien[2] / 2) / k)) : w / 2
    readonly property real cy: quien ? Math.max(30 + 0.36 * ancho, Math.min(h - pie - 0.36 * ancho, (quien[1] + 0.56 * quien[3]) / k)) : h / 2 - (linea ? 22 : 0)
    // (de un cuadro a otro se abre, va hacia ellos y se cierra)
    property real va: ancho; Behavior on va { enabled: !m.quieta; NumberAnimation { duration: 640; easing.type: Easing.OutQuint } }
    property real vx: cx; Behavior on vx { enabled: !m.quieta; NumberAnimation { duration: 640; easing.type: Easing.OutQuint } }
    property real vy: cy; Behavior on vy { enabled: !m.quieta; NumberAnimation { duration: 640; easing.type: Easing.OutQuint } }
    Item { id: v; width: m.mez(568, m.va, m.f) * m.k; height: 0.72 * width; x: m.mez(m.w / 2, m.vx, m.f) * m.k - width / 2; y: m.mez(m.h / 2 - 22, m.vy, m.f) * m.k - height / 2 }
    // ---- lo de fuera del visor, en penumbra: se ve lo que mira
    Shape {
        id: som
        readonly property real an: m.ancho * m.k
        width: an; height: 0.72 * an; x: v.x + (v.width - width) / 2; y: v.y + (v.height - height) / 2; scale: v.width / Math.max(1, an); opacity: m.f; preferredRendererType: Shape.CurveRenderer
        ShapePath {
            strokeColor: "transparent"; strokeWidth: 0; fillColor: "#7A000000"; fillRule: ShapePath.OddEvenFill
            PathSvg { path: { var w = som.an, h = 0.72 * som.an, r = 22 * m.k, z = 1.5 * m.w * m.k, a = " a" + r + " " + r + " 0 0 1 "; return "M" + -z + " " + -z + " H" + (w + z) + " V" + (h + z) + " H" + -z + " Z M" + r + " 0 H" + (w - r) + a + r + " " + r + " V" + (h - r) + a + "-" + r + " " + r + " H" + r + a + "-" + r + " -" + r + " V" + r + a + r + " -" + r + " Z" } }
        }
    }
    // ---- el visor: sus cuatro esquinas
    Repeater { model: 4
        Shape {
            required property int index
            readonly property real b: 58 * m.k
            width: b; height: b; rotation: [0, 90, 270, 180][index]; x: v.x + (index % 2 ? v.width - b : 0); y: v.y + (index > 1 ? v.height - b : 0); opacity: 0.2 + 0.75 * m.f; preferredRendererType: Shape.CurveRenderer
            ShapePath { strokeColor: "white"; strokeWidth: Math.max(1.5, 3.4 * m.k); fillColor: "transparent"; capStyle: ShapePath.RoundCap
                PathSvg { path: { var r = 22 * m.k; return "M0 " + 58 * m.k + " V" + r + " a" + r + " " + r + " 0 0 1 " + r + " -" + r + " H" + 58 * m.k } } } } }
    // ---- la nota del que se queda, en la esquina (con el visor chico, casi fuera: que no les tape la cara)
    IslaEscenaNota { visible: m.d.nota > 0 && opacity > 0.01; k: m.k; lado: 96; familia: m.letra; nota: m.d.nota || 0; cuenta: m.d.nota > 0 ? m.d.id + "_" + m.d.nota : ""; quieta: m.quieta; vivo: m.vivo; x: Math.min(m.width - width - 12 * m.k, v.x + v.width - Math.min(width * 0.62, v.width * 0.1)); y: v.y + v.height - Math.min(height * 0.62, v.height * 0.14) }
    // ---- la toma entera
    Item {
        visible: m.linea; x: 44 * m.k; width: m.width - 2 * x; y: m.height - 52 * m.k
        Rectangle { width: parent.width; height: Math.max(1.4, 2 * m.k); y: -height / 2; color: "white"; opacity: 0.34; antialiasing: true }
        Rectangle { width: parent.width * cab.u; height: Math.max(1.4, 2 * m.k); y: -height / 2; color: "white"; antialiasing: true }
        Repeater { model: m.d.notas || []
            Rectangle { required property var modelData; readonly property real n: Math.max(0, Math.min(1, (modelData[1] - 2) / 8)); readonly property bool ya: modelData[0] <= cab.u + 0.002
                width: (6 + 13 * n * n) * m.k; height: width; radius: width / 2; antialiasing: true; color: ya ? "white" : "#8E8E93"; x: parent.width * modelData[0] - width / 2; y: -height / 2; scale: ya ? 1 : 0.7; Behavior on scale { NumberAnimation { duration: 240; easing.type: Easing.OutCubic } } } }
        Rectangle { id: cab; property real u: m.d.u || 0; Behavior on u { enabled: !m.quieta; NumberAnimation { duration: 760; easing.type: Easing.OutQuint } } width: Math.max(2, 3.4 * m.k); height: 34 * m.k; radius: width / 2; antialiasing: true; color: "white"; x: parent.width * u - width / 2; y: -height / 2 }
    }
    // ---- lo que ve
    Row {
        x: 26 * m.k; y: m.height - height - (m.linea ? 92 : 26) * m.k; spacing: 10 * m.k
        Repeater { model: m.iconos
            Rectangle { id: ic; required property var modelData; readonly property bool nueva: modelData.id === m.nuevos; width: 58 * m.k; height: width; radius: width / 2; antialiasing: true; color: nueva ? "white" : "#B8101012"
                property real g: nueva && !m.quieta ? 0 : 1; Component.onCompleted: { g = 1; if (nueva) dib.haz(260) } Behavior on g { NumberAnimation { duration: 520; easing.type: Easing.OutQuint } } opacity: g; scale: 0.7 + 0.3 * g
                IslaEscenaIcono { id: dib; anchors.centerIn: parent; nombre: ic.modelData.n; tam: 29 * m.k; color: ic.nueva ? "black" : "white" } } }
    }
}
