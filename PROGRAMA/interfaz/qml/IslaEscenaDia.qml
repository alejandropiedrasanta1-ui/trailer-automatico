// (25-dic, estilo «Isla») EL DÍA: un arco de sol a luna. El punto lo recorre y, a su paso, cada toma cae en su hora, con el color que tiene de verdad y en la
// fila de su cámara; en el hueco, las fotos de ese momento y su dibujo: el maquillaje, la ceremonia, la fiesta. (datosAnalisis.dia y .resumen)
import QtQuick
import QtQuick.Shapes

IslaEscena {
    id: d
    readonly property var dia: p ? p.dia : null  // {t: [[x, ancho, fila, _, color, momento, _]], m: [[x, ancho, letra]]}
    readonly property var tomas: dia && dia.t ? dia.t : []
    readonly property var moms: dia && dia.m ? dia.m : []
    readonly property real dura: 11500
    property real va: 0
    readonly property real x0: 62
    readonly property real an: 680
    readonly property real suelo: 372
    readonly property real alza: 316
    property var fotos: []
    function px(x) { return x0 + an * x }
    function py(x) { return suelo - alza * Math.sqrt(Math.max(0, 1 - Math.pow(2 * x - 1, 2))) }
    readonly property int cual: { var j, c = 0; for (j = 0; j < moms.length; j++) if (va >= moms[j][0] - 0.004) c = j; return c }
    readonly property int van: { var j; for (j = fotos.length - 1; j > 0; j--) if (va >= fotos[j][0]) return j; return 0 }
    Component.onCompleted: { if (p && dia) fotos = p.fotosDia(); if (quieta) va = 1; else pasa.start() }
    NumberAnimation { id: pasa; target: d; property: "va"; from: 0; to: 1; duration: 9600; easing.type: Easing.InOutSine; paused: running && !d.vivo }
    // ---- el arco
    Shape {
        id: arco
        anchors.fill: parent; preferredRendererType: Shape.CurveRenderer
        readonly property real a: 180 * Math.acos(1 - 2 * Math.max(0, Math.min(1, d.va))) / Math.PI
        ShapePath { strokeColor: "#3A3A3F"; strokeWidth: Math.max(1.4, 2.2 * d.k); fillColor: "transparent"; PathAngleArc { centerX: (d.x0 + d.an / 2) * d.k; centerY: d.suelo * d.k; radiusX: d.an / 2 * d.k; radiusY: d.alza * d.k; startAngle: 180; sweepAngle: 180 } }
        ShapePath { strokeColor: "white"; strokeWidth: Math.max(1.4, 2.6 * d.k); fillColor: "transparent"; capStyle: ShapePath.RoundCap; PathAngleArc { centerX: (d.x0 + d.an / 2) * d.k; centerY: d.suelo * d.k; radiusX: d.an / 2 * d.k; radiusY: d.alza * d.k; startAngle: 180; sweepAngle: Math.max(0.1, arco.a) } }
    }
    // ---- lo de ese momento
    IslaEscenaFoto { x: (d.w - 372) / 2 * d.k; y: 112 * d.k; width: 372 * d.k; height: 214 * d.k; radio: 44 * d.k; fuente: d.fotos.length ? String(d.fotos[d.van][1]) : ""; funde: d.quieta ? 0 : 460; lado: 640; base: "black"; opacity: d.sale(d.va, 0, 0.05); visible: d.fotos.length > 0 }
    // ---- cada toma, a su hora
    Repeater {
        model: d.tomas
        Rectangle {
            required property var modelData
            readonly property real x1: modelData[0] + modelData[1] / 2
            readonly property bool cayo: d.va > x1 - 0.004             // (cada una cae sola: así solo se mueven las que van cayendo, no las noventa)
            property real f: cayo ? 1 : 0; Behavior on f { enabled: !d.quieta; NumberAnimation { duration: 520; easing.type: Easing.InQuad } }
            width: Math.max(2, modelData[1] * d.an * d.k - 1.5 * d.k); height: (17 + 8 * (1 - f)) * d.k; radius: Math.min(width, height) * 0.36; antialiasing: true; color: modelData[4] || "#8E8E93"; visible: cayo
            x: d.px(modelData[0]) * d.k; y: d.mez(d.py(x1), d.suelo + 16 + 25 * Math.min(3, modelData[2]), f) * d.k; opacity: 0.35 + 0.65 * f
        }
    }
    Rectangle { x: d.x0 * d.k; y: d.suelo * d.k; width: d.an * d.k; height: Math.max(1, 1.4 * d.k); color: "#3A3A3F" }
    // ---- los momentos
    Repeater { model: d.moms
        IslaEscenaIcono { id: mo; required property var modelData; required property int index; readonly property bool es: index === d.cual && d.va > modelData[0] - 0.004; nombre: ({ M: "pincel", I: "iglesia", F: "fiesta" })[modelData[2]] || "estrella"; tam: 34 * d.k
            x: d.px(modelData[0] + modelData[1] / 2) * d.k - width / 2; y: (d.suelo - 41) * d.k; opacity: es ? 1 : d.va > modelData[0] ? 0.4 : 0; Behavior on opacity { NumberAnimation { duration: 320 } } onEsChanged: if (es) haz(0) } }
    // ---- el sol, que acaba en luna
    Item {
        id: sol
        readonly property real noche: d.suave(d.va, 0.6, 0.88)
        x: d.px(d.va) * d.k; y: d.py(d.va) * d.k
        Repeater { model: 8
            Item { required property int index; rotation: index * 45 + 40 * d.va; opacity: 1 - d.suave(d.va, 0.38, 0.62); visible: opacity > 0.01
                Rectangle { width: Math.max(1.5, 2.6 * d.k); height: 9 * d.k; radius: width / 2; x: -width / 2; y: -(20 + 14) * d.k; color: "white"; antialiasing: true } } }
        Rectangle { width: 40 * d.k; height: width; radius: width / 2; x: -width / 2; y: x; color: "white"; antialiasing: true }
        Rectangle { visible: sol.noche > 0; width: 37 * d.k; height: width; radius: width / 2; x: -width / 2 + d.mez(44, 13, sol.noche) * d.k; y: -height / 2 - d.mez(10, 6, sol.noche) * d.k; color: "black"; antialiasing: true; opacity: d.tr(sol.noche, 0, 0.12) }
    }
}
