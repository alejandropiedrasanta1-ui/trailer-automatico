// (25-dic, estilo «Isla») UN ICONO de línea, nítido a cualquier tamaño y de cualquier color (los trazos y sus gestos, en isla_iconos.js).
//   IslaIcono { nombre: "casa"; tam: 26; color: "white" }     dibuja: 0-1, se traza al aparecer
// (25-dic, la persona: «agrega más motion graphics») SU GESTO: el propio trazo HACE lo que significa, una vez, y se queda quieto.
//   gesto: algo         lo hace cuando `algo` pasa a verdadero (o a otro número o texto). Con guarda: true, al pasar a falso vuelve a como
//                       estaba SIN eso y ahí se queda (los interruptores: el ruido, el celular acostado, los rayos desiguales)
//   haz(espera, regresa) lo mismo a mano, a los `espera` ms       g: 0-1, por dónde va (también se puede llevar desde fuera)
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
    property var gesto: null
    property bool guarda: false
    property bool siempre: false                 // también con «menos movimiento» (solo su propio interruptor)
    property real ritmo: 1                       // 2 = el doble de lento
    property real g: 1
    property int cada: 0                         // ms entre un trazo y el siguiente (0 = todos los cuadros): muchos chicos a la vez, con 33 cuestan la mitad
    readonly property real _g: { if (cada <= 0 || g <= 0 || g >= 1) return g; var n = Math.max(1, I.dura(nombre) * ritmo / cada); return Math.round(g * n) / n }
    readonly property bool lleno: nombre === "play"
    readonly property bool moviendo: an.running
    readonly property bool _calma: typeof quieto !== "undefined" && quieto && !siempre
    signal hecho()
    width: tam; height: tam

    property bool _lista: false
    property bool _luego: false
    property bool _regresa: false
    property real _espera: 0
    Component.onCompleted: { if (guarda) g = gesto ? 1 : 0; _lista = true }
    onGestoChanged: if (_lista) { if (gesto) haz(0); else if (guarda) deshaz() }
    function haz(espera, regresa) {              // regresa: lo hace y vuelve a como estaba (el apagado, enseñando lo que haría)
        an.stop(); _luego = false; _regresa = !!regresa; _espera = espera || 0
        if (_calma || !visible && !espera) { g = regresa ? 0 : 1; return }          // (con espera: la página está a punto de verse)
        if (g > 0.001 && !I.igual(nombre)) { _luego = true; _ve(0, 130) } else _sube()       // (antes, a su principio: sin saltar)
    }
    function deshaz() { an.stop(); _luego = _regresa = false; if (_calma || !visible) g = 0; else _ve(0, 320) }
    function _ve(a, ms) { an.from = g; an.to = a; an.duration = ms; an.easing.type = Easing.InOutQuad; an.start() }
    function _sube() { var ms = I.dura(nombre) * ritmo; an.from = -_espera / ms; an.to = 1; an.duration = ms + _espera; an.easing.type = Easing.Linear; an.start() }
    NumberAnimation { id: an; target: ic; property: "g"; onFinished: if (ic._luego) { ic._luego = false; ic._sube() } else if (ic._regresa) { ic._regresa = false; ic._ve(0, 420) } else ic.hecho() }

    Shape {
        width: 24; height: 24; scale: ic.tam / 24; transformOrigin: Item.TopLeft
        preferredRendererType: Shape.CurveRenderer
        ShapePath {
            readonly property real relleno: ic.lleno ? 1 : I.relleno(ic.nombre, ic._g)
            strokeColor: ic.lleno ? "transparent" : ic.color; strokeWidth: ic.lleno ? 0 : ic.grosor
            fillColor: relleno > 0 ? Qt.rgba(ic.color.r, ic.color.g, ic.color.b, ic.color.a * relleno) : "transparent"
            capStyle: ShapePath.RoundCap; joinStyle: ShapePath.RoundJoin
            PathSvg { path: I.en(ic.nombre, ic._g, ic.dibuja) }
        }
    }
}
