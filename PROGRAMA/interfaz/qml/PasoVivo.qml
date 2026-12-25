// (24-dic, la persona: «menos texto es mejor, en vez de texto motion graphics») EL PASO, DIBUJADO: cada uno con su gesto, que cuenta
// lo que hace sin escribirlo.
//   analizar · ia   el ojo mira a un lado, al otro y parpadea        armar    la claqueta se abre y se cierra de golpe
//   revisar         la lupa da su vuelta                              render   la película corre un cuadro
//   master          las capas de la plantilla se apilan
// Hace su gesto al llegar, cada `cada` ms mientras la ventana está en uso (vivo) y cuando se lo piden: gesto(). Con `corre` (el render,
// con la tarjeta ocupada) la película salta un cuadro con cada dato y nada más se mueve. Rejilla de 24 y línea de 2, como los iconos.
//   PasoVivo { width: raiz.u(46); height: width; paso: "armar"; tono: raiz.oro; vivo: raiz.vivo; cada: 5200 }
import QtQuick
import QtQuick.Shapes

Item {
    id: pv
    property string paso: "analizar"
    property color tono: "#E2B04F"
    property bool vivo: true
    property int cada: 5200            // 0 = solo cuando se lo piden
    property real corre: -1            // 0-1 (el render): cada cambio, un cuadro de película; -1 = no aplica
    readonly property bool _calma: typeof quieto !== "undefined" && quieto
    property string _puesto: paso
    property real g: 1                 // 0-1: por dónde va su gesto
    property int _cuadro: 0
    readonly property real k: width / 24
    implicitWidth: 40; implicitHeight: 40
    function t(a, b) { return Math.max(0, Math.min(1, (g - a) / (b - a))) }
    function sale(x) { return 1 - Math.pow(1 - x, 3) }                  // frena al llegar
    function va(x) { return x < 0.5 ? 4 * x * x * x : 1 - Math.pow(-2 * x + 2, 3) / 2 }
    function gesto() { if (vivo && !_calma && visible) hace.restart() }
    onPasoChanged: if (vivo && !_calma && visible) cambia.restart(); else { cambia.stop(); _puesto = paso; dibujo.scale = 1; dibujo.opacity = 1 }
    onCorreChanged: if (corre >= 0) _cuadro++
    Component.onCompleted: _puesto = paso
    onVivoChanged: if (!vivo) { hace.stop(); g = 1 }
    NumberAnimation { id: hace; target: pv; property: "g"; from: 0; to: 1; duration: pv._puesto === "analizar" || pv._puesto === "ia" ? 1900 : 1250 }
    Timer { interval: Math.max(1500, pv.cada); repeat: true; running: pv.cada > 0 && pv.vivo && pv.visible && !pv._calma && pv.corre < 0; onTriggered: pv.gesto() }
    SequentialAnimation {              // de un paso a otro: el de antes se encoge y el nuevo sale con su gesto
        id: cambia
        ParallelAnimation {
            NumberAnimation { target: dibujo; property: "scale"; to: 0.55; duration: 150; easing.type: Easing.InCubic }
            NumberAnimation { target: dibujo; property: "opacity"; to: 0; duration: 150; easing.type: Easing.InQuad } }
        ScriptAction { script: { pv._puesto = pv.paso; hace.restart() } }
        ParallelAnimation {
            NumberAnimation { target: dibujo; property: "scale"; to: 1; duration: 380; easing.type: Easing.OutBack; easing.overshoot: 1.9 }
            NumberAnimation { target: dibujo; property: "opacity"; to: 1; duration: 160; easing.type: Easing.OutQuad } }
    }

    component Trazo: Shape {           // un trazo suelto (texto de SVG, en la rejilla de 24)
        property alias d: tr.path
        preferredRendererType: Shape.CurveRenderer
        ShapePath { strokeColor: pv.tono; strokeWidth: 2; fillColor: "transparent"; capStyle: ShapePath.RoundCap; joinStyle: ShapePath.RoundJoin
            PathSvg { id: tr } }
    }
    Item {
        id: dibujo
        width: pv.width; height: pv.height
        Loader {
            width: 24; height: 24; scale: pv.k; transformOrigin: Item.TopLeft
            sourceComponent: pv._puesto === "armar" ? claqueta : pv._puesto === "revisar" ? lupa : pv._puesto === "render" ? pelicula : pv._puesto === "master" ? capas : ojo
        }
    }
    Component {
        id: ojo
        Item {
            id: oj
            readonly property real mira: -pv.va(pv.t(0.04, 0.16)) + 2 * pv.va(pv.t(0.32, 0.46)) - pv.va(pv.t(0.62, 0.74))      // a un lado, al otro y al frente
            transform: Scale { origin.x: 12; origin.y: 12; yScale: 1 - 0.92 * Math.sin(Math.PI * pv.t(0.80, 0.94)) }
            Trazo { d: "M2 12 C4.3 7.2 8 5 12 5 C16 5 19.7 7.2 22 12 C19.7 16.8 16 19 12 19 C8 19 4.3 16.8 2 12 Z" }
            Trazo { x: 3.6 * oj.mira; y: -0.5 * Math.abs(oj.mira); d: "M9 12 C9 10.34 10.34 9 12 9 C13.66 9 15 10.34 15 12 C15 13.66 13.66 15 12 15 C10.34 15 9 13.66 9 12 Z" }
        }
    }
    Component {
        id: claqueta
        Item {
            id: cl
            readonly property real golpe: pv.t(0.40, 0.44) * (1 - pv.t(0.44, 0.62))           // el instante en que cierra
            // en reposo, entreabierta; se abre más, cierra de golpe y vuelve a entreabrirse
            readonly property real abre: -13 - 15 * pv.sale(pv.t(0.02, 0.26)) + 28 * Math.pow(pv.t(0.30, 0.42), 3) - 13 * pv.va(pv.t(0.74, 1))
            y: 0.9 * golpe
            Trazo { d: "M3 11 L21 11 L21 18.6 C21 19.9 19.9 21 18.6 21 L5.4 21 C4.1 21 3 19.9 3 18.6 Z" }
            Item {
                width: 24; height: 24
                transform: Rotation { origin.x: 3; origin.y: 10.6; angle: cl.abre }
                Trazo { d: "M3 10.8 L3 7.4 C3 6.8 3.5 6.3 4.1 6.3 L19.9 6.3 C20.5 6.3 21 6.8 21 7.4 L21 10.8 Z M7.6 6.4 L10.4 10.6 M13.4 6.4 L16.2 10.6" }
            }
            Repeater {                 // dos chispas donde pega
                model: 2
                Rectangle { x: 22.2 + 2.6 * pv.sale(pv.t(0.42, 0.60)); y: index ? 12.4 : 7.4; width: 2.4; height: 1.6; radius: 0.8; antialiasing: true
                    rotation: index ? 24 : -24; color: pv.tono; opacity: cl.golpe; visible: opacity > 0.02 }
            }
        }
    }
    Component {
        id: lupa
        Item {
            readonly property real vuelta: 2 * Math.PI * pv.va(pv.t(0.02, 0.86))
            x: -2.6 * Math.sin(vuelta); y: -2 * (1 - Math.cos(vuelta))
            scale: 1 + 0.05 * Math.sin(Math.PI * pv.t(0.02, 0.86))
            Trazo { d: "M3.2 10.8 C3.2 6.6 6.6 3.2 10.8 3.2 C15 3.2 18.4 6.6 18.4 10.8 C18.4 15 15 18.4 10.8 18.4 C6.6 18.4 3.2 15 3.2 10.8 Z M21 21 L16.3 16.3" }
        }
    }
    Component {
        id: pelicula
        Item {
            id: pe
            readonly property real va_: pv.corre >= 0 ? (pv._cuadro % 2) * 4.5 : 9 * pv.va(pv.t(0.02, 0.70))      // de cuadro en cuadro
            Trazo { d: "M3 5.4 C3 4.1 4.1 3 5.4 3 L18.6 3 C19.9 3 21 4.1 21 5.4 L21 18.6 C21 19.9 19.9 21 18.6 21 L5.4 21 C4.1 21 3 19.9 3 18.6 Z M7.5 3.4 L7.5 20.6 M16.5 3.4 L16.5 20.6" }
            Item {
                x: 3; y: 4; width: 18; height: 16; clip: true
                Item {
                    y: -4 - pe.va_
                    Repeater { model: 8                                        // las perforaciones, que pasan
                        Item { y: 3 + 4.5 * index - 1
                            Rectangle { x: 0; width: 4.5; height: 2; color: pv.tono }
                            Rectangle { x: 13.5; width: 4.5; height: 2; color: pv.tono } } }
                    Repeater { model: 4                                        // la raya entre cuadro y cuadro
                        Rectangle { x: 4.5; y: 3 + 9 * index - 1; width: 9; height: 2; color: pv.tono } }
                }
            }
        }
    }
    Component {
        id: capas
        Item {                         // se separan y caen una tras otra, de abajo arriba
            id: ca
            readonly property real sube: pv.sale(pv.t(0.02, 0.26))
            function cae(a, b) { var x = pv.t(a, b); return x * x }
            Trazo { d: "M2 17 L12 22 L22 17"; y: 0.7 * Math.sin(Math.PI * pv.t(0.50, 0.66)) }
            Trazo { d: "M2 12 L12 17 L22 12"; y: -2.4 * ca.sube * (1 - ca.cae(0.36, 0.52)) + 0.7 * Math.sin(Math.PI * pv.t(0.74, 0.92)) }
            Trazo { d: "M12 2 L22 7 L12 12 L2 7 Z"; y: -4.8 * ca.sube * (1 - ca.cae(0.56, 0.76)) + 0.9 * Math.sin(Math.PI * pv.t(0.76, 0.96)) }
        }
    }
}
