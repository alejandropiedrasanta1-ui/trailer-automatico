// (25-dic, estilo «Isla») ESTABILIZAR: la toma llega temblando, con su horizonte bailando; el temblor se apaga, el horizonte se queda a nivel y la toma,
// quieta. Una tras otra. (datosArmado.haciendo: «estabilizando las tomas que tiemblan»)
import QtQuick

IslaEscena {
    id: e
    readonly property var l: p ? p.tomas : []
    readonly property real dura: 10400
    property int n: p ? p.vuelta * 2 : 0
    property real t: 1                           // 0-1: del temblor a la calma
    readonly property real tiembla: Math.pow(1 - tr(t, 0.10, 0.62), 1.6)
    readonly property real s: t * 5.2            // s
    readonly property real mx: tiembla * (Math.sin(s * 21) * 0.6 + Math.sin(s * 34 + 1.3) * 0.4)
    readonly property real my: tiembla * (Math.sin(s * 25 + 0.7) * 0.6 + Math.sin(s * 39) * 0.4)
    readonly property real gira: tiembla * (Math.sin(s * 17) * 0.7 + Math.sin(s * 28 + 2) * 0.3)
    SequentialAnimation {
        running: e.vivo && !e.quieta && e.l.length > 0; loops: Animation.Infinite
        NumberAnimation { target: e; property: "t"; from: 0; to: 1; duration: 5200 }
        ScriptAction { script: e.n++ }
    }
    IslaEscenaFoto { anchors.fill: parent; radio: 74 * e.k; fuente: e.l.length ? String(e.l[(e.n * 5 + 2) % e.l.length]) : ""; funde: e.quieta ? 0 : 380; zoom: 1.10; foco: Qt.point(0.5 + 0.022 * e.mx, 0.45 + 0.030 * e.my); niebla: 1.5 * Math.min(1, Math.abs(e.mx) + Math.abs(e.my)); oscuro: 0.3 * (1 - e.suave(e.t, 0.84, 0.96)) }
    // el horizonte
    Item {
        x: e.width / 2 + 16 * e.mx * e.k; y: e.height / 2 + 14 * e.my * e.k; rotation: 7 * e.gira; opacity: 1 - e.suave(e.t, 0.84, 0.96)
        Rectangle { readonly property real l: e.mez(190, 330, e.suave(e.t, 0.5, 0.72)) * e.k; x: -l; width: l - 34 * e.k; height: Math.max(1.6, 3 * e.k); y: -height / 2; radius: height / 2; antialiasing: true; color: "white" }
        Rectangle { readonly property real l: e.mez(190, 330, e.suave(e.t, 0.5, 0.72)) * e.k; x: 34 * e.k; width: l - 34 * e.k; height: Math.max(1.6, 3 * e.k); y: -height / 2; radius: height / 2; antialiasing: true; color: "white" }
        Rectangle { width: 44 * e.k; height: width; radius: width / 2; x: -width / 2; y: x; antialiasing: true; color: "transparent"; border { width: Math.max(1.6, 3 * e.k); color: "white" } }
        Rectangle { width: 13 * e.k * e.sale(e.t, 0.6, 0.74); height: width; radius: width / 2; x: -width / 2; y: x; antialiasing: true; color: "white" }
    }
}
