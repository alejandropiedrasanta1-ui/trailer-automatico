// (25-dic, estilo «Isla») EL DIBUJO de una escena: los de la ventana (IslaIcono.qml, con su gesto) y los de una boda que solo se usan aquí
// (isla_escenas.js), que se trazan al llegar.   haz(espera): su gesto
import QtQuick
import QtQuick.Shapes
import "isla_escenas.js" as B

Item {
    id: e
    property string nombre: ""
    property real tam: 24
    property color color: "white"
    property real grosor: 1.7
    property real dibuja: 1
    readonly property string mio: B.T[nombre] || ""
    readonly property bool _calma: typeof quieto !== "undefined" && quieto
    property real _f: 1
    width: tam; height: tam
    function haz(espera) { if (mio === "") { ic.haz(espera); return } if (_calma) { _f = 1; return } _f = 0; pausa.duration = espera || 0; traza.restart() }
    SequentialAnimation { id: traza; PauseAnimation { id: pausa; duration: 0 } NumberAnimation { target: e; property: "_f"; from: 0; to: 1; duration: 900; easing.type: Easing.InOutCubic } }
    IslaIcono { id: ic; visible: e.mio === ""; nombre: e.mio === "" ? e.nombre : ""; tam: e.tam; color: e.color; grosor: e.grosor; dibuja: e.dibuja }
    Shape {
        visible: e.mio !== ""; width: 24; height: 24; scale: e.tam / 24; transformOrigin: Item.TopLeft; preferredRendererType: Shape.CurveRenderer
        readonly property real f: Math.min(e._f, e.dibuja)
        ShapePath {
            id: tz
            readonly property real f: Math.min(e._f, e.dibuja)
            strokeColor: e.color; strokeWidth: e.grosor; fillColor: "transparent"; capStyle: f < 0.002 ? ShapePath.FlatCap : ShapePath.RoundCap; joinStyle: ShapePath.RoundJoin
            strokeStyle: f < 0.999 ? ShapePath.DashLine : ShapePath.SolidLine; dashPattern: [Math.max(0.001, 34 * f), 200]
            PathSvg { path: e.mio }
        }
    }
}
