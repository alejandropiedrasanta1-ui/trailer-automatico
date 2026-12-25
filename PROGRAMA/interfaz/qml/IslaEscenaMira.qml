// (25-dic, estilo «Isla») LA IA MIRA: cuatro esquinas, como el visor de una cámara, que se cierran sobre la toma cada vez que cambia.
import QtQuick
import QtQuick.Shapes

Item {
    id: m
    property real k: 1
    property bool quieta: false
    property string mira: ""             // lo que se ve: al cambiar, vuelve a cerrarse
    property real f: 1
    onMiraChanged: if (!quieta) cierra.restart()
    NumberAnimation { id: cierra; target: m; property: "f"; from: 0; to: 1; duration: 950; easing.type: Easing.OutQuint }
    Shape {
        id: v
        readonly property real b: 34 * m.k
        readonly property real r: 20 * m.k
        width: 330 * m.k; height: 250 * m.k; anchors.centerIn: parent; scale: 1.34 - 0.34 * m.f; opacity: 0.25 + 0.65 * m.f
        preferredRendererType: Shape.CurveRenderer
        ShapePath {
            strokeColor: "white"; strokeWidth: Math.max(1.5, 3.4 * m.k); fillColor: "transparent"; capStyle: ShapePath.RoundCap
            PathSvg { path: { var w = v.width, h = v.height, b = v.b + v.r, r = v.r, a = " a" + r + " " + r + " 0 0 1 "
                return "M0 " + b + " V" + r + a + r + " -" + r + " H" + b + " M" + (w - b) + " 0 H" + (w - r) + a + r + " " + r + " V" + b
                    + " M" + w + " " + (h - b) + " V" + (h - r) + a + "-" + r + " " + r + " H" + (w - b) + " M" + b + " " + h + " H" + r + a + "-" + r + " -" + r + " V" + (h - b) } }
        }
    }
}