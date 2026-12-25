// (25-dic, estilo «Isla») MIDE cada toma, cada vez una de sus medidas, y debajo se levanta esa medida de principio a fin (de verdad, medio segundo a
// medio segundo; lo que no sirve, apagado):
//   «nitidez»  entra desenfocada y un aro de enfoque se cierra hasta que queda nítida
//   «luz»      entra a oscuras y, a la vez que se abre un sol de trazo, se expone
//   «pulso»    entra temblando, con su horizonte, y se queda quieta
import QtQuick

IslaEscena {
    id: e
    readonly property var d: p ? p.medida : ({})  // {id, u: su imagen, alto: [0-1], malo: [si/no], modo}
    readonly property string modo: d.modo || "nitidez"
    readonly property real dura: 11000
    property real t: 1                           // 0-1: el gesto
    property real b: 0                           // 0-1: las barras
    readonly property real f: suave(t, 0.05, 0.62)
    readonly property bool hay: (d.alto || []).length > 0
    readonly property real tiembla: modo === "pulso" ? Math.pow(1 - tr(t, 0.05, 0.62), 1.5) : 0
    property string _de: ""
    function _barras() { sube.stop(); if (!(d.alto || []).length) { b = 0; return } if (quieta) { b = 1; return } b = 0; sube.start() }
    onDChanged: if (String(d.id) !== _de) { _de = String(d.id); _barras() }
    Component.onCompleted: { _de = String(d.id); _barras() }
    NumberAnimation { id: mueve; target: e; property: "t"; from: 0; to: 1; duration: 1900; paused: running && !e.vivo }
    SequentialAnimation { id: sube; paused: running && !e.vivo; PauseAnimation { duration: 1150 } NumberAnimation { target: e; property: "b"; from: 0; to: 1; duration: 1500 } }
    IslaEscenaFoto {
        anchors.fill: parent; radio: 74 * e.k; fuente: e.d.u || ""; enfoca: true; funde: e.quieta ? 0 : 340; pie: e.hay ? e.sale(e.b, 0, 0.2) : 0; onLlego: if (e.quieta) e.t = 1; else mueve.restart()
        niebla: e.modo === "nitidez" ? 4.3 * (1 - e.f) : 1.4 * e.tiembla; oscuro: e.modo === "luz" ? 0.88 * (1 - e.f) : 0; gris: e.modo === "luz" ? 0.7 * (1 - e.f) : 0
        zoom: e.modo === "pulso" ? 1.09 : 1; foco: Qt.point(0.5 + 0.022 * e.tiembla * Math.sin(e.t * 58), 0.42 + 0.030 * e.tiembla * Math.sin(e.t * 73 + 0.8))
    }
    // ---- el gesto
    Item {
        id: aro
        readonly property bool foca: e.modo === "nitidez"
        readonly property bool sol: e.modo === "luz"
        readonly property real r: (foca ? e.mez(226, 122, e.f) : e.mez(30, 62, e.f)) * e.k
        x: e.width / 2; y: e.height * (e.hay ? 0.45 : 0.5); rotation: foca ? -58 * (1 - e.f) : sol ? 50 * e.f : 8 * e.tiembla * Math.sin(e.t * 47); opacity: e.mez(0.3, 1, e.f) * (1 - e.suave(e.t, 0.8, 1)); visible: opacity > 0.01
        Rectangle { visible: e.modo !== "pulso"; x: -aro.r; y: -aro.r; width: 2 * aro.r; height: width; radius: aro.r; color: "transparent"; antialiasing: true; border { width: (2.4 + 2.6 * Math.sin(Math.PI * e.tr(e.t, 0.58, 0.78))) * e.k; color: "white" } }
        Repeater { model: aro.foca ? 4 : aro.sol ? 8 : 0
            Item { required property int index; rotation: index * (aro.foca ? 90 : 45)
                Rectangle { width: Math.max(1.5, 2.8 * e.k); height: (aro.foca ? e.mez(12, 30, e.f) : 30 * e.suave(e.t, 0.22, 0.66)) * e.k; x: -width / 2; y: aro.foca ? -aro.r - e.mez(20, 0, e.f) * e.k : -aro.r - 20 * e.k - height; radius: width / 2; antialiasing: true; color: "white" } } }
        Repeater { model: e.modo === "pulso" ? 2 : 0
            Rectangle { required property int index; readonly property real l: e.mez(120, 250, e.f) * e.k; width: l; height: Math.max(1.6, 3 * e.k); x: index ? 36 * e.k : -36 * e.k - l; y: -height / 2; radius: height / 2; antialiasing: true; color: "white" } }
        Rectangle { visible: e.modo === "pulso"; width: 46 * e.k; height: width; radius: width / 2; x: -width / 2; y: x; color: "transparent"; border { width: Math.max(1.6, 3 * e.k); color: "white" } antialiasing: true }
    }
    // ---- la medida, de principio a fin
    Repeater {
        model: e.hay ? 46 : 0
        Rectangle {
            required property int index
            readonly property real g: e.sale(e.b, index * 0.0135, index * 0.0135 + 0.38)
            readonly property bool mal: !!(e.d.malo || [])[index]
            width: Math.max(2, 7 * e.k); radius: width / 2; antialiasing: true; color: "white"; opacity: (mal ? 0.3 : 1) * Math.min(1, g * 3)
            x: (32 + index * 16.05) * e.k; height: Math.max(width, ((e.d.alto || [])[index] || 0) * 92 * e.k * g); y: e.height - 34 * e.k - height
        }
    }
}
