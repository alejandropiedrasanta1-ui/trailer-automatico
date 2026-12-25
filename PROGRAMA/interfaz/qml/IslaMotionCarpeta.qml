// (25-dic, estilo «Isla») LA CARPETA de trazo, centrada en su punto. `abre` (0-1) echa la tapa hacia delante; lo que se ponga dentro queda entre
// el fondo y la tapa: sale de ella.   IslaMotionCarpeta { k: raiz.k; abre: 0.6; IslaFoto { … } }
import QtQuick
import QtQuick.Shapes

Item {
    id: c
    property real k: 1
    property real abre: 0
    property real grosor: 4
    property color color: "white"
    property color fondo: "black"
    default property alias dentro: medio.data
    width: 0; height: 0
    component Trazo: Shape {
        id: s
        property alias d: trazo.path
        property color lleno: "transparent"
        x: -80 * c.k; y: -60 * c.k; width: 160; height: 120; scale: c.k; transformOrigin: Item.TopLeft; preferredRendererType: Shape.CurveRenderer
        ShapePath { strokeColor: c.color; strokeWidth: c.grosor; fillColor: s.lleno; capStyle: ShapePath.RoundCap; joinStyle: ShapePath.RoundJoin; PathSvg { id: trazo } }
    }
    Trazo { d: "M14 26 a12 12 0 0 1 12 -12 h30 l13 14 h65 a12 12 0 0 1 12 12 v56 a12 12 0 0 1 -12 12 h-108 a12 12 0 0 1 -12 -12 Z" }
    Item { id: medio }
    Trazo {
        d: "M26 44 h108 a12 12 0 0 1 12 12 v40 a12 12 0 0 1 -12 12 h-108 a12 12 0 0 1 -12 -12 v-40 a12 12 0 0 1 12 -12 Z"; lleno: c.fondo
        // (se inclina hacia delante: más baja y echada a un lado, con el pie en su sitio)
        transform: [Matrix4x4 { matrix: Qt.matrix4x4(1, -0.36 * c.abre, 0, 0.36 * c.abre * 108, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1) }, Scale { origin.y: 108; yScale: 1 - 0.3 * c.abre }]
    }
}
