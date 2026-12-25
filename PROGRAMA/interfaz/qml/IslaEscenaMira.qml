// (25-dic, estilo «Isla») LA IA MIRA la toma: el visor se cierra sobre cada cuadro que mira; abajo, la toma entera en una línea con la nota de cada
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
    Component.onCompleted: { if (!quieta) cierra.restart(); _icono() }
    onDChanged: _icono()
    property string _de: ""
    function _icono() { if (!d.icono || _de === String(d.id)) return; _de = String(d.id); if (iconos.length && iconos[iconos.length - 1].n === d.icono) return; iconos = iconos.filter(function (q) { return q.n !== d.icono }).slice(-4).concat([{ n: d.icono, id: ++nuevos }]) }
    NumberAnimation { id: cierra; target: m; property: "f"; from: 0; to: 1; duration: 1050; easing.type: Easing.OutQuint; paused: running && !m.vivo }
    readonly property bool linea: (d.notas || []).length > 2
    clip: true
    // ---- lo de fuera del visor, en penumbra: se ve lo que mira
    Shape {
        width: v.width; height: v.height; x: v.x; y: v.y; scale: v.scale; opacity: m.f; preferredRendererType: Shape.CurveRenderer
        ShapePath {
            strokeColor: "transparent"; strokeWidth: 0; fillColor: "#7A000000"; fillRule: ShapePath.OddEvenFill
            PathSvg { path: { var w = v.width, h = v.height, r = v.r, z = 460 * m.k, a = " a" + r + " " + r + " 0 0 1 "; return "M" + -z + " " + -z + " H" + (w + z) + " V" + (h + z) + " H" + -z + " Z M" + r + " 0 H" + (w - r) + a + r + " " + r + " V" + (h - r) + a + "-" + r + " " + r + " H" + r + a + "-" + r + " -" + r + " V" + r + a + r + " -" + r + " Z" } }
        }
    }
    // ---- el visor
    Shape {
        id: v
        readonly property real b: 36 * m.k
        readonly property real r: 22 * m.k
        width: 400 * m.k; height: 288 * m.k; x: (m.width - width) / 2; y: (m.height - height) / 2 - (m.linea ? 22 : 0) * m.k; scale: 1.42 - 0.42 * m.f; opacity: 0.2 + 0.75 * m.f
        preferredRendererType: Shape.CurveRenderer
        ShapePath {
            strokeColor: "white"; strokeWidth: Math.max(1.5, 3.4 * m.k); fillColor: "transparent"; capStyle: ShapePath.RoundCap
            PathSvg { path: { var w = v.width, h = v.height, b = v.b + v.r, r = v.r, a = " a" + r + " " + r + " 0 0 1 "
                return "M0 " + b + " V" + r + a + r + " -" + r + " H" + b + " M" + (w - b) + " 0 H" + (w - r) + a + r + " " + r + " V" + b
                    + " M" + w + " " + (h - b) + " V" + (h - r) + a + "-" + r + " " + r + " H" + (w - b) + " M" + b + " " + h + " H" + r + a + "-" + r + " -" + r + " V" + (h - b) } }
        }
    }
    // ---- la nota del que se queda
    IslaEscenaNota { visible: m.d.nota > 0 && opacity > 0.01; k: m.k; lado: 96; familia: m.letra; nota: m.d.nota || 0; cuenta: m.d.nota > 0 ? m.d.id + "_" + m.d.nota : ""; quieta: m.quieta; vivo: m.vivo; x: v.x + v.width - width * 0.62; y: v.y + v.height - height * 0.62 }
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
