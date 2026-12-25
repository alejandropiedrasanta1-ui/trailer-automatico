// (25-dic, estilo «Isla») UN ICONO de línea, nítido a cualquier tamaño y de cualquier color (los trazos, en isla_iconos.js).
//   IslaIcono { nombre: "casa"; tam: 26; color: "white" }     dibuja: 0-1, se traza al aparecer
import QtQuick
import QtQuick.Shapes
import "isla_iconos.js" as I

Item {
    id: ic
    property string nombre: ""
    property real tam: 24
    property color color: "white"
    property real grosor: 1.7
    property real dibuja: 1
    readonly property bool lleno: nombre === "play"
    width: tam; height: tam
    Shape {
        width: 24; height: 24; scale: ic.tam / 24; transformOrigin: Item.TopLeft
        preferredRendererType: Shape.CurveRenderer
        ShapePath {
            strokeColor: ic.lleno ? "transparent" : ic.color; strokeWidth: ic.lleno ? 0 : ic.grosor; fillColor: ic.lleno ? ic.color : "transparent"
            capStyle: ShapePath.RoundCap; joinStyle: ShapePath.RoundJoin
            strokeStyle: ic.dibuja < 0.999 ? ShapePath.DashLine : ShapePath.SolidLine
            dashPattern: [Math.max(0.001, 40 * ic.dibuja), 200]
            PathSvg { path: I.trazo(ic.nombre) }
        }
    }
}
