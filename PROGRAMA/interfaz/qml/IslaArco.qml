// (25-dic, estilo «Isla») Un arco fino: cuánto va (f de 0 a 1).
import QtQuick
import QtQuick.Shapes

Item {
    id: a
    property real f: 0
    property real grosor: 2.4
    property color color: "white"
    property color riel: "#3A3A3F"
    Shape {
        anchors.fill: parent; preferredRendererType: Shape.CurveRenderer
        ShapePath { strokeColor: a.riel; strokeWidth: a.grosor; fillColor: "transparent"; PathAngleArc { centerX: a.width / 2; centerY: a.height / 2; radiusX: a.width / 2 - a.grosor; radiusY: radiusX; startAngle: 0; sweepAngle: 360 } }
        ShapePath { strokeColor: a.color; strokeWidth: a.grosor; fillColor: "transparent"; capStyle: ShapePath.RoundCap; PathAngleArc { centerX: a.width / 2; centerY: a.height / 2; radiusX: a.width / 2 - a.grosor; radiusY: radiusX; startAngle: -90; sweepAngle: 360 * Math.max(0.001, Math.min(1, a.f)) } }
    }
}
