// (25-dic, estilo «Isla») EL SONIDO, en barras y con sus valores de verdad. Dos modos:
//   «oye»    la onda de la toma se forma por donde va el oído; donde suena algo suyo (aplausos, risas, campanas) sale su dibujo y su eco
//   «nivel»  el volumen de un video terminado: lo que se salía de los dos filos, se mete entre ellos (antes y después de igualarlo, en LUFS)
import QtQuick

IslaEscena {
    id: o
    readonly property var d: p ? p.onda : ({})   // {cual, modo, alto: [0-1], luego: [0-1], suena: [[_, _, _, [[desde, hasta]], _, icono]]}
    readonly property bool nivel: d.modo === "nivel"
    readonly property real dura: nivel ? 5200 : 8800
    readonly property int n: 46
    property real va: 0                          // la cabeza, de 0 a 1
    readonly property int hasta: Math.floor(va * (n + 0.999))
    readonly property real alza: nivel ? 230 : 210
    readonly property real medio: height * (nivel ? 0.5 : 0.56)
    readonly property bool igual: nivel && va > 0.42
    property string _de: ""
    function _pon() { if (_de === String(d.cual)) return; _de = String(d.cual); corre.stop(); if (quieta) { va = 1; return } va = 0; corre.duration = d.modo === "nivel" ? 3200 : d.ms || 8200; corre.start() }
    onDChanged: _pon()
    Component.onCompleted: _pon()
    NumberAnimation { id: corre; target: o; property: "va"; from: 0; to: 1; paused: running && !o.vivo }
    Repeater {
        model: o.n
        Rectangle {
            required property int index
            readonly property bool ya: index < o.hasta || o.nivel
            readonly property real a: ((o.igual ? o.d.luego : o.d.alto) || [])[index] || 0
            width: Math.max(2, 7.2 * o.k); radius: width / 2; antialiasing: true; color: "white"
            x: (33 + index * 16.05) * o.k; height: Math.max(width, ya ? a * o.alza * o.k : 0); y: o.medio - height / 2; opacity: ya ? 1 : 0.34
            Behavior on height { enabled: !o.quieta; NumberAnimation { duration: o.nivel ? 1100 : 340; easing.type: o.nivel ? Easing.InOutCubic : Easing.OutBack; easing.overshoot: 0 } }
            Behavior on opacity { enabled: !o.quieta; NumberAnimation { duration: 220 } }
        }
    }
    // ---- los dos filos: bajan a su sitio y lo de dentro se acomoda
    Repeater {
        model: o.nivel ? [-1, 1] : []
        Rectangle { required property int modelData; readonly property real f: o.suave(o.va, 0.12, 0.44)
            x: 24 * o.k; width: (o.width - 2 * x) * o.sale(o.va, 0, 0.22); height: Math.max(1.4, 2.2 * o.k); antialiasing: true; color: "white"; opacity: 0.85; y: o.medio + modelData * o.mez(200, 0.5 * o.alza * (o.d.tope || 0.8) + 16, f) * o.k - height / 2 }
    }
    // ---- lo que suena
    Repeater {
        model: o.nivel ? [] : (o.d.suena || []).slice(0, 4)
        Item {
            id: s
            required property var modelData
            required property int index
            readonly property var primero: (modelData[3] || [])[0] || [2, 2]
            readonly property bool suena: { var j, l = modelData[3] || [], v = o.hasta / o.n; for (j = 0; j < l.length; j++) if (v >= l[j][0] && v <= l[j][1]) return true; return false }
            readonly property bool llego: o.hasta / o.n >= primero[0]
            property real g: llego ? 1 : 0; Behavior on g { enabled: !o.quieta; NumberAnimation { duration: 520; easing.type: Easing.OutQuint } }
            x: Math.max(70, Math.min(o.w - 70, 33 + (primero[0] * 46 + 1.5 + index * 0.01) * 16.05 + index * 84)) * o.k; y: 78 * o.k; visible: g > 0.01; opacity: g
            onSuenaChanged: if (suena && !o.quieta) { eco.restart(); dib.haz(200) }
            property real e: 1; NumberAnimation { id: eco; target: s; property: "e"; from: 0; to: 1; duration: 1500; loops: 2; easing.type: Easing.OutCubic }
            Repeater { model: 2
                Rectangle { required property int index; readonly property real q: Math.max(0, Math.min(1, s.e * 1.35 - index * 0.35)); width: (72 + 74 * q) * o.k; height: width; radius: width / 2; x: -width / 2; y: x; color: "transparent"; border { width: Math.max(1.2, 2 * o.k); color: "white" } antialiasing: true; opacity: q > 0 && q < 1 ? 0.6 * (1 - q) : 0 } }
            Rectangle { width: 72 * o.k; height: width; radius: width / 2; x: -width / 2; y: x; antialiasing: true; color: s.suena ? "white" : "#D9101012"; scale: 0.8 + 0.2 * s.g; Behavior on color { ColorAnimation { duration: 240 } }
                IslaEscenaIcono { id: dib; anchors.centerIn: parent; nombre: o.p ? o.p.dibujo(s.modelData[5]) : ""; tam: 36 * o.k; color: s.suena ? "black" : "white" } }
            Rectangle { width: Math.max(1.2, 2 * o.k); height: Math.max(0, o.medio - 60 * o.k - s.y - 42 * o.k) * s.g; x: -width / 2; y: 42 * o.k; color: "white"; opacity: 0.4 }
        }
    }
}
